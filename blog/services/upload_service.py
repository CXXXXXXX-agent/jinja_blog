import shutil
from datetime import date
from pathlib import Path, PurePosixPath
from typing import Any

from fastapi import UploadFile

from blog.core.config import (
    ALLOWED_SUFFIXES,
    IGNORED_UPLOAD_FILENAMES,
    MAX_ASSET_FILE_SIZE,
    MAX_UPLOAD_PACKAGE_FILES,
    MAX_UPLOAD_PACKAGE_SIZE,
    MAX_UPLOAD_SIZE,
    POSTS_DIR,
)
from blog.repositories.post_repository import (
    build_post_storage_filename,
    build_post_storage_path,
    build_post_storage_root,
    load_all_posts,
)
from blog.services.post_service import load_markdown_document, parse_post_document


def normalize_upload_path(raw_path: str) -> PurePosixPath:
    # 先把浏览器传来的相对路径标准化，并在最前面拦掉路径穿越。
    clean_text = raw_path.replace("\\", "/").strip().strip("/")
    if not clean_text:
        raise ValueError("上传目录里存在空路径，请重新选择文件夹。")

    parts: list[str] = []
    for part in PurePosixPath(clean_text).parts:
        if part in ("", "."):
            continue
        if part == "..":
            raise ValueError("上传目录里包含非法路径。")
        parts.append(part)

    if not parts:
        raise ValueError("上传目录里存在空路径，请重新选择文件夹。")
    return PurePosixPath(*parts)


def split_common_upload_root(paths: list[PurePosixPath]) -> tuple[list[PurePosixPath], str]:
    # 浏览器通常会传 "folder/file.ext" 这种路径；这里去掉共同的根目录，
    # 让后续保存结构不受用户本地文件夹名字影响。
    if not paths:
        return [], ""

    root = paths[0].parts[0] if paths[0].parts else None
    if root and all(len(path.parts) >= 2 and path.parts[0] == root for path in paths):
        return [PurePosixPath(*path.parts[1:]) for path in paths], root
    return paths, ""


def is_ignored_upload_path(path: PurePosixPath) -> bool:
    return any(part == "__MACOSX" for part in path.parts) or path.name.lower() in IGNORED_UPLOAD_FILENAMES


async def read_uploaded_package_entries(
    package_files: list[UploadFile],
    relative_paths: list[str],
) -> tuple[list[dict[str, Any]], str]:
    # 这一层只负责读取和标准化上传目录。
    # 真正的 Markdown 校验放在后面，这样“检测”和“保存”可以复用同一套规则。
    if not package_files:
        raise ValueError("请先选择文章文件夹。")
    if len(package_files) != len(relative_paths):
        raise ValueError("目录里的文件路径信息不完整，请重新选择文件夹后再上传。")
    if len(package_files) > MAX_UPLOAD_PACKAGE_FILES:
        raise ValueError(f"单次最多上传 {MAX_UPLOAD_PACKAGE_FILES} 个文件。")

    raw_paths = [normalize_upload_path(path) for path in relative_paths]
    normalized_paths, folder_name = split_common_upload_root(raw_paths)
    package_entries: list[dict[str, Any]] = []
    total_size = 0
    seen_paths: set[str] = set()

    for upload_file, relative_path in zip(package_files, normalized_paths):
        if is_ignored_upload_path(relative_path):
            continue

        relative_path_text = relative_path.as_posix()
        if relative_path_text in seen_paths:
            raise ValueError(f"目录里存在重复文件路径：{relative_path_text}")
        seen_paths.add(relative_path_text)

        raw_bytes = await upload_file.read()
        total_size += len(raw_bytes)
        if total_size > MAX_UPLOAD_PACKAGE_SIZE:
            raise ValueError("整个文章目录不能超过 32MB。")

        package_entries.append(
            {
                "relative_path": relative_path,
                "bytes": raw_bytes,
                "suffix": relative_path.suffix.lower(),
                "size": len(raw_bytes),
            }
        )

    if not package_entries:
        raise ValueError("文件夹里没有可上传的内容。")

    return package_entries, folder_name


