from pathlib import Path
from typing import Any

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # App
    app_title: str = "cxxxxxx"
    app_version: str = "2.1.0"

    # Paths
    posts_dir: Path = Field(default_factory=lambda: Path(__file__).resolve().parents[2] / "posts")
    static_dir: Path = Field(default_factory=lambda: Path(__file__).resolve().parents[2] / "static")
    uploads_dir: Path = Field(default_factory=lambda: Path(__file__).resolve().parents[2] / "static" / "uploads")
    templates_dir: Path = Field(default_factory=lambda: Path(__file__).resolve().parents[2] / "templates")
    frontend_dir: Path = Field(default_factory=lambda: Path(__file__).resolve().parents[2].parent / "web")
    frontend_dist_dir: Path = Field(default_factory=lambda: Path(__file__).resolve().parents[2].parent / "web" / "dist")
    post_assets_url_prefix: str = "/post-assets"

    # Site info
    site_name: str = "cx daily"
    site_author: str = "cx"
    site_tagline: str = "简单分享"
    site_location: str = "Shanghai / Remote"
    site_github_url: str = "https://github.com/CXXXXXXX-agent"

    @property
    def site_info(self) -> dict[str, Any]:
        return {
            "name": self.site_name,
            "author": self.site_author,
            "tagline": self.site_tagline,
            "location": self.site_location,
            "github_url": self.site_github_url,
        }

    # Markdown
    markdown_extras: dict[str, Any] = {
        "fenced-code-blocks": None,
        "code-friendly": None,
        "tables": None,
        "strike": None,
        "task_list": None,
        "header-ids": None,
        "target-blank-links": None,
        "cuddled-lists": None,
        "toc": {"depth": 3},
    }

    # Upload limits
    page_size: int = 6
    max_upload_size: int = 2 * 1024 * 1024
    max_upload_package_size: int = 32 * 1024 * 1024
    max_upload_package_files: int = 200
    max_asset_file_size: int = 10 * 1024 * 1024
    allowed_suffixes: set[str] = {".md", ".markdown"}
    ignored_upload_filenames: set[str] = {".ds_store", "thumbs.db"}
    catalog_levels: int = 2
    catalog_delimiter: str = "-"

    # Auth
    secret_key: str = "change-me-in-production"
    algorithm: str = "HS256"
    access_token_expire_days: int = 7
    admin_username: str = "admin"
    admin_password: str = "password"

    # CORS
    cors_allow_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8080",
        "http://127.0.0.1:8080",
        "http://8.147.57.57",
        "http://8.147.57.57:80",
    ]

    # MySQL
    mysql_host: str = "localhost"
    mysql_port: int = 3306
    mysql_user: str = "root"
    mysql_password: str = "root"
    mysql_database: str = "cx_blog"

    def model_post_init(self, *args, **kwargs) -> None:
        self.posts_dir.mkdir(exist_ok=True)
        self.static_dir.mkdir(exist_ok=True)
        self.uploads_dir.mkdir(parents=True, exist_ok=True)

    def get_upload_limits(self) -> dict[str, int]:
        return {
            "single_markdown_mb": self.max_upload_size // (1024 * 1024),
            "package_mb": self.max_upload_package_size // (1024 * 1024),
            "package_files": self.max_upload_package_files,
            "asset_mb": self.max_asset_file_size // (1024 * 1024),
        }


settings = Settings()


def get_upload_limits() -> dict[str, int]:
    """Backward-compatible function alias."""
    return settings.get_upload_limits()


# Uppercase aliases for backward compatibility
APP_TITLE = settings.app_title
APP_VERSION = settings.app_version
POSTS_DIR = settings.posts_dir
STATIC_DIR = settings.static_dir
UPLOADS_DIR = settings.uploads_dir
TEMPLATES_DIR = settings.templates_dir
POST_ASSETS_URL_PREFIX = settings.post_assets_url_prefix
SITE_INFO = settings.site_info
PAGE_SIZE = settings.page_size
MAX_UPLOAD_SIZE = settings.max_upload_size
MAX_UPLOAD_PACKAGE_SIZE = settings.max_upload_package_size
MAX_UPLOAD_PACKAGE_FILES = settings.max_upload_package_files
MAX_ASSET_FILE_SIZE = settings.max_asset_file_size
ALLOWED_SUFFIXES = settings.allowed_suffixes
IGNORED_UPLOAD_FILENAMES = settings.ignored_upload_filenames
MARKDOWN_EXTRAS = settings.markdown_extras
CATALOG_LEVELS = settings.catalog_levels
CATALOG_DELIMITER = settings.catalog_delimiter
