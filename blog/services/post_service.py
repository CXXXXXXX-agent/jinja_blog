import math
import re
import unicodedata
from datetime import date, datetime
from pathlib import Path
from typing import Any, Optional
from urllib.parse import quote, urlencode, urlsplit, urlunsplit

import frontmatter
import markdown2

from blog.core.config import (
    CATALOG_DELIMITER,
    CATALOG_LEVELS,
    MARKDOWN_EXTRAS,
    POSTS_DIR,
    POST_ASSETS_URL_PREFIX,
)

# 文章 service 是共享的领域层，负责 Markdown 解析、目录归一化和 URL 辅助逻辑，
# route 和 repository 都依赖这一层，而不是各自复制一套实现。
TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_]+")
CJK_PATTERN = re.compile(r"[\u4e00-\u9fff]")
HEADING_PATTERN = re.compile(r"^\s*#\s+(.+)$", re.MULTILINE)
FILENAME_DATE_PATTERN = re.compile(r"^(?P<date>\d{4}-\d{1,2}-\d{1,2})(?:[_-]+(?P<slug>.+))?$")
NON_ALNUM_PATTERN = re.compile(r"[^a-z0-9]+")
HTML_ASSET_PATTERN = re.compile(r'(?P<prefix>\b(?:src|href)=["\'])(?P<url>[^"\']+)(?P<suffix>["\'])', re.I)
FRONT_MATTER_INLINE_FIELD_PATTERN = re.compile(r"^(?P<indent>\s*)(?P<key>[A-Za-z_][\w-]*):(?P<value>\S.*)$")
DATE_FORMATS = ("%Y-%m-%d", "%Y/%m/%d")


def normalize_date(value: Any, fallback: str) -> str:
    if value is None:
        return fallback
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return str(value).strip() or fallback


def normalize_optional_date(value: Any) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()

    text = str(value).strip()
    return text or None


def coerce_date_value(value: Any) -> Optional[date]:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        clean_value = value.strip()
        if not clean_value:
            return None
        for fmt in DATE_FORMATS:
            try:
                return datetime.strptime(clean_value, fmt).date()
            except ValueError:
                continue
    return None


def format_storage_date(value: date) -> str:
    return f"{value.year}-{value.month}-{value.day}"


def parse_sort_date(value: Any, fallback: date) -> date:
    return coerce_date_value(value) or fallback


def normalize_front_matter_spacing(text: str) -> str:
    lines = text.splitlines()
    if len(lines) < 3 or lines[0].strip() != "---":
        return text

    closing_index: Optional[int] = None
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            closing_index = index
            break

    if closing_index is None:
        return text

    normalized_lines = [lines[0]]
    for line in lines[1:closing_index]:
        match = FRONT_MATTER_INLINE_FIELD_PATTERN.match(line)
        if match:
            normalized_lines.append(f"{match.group('indent')}{match.group('key')}: {match.group('value')}")
        else:
            normalized_lines.append(line)

    normalized_lines.extend(lines[closing_index:])
    normalized_text = "\n".join(normalized_lines)
    if text.endswith(("\n", "\r")):
        normalized_text += "\n"
    return normalized_text


def load_markdown_document(text: str) -> Any:
    return frontmatter.loads(normalize_front_matter_spacing(text))


def estimate_word_count(content: str) -> int:
    latin_tokens = TOKEN_PATTERN.findall(content)
    cjk_tokens = CJK_PATTERN.findall(content)
    return max(1, len(latin_tokens) + len(cjk_tokens))


def estimate_reading_time(word_count: int) -> int:
    return max(1, math.ceil(word_count / 260))


def render_markdown(content: str) -> tuple[str, str]:
    # markdown2 已经能直接产出 toc_html，调用方不需要再自己扫标题重建目录。
    rendered = markdown2.markdown(
        content,
        extras=MARKDOWN_EXTRAS,
        safe_mode="escape",
    )
    return str(rendered), getattr(rendered, "toc_html", "") or ""


def resolve_relative_upload_path(base_dir: str, raw_path: str) -> Optional[str]:
    # 按上传时的原始目录结构解析 Markdown 里的相对资源路径。
    segments = [part for part in base_dir.replace("\\", "/").split("/") if part not in ("", ".")]
    for part in raw_path.replace("\\", "/").split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            if not segments:
                return None
            segments.pop()
            continue
        segments.append(part)

    if not segments:
        return None
    return "/".join(segments)