def build_package_structure(package_entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    # 把扁平的文件列表转换成目录树，前端可以直接渲染，不需要自己再拆路径。
    tree: dict[str, Any] = {}

    for entry in package_entries:
        current_level = tree
        path = entry["relative_path"]
        for part in path.parts[:-1]:
            current_level = current_level.setdefault(
                part,
                {"type": "directory", "name": part, "children": {}},
            )["children"]

        current_level[path.name] = {
            "type": "file",
            "name": path.name,
            "size": entry["size"],
            "is_markdown": entry["suffix"] in ALLOWED_SUFFIXES,
        }

    def serialize(nodes: dict[str, Any]) -> list[dict[str, Any]]:
        serialized: list[dict[str, Any]] = []
        for name in sorted(nodes):
            node = nodes[name]
            if node["type"] == "directory":
                serialized.append(
                    {
                        "type": "directory",
                        "name": node["name"],
                        "children": serialize(node["children"]),
                    }
                )
            else:
                serialized.append(
                    {
                        "type": "file",
                        "name": node["name"],
                        "size": node["size"],
                        "is_markdown": node["is_markdown"],
                    }
                )
        return serialized

    return serialize(tree)


def build_package_validation_response(result: dict[str, Any]) -> dict[str, Any]:
    # 这里只返回前端真正需要的字段；内部流程字段继续留在 service 结果里，
    # 供最终保存时继续使用。
    preview = result.get("preview")
    if preview:
        preview = {
            "title": preview["title"],
            "slug": preview["slug"],
            "date": preview["date"],
            "updated": preview["updated"],
            "catalog": preview["catalog"],
            "reading_time": preview["reading_time"],
            "word_count": preview["word_count"],
            "markdown_path": result["markdown_path"],
        }

    return {
        "valid": result["valid"],
        "summary": result["summary"],
        "checks": result["checks"],
        "structure": result["structure"],
        "preview": preview,
    }


def inspect_uploaded_package_entries(
    package_entries: list[dict[str, Any]],
    folder_name: str,
) -> dict[str, Any]:
    # 检测结果里故意同时保留“前端展示字段”和少量“内部流程字段”，
    # 这样检测接口和真正上传可以严格共用一套规则。
    markdown_entries = [entry for entry in package_entries if entry["suffix"] in ALLOWED_SUFFIXES]
    total_size = sum(entry["size"] for entry in package_entries)
    asset_entries = [entry for entry in package_entries if entry["suffix"] not in ALLOWED_SUFFIXES]
    result: dict[str, Any] = {
        "valid": True,
        "summary": {
            "folder_name": folder_name or "当前目录",
            "file_count": len(package_entries),
            "total_size": total_size,
            "markdown_count": len(markdown_entries),
            "asset_count": len(asset_entries),
        },
        "checks": [],
        "structure": build_package_structure(package_entries),
        "preview": None,
        "markdown_path": None,
        "_markdown_entry": None,
    }

    checks = result["checks"]
    checks.append(
        {
            "label": "目录体积",
            "status": "success",
            "detail": f"共 {len(package_entries)} 个文件，总大小 {total_size} 字节。",
        }
    )

    if not markdown_entries:
        result["valid"] = False
        checks.append({"label": "Markdown 文件", "status": "error", "detail": "目录里没有找到 Markdown 文件。"})
        return result

    if len(markdown_entries) > 1:
        result["valid"] = False
        checks.append(
            {
                "label": "Markdown 文件",
                "status": "error",
                "detail": f"目录里找到了 {len(markdown_entries)} 个 Markdown 文件，只能保留 1 个。",
            }
        )
        return result

    markdown_entry = markdown_entries[0]
    result["_markdown_entry"] = markdown_entry
    result["markdown_path"] = markdown_entry["relative_path"].as_posix()
    checks.append(
        {
            "label": "Markdown 文件",
            "status": "success",
            "detail": f"检测到 Markdown 文件：{result['markdown_path']}",
        }
    )

    if not markdown_entry["bytes"]:
        result["valid"] = False
        checks.append({"label": "Markdown 内容", "status": "error", "detail": "Markdown 文件不能为空。"})
        return result

    if markdown_entry["size"] > MAX_UPLOAD_SIZE:
        result["valid"] = False
        checks.append(
            {
                "label": "Markdown 大小",
                "status": "error",
                "detail": f"Markdown 文件不能超过 {MAX_UPLOAD_SIZE // (1024 * 1024)} MB。",
            }
        )
        return result

    try:
        text = markdown_entry["bytes"].decode("utf-8-sig")
    except UnicodeDecodeError:
        result["valid"] = False
        checks.append({"label": "编码检查", "status": "error", "detail": "请使用 UTF-8 编码保存 Markdown 文件。"})
        return result
    checks.append({"label": "编码检查", "status": "success", "detail": "Markdown 编码有效。"})

    try:
        document = load_markdown_document(text)
    except Exception:
        result["valid"] = False
        checks.append({"label": "front matter", "status": "error", "detail": "Markdown 解析失败，请检查 front matter 格式。"})
        return result
    checks.append({"label": "front matter", "status": "success", "detail": "front matter 解析通过。"})

    try:
        preview = parse_post_document(document, markdown_entry["relative_path"].name, date.today())
    except Exception as exc:
        result["valid"] = False
        checks.append({"label": "文章元数据", "status": "error", "detail": str(exc)})
        return result

    if not preview["content_md"]:
        result["valid"] = False
        checks.append({"label": "正文检查", "status": "error", "detail": "文章正文不能为空。"})
        return result

    checks.append({"label": "正文检查", "status": "success", "detail": "正文内容有效。"})

    existing_slugs = {post["slug"] for post in load_all_posts()}
    if preview["slug"] in existing_slugs:
        result["valid"] = False
        checks.append(
            {
                "label": "Slug 检查",
                "status": "error",
                "detail": f"文章 slug “{preview['slug']}” 已存在，请修改后重试。",
            }
        )
        return result

    checks.append({"label": "Slug 检查", "status": "success", "detail": f"slug “{preview['slug']}” 可用。"})

    oversized_assets = [
        entry["relative_path"].as_posix()
        for entry in asset_entries
        if entry["size"] > MAX_ASSET_FILE_SIZE
    ]
    if oversized_assets:
        result["valid"] = False
        checks.append(
            {
                "label": "资源检查",
                "status": "error",
                "detail": f"以下资源超过 {MAX_ASSET_FILE_SIZE // (1024 * 1024)} MB：{', '.join(oversized_assets[:3])}",
            }
        )
        return result

    checks.append(
        {
            "label": "资源检查",
            "status": "success",
            "detail": f"共 {len(asset_entries)} 个资源文件，大小均有效。",
        }
    )

    result["preview"] = preview

    return result


async def save_uploaded_package(package_files: list[UploadFile], relative_paths: list[str]) -> dict[str, Any]:
    try:
        package_entries, folder_name = await read_uploaded_package_entries(package_files, relative_paths)
        inspection = inspect_uploaded_package_entries(package_entries, folder_name)
        if not inspection["valid"]:
            error_detail = next(
                (check["detail"] for check in inspection["checks"] if check["status"] == "error"),
                "目录检测未通过，请检查后重试。",
            )
            raise ValueError(error_detail)

        preview = inspection["preview"]
        if preview is None:
            raise ValueError("目录检测未通过，请检查后重试。")

        markdown_entry = inspection["_markdown_entry"]
        if markdown_entry is None:
            raise ValueError("目录检测未通过，请检查后重试。")

        target_root = build_post_storage_root(preview["date"])
        markdown_relative_path = markdown_entry["relative_path"]
        markdown_target_path = target_root / Path(*markdown_relative_path.parent.parts) / build_post_storage_filename(
            preview["date"],
            markdown_relative_path.name,
            fallback_stem=preview["slug"],
        )
        asset_count = 0

        try:
            # 先落资源文件，再写 Markdown，
            # 避免文章里引用了实际上并没有成功保存的资源。
            for entry in package_entries:
                if entry is markdown_entry:
                    continue

                asset_target_path = target_root / Path(*entry["relative_path"].parts)
                asset_target_path.parent.mkdir(parents=True, exist_ok=True)
                asset_target_path.write_bytes(entry["bytes"])
                asset_count += 1

            markdown_target_path.parent.mkdir(parents=True, exist_ok=True)
            markdown_target_path.write_bytes(markdown_entry["bytes"])
        except Exception:
            if target_root.exists():
                shutil.rmtree(target_root, ignore_errors=True)
            raise

        return {
            "slug": preview["slug"],
            "filename": markdown_target_path.relative_to(POSTS_DIR).as_posix(),
            "asset_count": asset_count,
        }
    finally:
        for upload_file in package_files:
            await upload_file.close()
