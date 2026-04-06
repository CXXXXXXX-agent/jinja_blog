import shutil
from pathlib import Path
from typing import Any, Optional

import frontmatter

from blog.core.config import ALLOWED_SUFFIXES, MAX_UPLOAD_SIZE, POSTS_DIR
from blog.repositories.post_repository import find_post, load_all_posts
from blog.services.post_service import decorate_post, get_file_fallback_date, load_markdown_document, parse_post_document


def _resolve_post_source(slug: str, posts: Optional[list[dict[str, Any]]] = None) -> tuple[dict[str, Any], Path]:
    source_posts = posts if posts is not None else load_all_posts()
    post = find_post(slug, posts=source_posts)
    if post is None:
        raise ValueError("没有找到对应文章。")

    storage_path = str(post.get("storage_path") or "").strip()
    if not storage_path:
        raise ValueError("文章缺少存储路径，暂时无法管理。")

    source_path = POSTS_DIR / storage_path
    if not source_path.exists():
        raise ValueError("文章源文件不存在。")

    return post, source_path


def build_admin_editor_post(
    slug: str,
    *,
    draft_markdown: Optional[str] = None,
    draft_primary_catalog: Optional[str] = None,
    draft_secondary_catalog: Optional[str] = None,
    posts: Optional[list[dict[str, Any]]] = None,
) -> dict[str, Any]:
    post, source_path = _resolve_post_source(slug, posts=posts)
    raw_content = draft_markdown if draft_markdown is not None else source_path.read_text(encoding="utf-8")
    catalog_parts = list(post["catalog_parts"])

    if draft_primary_catalog is not None or draft_secondary_catalog is not None:
        primary_catalog = (draft_primary_catalog or "").strip()
        secondary_catalog = (draft_secondary_catalog or "").strip()
        if primary_catalog:
            catalog_parts[0] = primary_catalog
        if secondary_catalog:
            catalog_parts[1] = secondary_catalog

    return {
        **decorate_post(post),
        "raw_content": raw_content,
        "storage_path": str(post["storage_path"]),
        "detail_path": f"/posts/{post['slug']}",
        "download_path": f"/admin/download/{post['slug']}",
        "editor_catalog_primary": catalog_parts[0],
        "editor_catalog_secondary": catalog_parts[1],
        "editor_catalog_display": " / ".join(catalog_parts),
    }


def update_post_markdown(
    slug: str,
    markdown_content: str,
    *,
    catalog_primary: Optional[str] = None,
    catalog_secondary: Optional[str] = None,
) -> dict[str, str]:
    post, source_path = _resolve_post_source(slug)
    normalized_content = markdown_content.replace("\r\n", "\n").lstrip("\ufeff")

    if not normalized_content.strip():
        raise ValueError("Markdown 内容不能为空。")

    if len(normalized_content.encode("utf-8")) > MAX_UPLOAD_SIZE:
        raise ValueError(f"Markdown 文件不能超过 {MAX_UPLOAD_SIZE // (1024 * 1024)} MB。")

    try:
        document = load_markdown_document(normalized_content)
    except Exception:
        raise ValueError("Markdown 解析失败，请检查 front matter 格式。") from None

    effective_content = normalized_content
    primary_catalog = (catalog_primary or "").strip()
    secondary_catalog = (catalog_secondary or "").strip()
    if primary_catalog or secondary_catalog:
        if not primary_catalog or not secondary_catalog:
            raise ValueError("目录需要同时填写一级和二级分类。")

        next_catalog = f"{primary_catalog}-{secondary_catalog}"
        if document.metadata.get("catalog") != next_catalog:
            document.metadata["catalog"] = next_catalog
            effective_content = frontmatter.dumps(document).replace("\r\n", "\n").lstrip("\ufeff")
            if not effective_content.endswith("\n"):
                effective_content += "\n"

    try:
        preview = parse_post_document(
            document,
            str(post["storage_path"]),
            get_file_fallback_date(source_path),
        )
    except Exception as exc:
        raise ValueError(str(exc)) from exc

    if not preview["content_md"]:
        raise ValueError("文章正文不能为空。")

    existing_slugs = {
        item["slug"]
        for item in load_all_posts()
        if item["slug"] != slug
    }
    if preview["slug"] in existing_slugs:
        raise ValueError(f"文章 slug “{preview['slug']}” 已存在，请修改后重试。")

    source_path.write_text(effective_content, encoding="utf-8", newline="\n")
    return {
        "slug": preview["slug"],
        "filename": str(post["storage_path"]),
    }


def _cleanup_empty_parent_dirs(path: Path) -> None:
    current = path.parent
    while current != POSTS_DIR and current.exists():
        if any(current.iterdir()):
            break
        current.rmdir()
        current = current.parent


def delete_post(slug: str) -> dict[str, str]:
    post, source_path = _resolve_post_source(slug)
    relative_path = source_path.relative_to(POSTS_DIR)

    if source_path.parent == POSTS_DIR:
        source_path.unlink()
        return {
            "slug": post["slug"],
            "filename": str(post["storage_path"]),
        }

    storage_root = POSTS_DIR / relative_path.parts[0]
    markdown_files = [
        candidate
        for candidate in storage_root.rglob("*")
        if candidate.is_file() and candidate.suffix.lower() in ALLOWED_SUFFIXES
    ]

    if len(markdown_files) == 1 and markdown_files[0] == source_path:
        shutil.rmtree(storage_root)
    else:
        source_path.unlink()
        _cleanup_empty_parent_dirs(source_path)

    return {
        "slug": post["slug"],
        "filename": str(post["storage_path"]),
    }
