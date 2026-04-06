import re
from datetime import date
from pathlib import Path
from typing import Any, Optional

from blog.core.config import ALLOWED_SUFFIXES, POSTS_DIR
from blog.services.post_service import coerce_date_value, format_storage_date, parse_post_file

INVALID_STORAGE_NAME_PATTERN = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')
FILENAME_DATE_PREFIX_PATTERN = re.compile(r"^\d{4}-\d{1,2}-\d{1,2}(?:[_-].+)?$")


def _iter_post_files() -> list[Path]:
    return sorted(
        filepath
        for filepath in POSTS_DIR.rglob("*")
        if filepath.is_file() and filepath.suffix.lower() in ALLOWED_SUFFIXES
    )


def sanitize_storage_name(value: str) -> str:
    clean_value = INVALID_STORAGE_NAME_PATTERN.sub("-", value).strip().strip(".")
    clean_value = re.sub(r"\s+", "_", clean_value)
    return clean_value or "post"


def build_post_storage_root(date_text: str) -> Path:
    parsed_date = coerce_date_value(date_text) or date.today()
    folder_name = format_storage_date(parsed_date)
    target_root = POSTS_DIR / folder_name
    counter = 2
    while target_root.exists():
        target_root = POSTS_DIR / f"{folder_name}-{counter}"
        counter += 1
    return target_root


def build_post_storage_filename(date_text: str, preferred_name: str, fallback_stem: str = "") -> str:
    parsed_date = coerce_date_value(date_text) or date.today()
    storage_date = format_storage_date(parsed_date)
    source_path = Path(preferred_name)
    suffix = source_path.suffix.lower() if source_path.suffix.lower() in ALLOWED_SUFFIXES else ".md"

    raw_stem = source_path.stem.strip() or fallback_stem.strip() or "post"
    clean_stem = sanitize_storage_name(raw_stem)
    if not FILENAME_DATE_PREFIX_PATTERN.match(clean_stem):
        clean_stem = sanitize_storage_name(f"{storage_date}_{clean_stem}")

    return f"{clean_stem}{suffix}"


def load_all_posts() -> list[dict[str, Any]]:
    posts: list[dict[str, Any]] = []
    for filepath in _iter_post_files():
        try:
            posts.append(parse_post_file(filepath))
        except Exception as exc:
            print(f"Failed to parse {filepath.relative_to(POSTS_DIR).as_posix()}: {exc}")

    posts.sort(key=lambda item: (item["sort_date"], item["slug"]), reverse=True)
    return posts


def find_post(slug: str, posts: Optional[list[dict[str, Any]]] = None) -> Optional[dict[str, Any]]:
    source = posts if posts is not None else load_all_posts()
    for post in source:
        if post["slug"] == slug:
            return post
    return None


def build_post_storage_path(date_text: str, preferred_name: str, fallback_stem: str = "") -> Path:
    target_root = build_post_storage_root(date_text)
    filename = build_post_storage_filename(date_text, preferred_name, fallback_stem=fallback_stem)
    return target_root / filename