def build_uploaded_asset_url(reference: str, asset_root: str, markdown_dir: str) -> str:
    clean_reference = reference.strip()
    if not clean_reference or clean_reference.startswith("#"):
        return clean_reference

    parsed = urlsplit(clean_reference)
    if parsed.scheme or parsed.netloc or not parsed.path or parsed.path.startswith("/"):
        return clean_reference

    resolved_path = resolve_relative_upload_path(markdown_dir, parsed.path)
    if not resolved_path:
        return clean_reference

    asset_path = f"{asset_root.rstrip('/')}/{quote(resolved_path, safe='/')}"
    return urlunsplit(("", "", asset_path, parsed.query, parsed.fragment))


def rewrite_uploaded_asset_urls(html: str, asset_root: str, markdown_dir: str) -> str:
    def replace(match: re.Match[str]) -> str:
        resolved = build_uploaded_asset_url(match.group("url"), asset_root, markdown_dir)
        return f"{match.group('prefix')}{resolved}{match.group('suffix')}"

    return HTML_ASSET_PATTERN.sub(replace, html)


def slugify_text(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii").lower()
    slug = NON_ALNUM_PATTERN.sub("-", normalized).strip("-")
    if slug:
        return slug

    fallback = re.sub(r"\s+", "-", value.strip()).strip("-").lower()
    return fallback.replace("/", "-").replace("\\", "-")


def infer_fallbacks(source_name: str, fallback_date: date) -> tuple[str, str]:
    stem = Path(source_name).stem
    match = FILENAME_DATE_PATTERN.match(stem)
    if match:
        extracted_date = match.group("date")
        extracted_slug = (match.group("slug") or "").strip(" _-")
        if extracted_slug:
            fallback_slug = slugify_text(extracted_slug) or extracted_slug
        else:
            fallback_slug = slugify_text(stem) or f"post-{fallback_date.strftime('%Y%m%d')}"
        return extracted_date, fallback_slug

    fallback_slug = slugify_text(stem) or f"post-{fallback_date.strftime('%Y%m%d')}"
    return fallback_date.isoformat(), fallback_slug


def extract_title(content: str, fallback_slug: str) -> str:
    match = HEADING_PATTERN.search(content)
    if match:
        return match.group(1).strip()
    if fallback_slug:
        return fallback_slug.replace("-", " ").strip().title()
    return "Untitled"


def build_summary(content: str, limit: int = 160) -> str:
    text = re.sub(r"```.*?```", " ", content, flags=re.S)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"!\[[^\]]*\]\([^)]+\)", " ", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"^\s{0,3}#{1,6}\s*", "", text, flags=re.M)
    text = re.sub(r"^\s*[-*+]\s*", "", text, flags=re.M)
    text = re.sub(r"^\s*\d+\.\s*", "", text, flags=re.M)
    text = re.sub(r"[>*_~#]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()

    if not text:
        return "暂无摘要。"
    if len(text) <= limit:
        return text
    return f"{text[:limit].rstrip()}..."


def get_file_fallback_date(filepath: Path) -> date:
    for candidate in (filepath.stem, filepath.parent.name):
        match = FILENAME_DATE_PATTERN.match(candidate)
        if match:
            return coerce_date_value(match.group("date")) or date.today()
    if filepath.exists():
        return datetime.fromtimestamp(filepath.stat().st_mtime).date()
    return date.today()


def normalize_catalog(parts: list[str]) -> str:
    return CATALOG_DELIMITER.join(parts)


def parse_catalog_parts(value: Any) -> list[str]:
    if not isinstance(value, str):
        raise ValueError("front matter 必须提供 catalog 字段。")

    parts = [part.strip() for part in value.split(CATALOG_DELIMITER)]
    if len(parts) != CATALOG_LEVELS or any(not part for part in parts):
        raise ValueError("catalog 必须是两级目录，例如 ai框架-openclaw。")
    return parts


def parse_catalog_filter(value: Optional[str]) -> list[str]:
    if value is None:
        return []

    parts = [part.strip() for part in value.split(CATALOG_DELIMITER)]
    if not parts or any(not part for part in parts):
        return []
    return parts[:CATALOG_LEVELS]


def catalog_matches(post: dict[str, Any], selected_parts: list[str]) -> bool:
    if not selected_parts:
        return True
    return post["catalog_parts"][: len(selected_parts)] == selected_parts


def normalize_markdown_dir(path: Path) -> str:
    parent = path.parent
    return "" if str(parent) == "." else parent.as_posix()


def parse_post_document(document: Any, source_name: str, fallback_date: date) -> dict[str, Any]:
    # 这里是标准的“front matter/document -> post dict”转换逻辑，
    # repository 读取文章和上传校验都走这一套。
    metadata = document.metadata or {}
    fallback_date_text, fallback_slug = infer_fallbacks(source_name, fallback_date)
    catalog_parts = parse_catalog_parts(metadata.get("catalog"))

    content = document.content.strip()
    slug = str(metadata.get("slug") or fallback_slug).strip() or fallback_slug
    title = str(metadata.get("title") or "").strip() or extract_title(content, fallback_slug)
    date_text = normalize_date(metadata.get("date"), fallback_date_text)
    updated_text = normalize_optional_date(metadata.get("updated"))
    summary = str(metadata.get("summary") or "").strip() or build_summary(content)
    asset_root = str(metadata.get("asset_root") or "").strip()
    source_markdown_dir = str(metadata.get("source_markdown_dir") or "").strip().replace("\\", "/").strip("/")
    word_count = estimate_word_count(content)
    content_html, toc_html = render_markdown(content)

    if asset_root:
        content_html = rewrite_uploaded_asset_urls(content_html, asset_root, source_markdown_dir)

    return {
        "slug": slug,
        "title": title,
        "date": date_text,
        "updated": updated_text,
        "sort_date": parse_sort_date(metadata.get("date"), fallback_date),
        "catalog": normalize_catalog(catalog_parts),
        "catalog_parts": catalog_parts,
        "summary": summary,
        "content_md": content,
        "content_html": content_html,
        "toc_html": toc_html,
        "word_count": word_count,
        "reading_time": estimate_reading_time(word_count),
        "source_name": source_name,
    }


def parse_post_file(filepath: Path) -> dict[str, Any]:
    raw_text = filepath.read_text(encoding="utf-8")
    document = load_markdown_document(raw_text)
    relative_path = filepath.relative_to(POSTS_DIR)
    metadata = document.metadata or {}
    metadata.setdefault("asset_root", POST_ASSETS_URL_PREFIX)
    metadata.setdefault("source_markdown_dir", normalize_markdown_dir(relative_path))
    document.metadata = metadata
    return {
        **parse_post_document(document, relative_path.as_posix(), get_file_fallback_date(filepath)),
        "storage_path": relative_path.as_posix(),
    }


def build_query_path(path: str, **params: Any) -> str:
    clean_params: dict[str, Any] = {}
    for key, value in params.items():
        if value in (None, ""):
            continue
        if key == "page" and int(value) == 1:
            continue
        clean_params[key] = value

    query = urlencode(clean_params, doseq=True)
    return f"{path}?{query}" if query else path


def build_catalog_links(catalog_parts: list[str]) -> list[dict[str, str]]:
    links: list[dict[str, str]] = []
    prefix_parts: list[str] = []
    for part in catalog_parts:
        prefix_parts.append(part)
        links.append(
            {
                "name": part,
                "path": build_query_path("/", catalog=normalize_catalog(prefix_parts)),
            }
        )
    return links


def decorate_post(post: dict[str, Any]) -> dict[str, Any]:
    # 模板需要的链接字段在这里补齐，避免 repository 和解析逻辑混入展示层细节。
    # 注意：view_count 需要在调用处单独添加（因为需要查询数据库）
    return {
        **post,
        "detail_path": f"/posts/{quote(post['slug'])}",
        "catalog_links": build_catalog_links(post["catalog_parts"]),
        "catalog_display": " / ".join(post["catalog_parts"]),
        "view_count": post.get("view_count", 0),
    }


def build_catalog_tree(posts: list[dict[str, Any]], active_catalog: Optional[str]) -> list[dict[str, Any]]:
    # 统一生成稳定的两级目录树，页面和 API 都直接复用，避免各自重复分组。
    active_parts = parse_catalog_filter(active_catalog)
    tree: dict[str, Any] = {}

    for post in posts:
        first_name, second_name = post["catalog_parts"]
        first_node = tree.setdefault(first_name, {"name": first_name, "count": 0, "children": {}})
        first_node["count"] += 1
        second_node = first_node["children"].setdefault(second_name, {"name": second_name, "count": 0})
        second_node["count"] += 1

    serialized_tree: list[dict[str, Any]] = []
    for first_name in sorted(tree):
        first_data = tree[first_name]
        first_parts = [first_name]
        first_node = {
            "name": first_name,
            "count": first_data["count"],
            "path": build_query_path("/", catalog=normalize_catalog(first_parts)),
            "active": active_parts[:1] == first_parts,
            "children": [],
        }

        for second_name in sorted(first_data["children"]):
            second_data = first_data["children"][second_name]
            second_parts = [first_name, second_name]
            first_node["children"].append(
                {
                    "name": second_name,
                    "count": second_data["count"],
                    "path": build_query_path("/", catalog=normalize_catalog(second_parts)),
                    "active": active_parts == second_parts,
                }
            )

        serialized_tree.append(first_node)

    return serialized_tree


def build_catalog_api_tree(posts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    tree = build_catalog_tree(posts, None)
    for first_node in tree:
        first_node.pop("active", None)
        for second_node in first_node["children"]:
            second_node.pop("active", None)
    return tree
