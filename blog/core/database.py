import logging
from datetime import date
from typing import Optional

import pymysql
from pymysql.cursors import DictCursor

from blog.core.config import settings

logger = logging.getLogger(__name__)

_connection: Optional[pymysql.Connection] = None
_db_available = False


def is_db_available() -> bool:
    """检查数据库是否可用"""
    return _db_available


def get_connection() -> pymysql.Connection:
    """获取数据库连接（单例）"""
    global _connection
    if _connection is None or not _connection.open:
        _connection = pymysql.connect(
            host=settings.mysql_host,
            port=settings.mysql_port,
            user=settings.mysql_user,
            password=settings.mysql_password,
            database=settings.mysql_database,
            charset="utf8mb4",
            cursorclass=DictCursor,
            autocommit=True,
        )
    return _connection


def init_database() -> None:
    """初始化数据库和表"""
    global _db_available
    try:
        # 先连接到 MySQL 服务器（不指定数据库）
        conn = pymysql.connect(
            host=settings.mysql_host,
            port=settings.mysql_port,
            user=settings.mysql_user,
            password=settings.mysql_password,
            charset="utf8mb4",
            cursorclass=DictCursor,
        )

        try:
            with conn.cursor() as cursor:
                # 创建数据库（如果不存在）
                cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{settings.mysql_database}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
                cursor.execute(f"USE `{settings.mysql_database}`")

                # 创建浏览量表
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS `post_views` (
                        `id` BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
                        `post_slug` VARCHAR(255) NOT NULL,
                        `view_date` DATE NOT NULL,
                        `view_count` BIGINT NOT NULL DEFAULT 0,
                        UNIQUE KEY `uk_slug_date` (`post_slug`, `view_date`),
                        KEY `idx_slug` (`post_slug`),
                        KEY `idx_date` (`view_date`)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """)
            conn.commit()
            _db_available = True
            logger.info("Database initialized successfully")
        finally:
            conn.close()
    except Exception as e:
        _db_available = False
        logger.warning(f"Database unavailable, view count will default to 0: {e}")


def increment_view(slug: str, view_date: Optional[date] = None) -> None:
    """增加文章浏览量"""
    if not _db_available:
        return

    try:
        if view_date is None:
            view_date = date.today()

        conn = get_connection()
        with conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO `post_views` (`post_slug`, `view_date`, `view_count`)
                VALUES (%s, %s, 1)
                ON DUPLICATE KEY UPDATE `view_count` = `view_count` + 1
                """,
                (slug, view_date),
            )
    except Exception as e:
        logger.warning(f"Failed to increment view count: {e}")


def get_total_views(slug: str) -> int:
    """获取文章总浏览量"""
    if not _db_available:
        return 0

    try:
        conn = get_connection()
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT SUM(`view_count`) as total FROM `post_views` WHERE `post_slug` = %s",
                (slug,),
            )
            result = cursor.fetchone()
            return result["total"] or 0 if result else 0  # type: ignore[index]
    except Exception as e:
        logger.warning(f"Failed to get view count: {e}")
        return 0


def get_daily_views(slug: str, days: int = 30) -> list[dict]:
    """获取最近N天的浏览量"""
    if not _db_available:
        return []

    try:
        conn = get_connection()
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT `view_date`, `view_count`
                FROM `post_views`
                WHERE `post_slug` = %s AND `view_date` >= DATE_SUB(CURDATE(), INTERVAL %s DAY)
                ORDER BY `view_date` ASC
                """,
                (slug, days),
            )
            return cursor.fetchall()  # type: ignore[return-value]
    except Exception as e:
        logger.warning(f"Failed to get daily views: {e}")
        return []