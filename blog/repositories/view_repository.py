from datetime import date
from typing import Optional

from blog.core.database import get_daily_views, get_total_views, increment_view


def add_view(slug: str, view_date: Optional[date] = None) -> None:
    """增加文章浏览量"""
    increment_view(slug, view_date)


def get_views(slug: str) -> int:
    """获取文章总浏览量"""
    return get_total_views(slug)


def get_views_by_date(slug: str, days: int = 30) -> list[dict]:
    """获取最近N天的浏览量"""
    return get_daily_views(slug, days)