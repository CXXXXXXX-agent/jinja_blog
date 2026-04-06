import math
from typing import Any, Optional

from fastapi.responses import RedirectResponse

from blog.core.config import PAGE_SIZE, SITE_INFO, get_upload_limits
from blog.repositories.post_repository import find_post, load_all_posts
from blog.repositories.view_repository import add_view, get_views
from blog.services.admin_service import build_admin_editor_post
from blog.services.post_service import (
    build_catalog_api_tree,
    build_catalog_tree,
    build_query_path,
    catalog_matches,
    decorate_post,
    parse_catalog_filter,
)

# 这里负责把 repository 返回的数据整理成页面或 API 可直接消费的结构，
# 不直接处理 FastAPI request，也不直接操作文件系统。

def build_home_page_context(catalog: Optional[str], page: int, search_query: Optional[str] = None) -> dict[str, Any] | RedirectResponse:
    all_posts = load_all_posts()

    # 处理搜索
    if search_query and search_query.strip():
        search_term = search_query.strip().lower()
        base_posts = [
            post for post in all_posts
            if search_term in post.get("title", "").lower()
            or search_term in post.get("summary", "").lower()
        ]
        search_active = True
    else:
        base_posts = all_posts
        search_active = False

    # 处理分类筛选
    selected_catalog_parts = parse_catalog_filter(catalog)
    active_catalog = "-".join(selected_catalog_parts) if selected_catalog_parts else None

    if selected_catalog_parts:
        filtered_posts = [post for post in base_posts if catalog_matches(post, selected_catalog_parts)]
    else:
        filtered_posts = base_posts

    total_filtered = len(filtered_posts)
    total_pages = max(1, math.ceil(total_filtered / PAGE_SIZE))

    if total_filtered and page > total_pages:
        return RedirectResponse(build_query_path("/", catalog=active_catalog, page=total_pages), status_code=303)

    start = (page - 1) * PAGE_SIZE
    end = start + PAGE_SIZE
    # 为文章添加浏览量
    posts_with_views = []
    for post in filtered_posts[start:end]:
        post_with_views = {**post, "view_count": get_views(post["slug"])}
        posts_with_views.append(decorate_post(post_with_views))
    visible_posts = posts_with_views

    def build_page_path(p: int) -> str:
        params = {}
        if active_catalog:
            params["catalog"] = active_catalog
        if search_query:
            params["q"] = search_query
        return build_query_path("/", page=p, **params)

    return {
        "page_title": f"{SITE_INFO['name']} | 文件博客",
        "posts": visible_posts,
        "active_catalog": active_catalog,
        "catalog_tree": build_catalog_tree(all_posts, active_catalog),
        "total_articles": len(all_posts),
        "filtered_total": total_filtered,
        "page": page,
        "total_pages": total_pages,
        "search_query": search_query if search_active else None,
        "previous_page_path": build_query_path("/", catalog=active_catalog, page=page - 1) if page > 1 else None,
        "next_page_path": build_query_path("/", catalog=active_catalog, page=page + 1) if page < total_pages else None,
        "build_page_path": build_page_path,
    }


def build_post_detail_page_context(slug: str) -> Optional[dict[str, Any]]:
    all_posts = load_all_posts()
    post = find_post(slug, posts=all_posts)
    if post is None:
        return None

    # 增加浏览量
    add_view(slug)
    # 获取浏览量
    view_count = get_views(slug)

    # 为文章添加浏览量
    post_with_views = {**post, "view_count": view_count}

    return {
        "page_title": f"{post['title']} | {SITE_INFO['name']}",
        "post": decorate_post(post_with_views),
        "catalog_tree": build_catalog_tree(all_posts, post["catalog"]),
        "active_catalog": post["catalog"],
        "total_articles": len(all_posts),
    }


def build_not_found_context() -> dict[str, Any]:
    all_posts = load_all_posts()
    return {
        "page_title": f"文章不存在 | {SITE_INFO['name']}",
        "page_description": "抱歉，您访问的文章不存在。",
        "catalog_tree": build_catalog_tree(all_posts, None),
        "total_articles": len(all_posts),
    }


def build_admin_edit_page_context(slug: str, error: Optional[str] = None) -> Optional[dict[str, Any]]:
    all_posts = load_all_posts()

    # 查找文章
    post = None
    for p in all_posts:
        if p["slug"] == slug:
            post = p
            break

    if post is None:
        return None

    try:
        editor_post = build_admin_editor_post(
            slug,
            posts=all_posts,
        )
    except ValueError:
        return None

    context = {
        "page_title": f"编辑 {editor_post['title']} | {SITE_INFO['name']}",
        "active_admin_view": "manage",
        "upload_view_path": "/admin/upload",
        "manage_view_path": "/admin/manage",
        "editor_post": editor_post,
        "total_articles": len(all_posts),
    }

    if error:
        context["notice"] = {"kind": "error", "text": error}

    return context


def build_admin_upload_page_context(
    status: Optional[str],
    slug: Optional[str],
    filename: Optional[str],
    assets: int,
    error: Optional[str],
    edit: Optional[str] = None,
    view: Optional[str] = None,
    draft_markdown: Optional[str] = None,
    draft_primary_catalog: Optional[str] = None,
    draft_secondary_catalog: Optional[str] = None,
) -> dict[str, Any]:
    all_posts = load_all_posts()
    # 统一按发布日期倒序排列
    sorted_posts = sorted(all_posts, key=lambda p: p.get("date", ""), reverse=True)

    requested_view = (view or "").strip().lower()
    if requested_view in {"upload", "manage"}:
        active_admin_view = requested_view
    elif edit or status in {"uploaded", "updated", "deleted"}:
        active_admin_view = "manage"
    elif error:
        active_admin_view = "upload"
    else:
        active_admin_view = "manage" if all_posts else "upload"

    selected_slug = None
    if active_admin_view == "manage":
        visible_slugs = {post["slug"] for post in sorted_posts}
        preferred_slug = edit or (slug if status in {"uploaded", "updated"} else None)
        if preferred_slug and preferred_slug in visible_slugs:
            selected_slug = preferred_slug
        elif sorted_posts:
            selected_slug = sorted_posts[0]["slug"]
    notice: Optional[dict[str, str]] = None

    if error:
        notice = {"kind": "error", "text": error}
    elif status == "uploaded" and slug and filename:
        asset_text = f" 并同步了 {assets} 个资源文件。" if assets else ""
        notice = {
            "kind": "success",
            "text": f"已上传 {filename}，文章已经写入 posts 目录。{asset_text}",
            "link": f"/posts/{slug}",
            "link_label": "查看文章",
        }
    elif status == "updated" and slug and filename:
        notice = {
            "kind": "success",
            "text": f"已保存 {filename}，文章内容已更新。",
            "link": f"/posts/{slug}",
            "link_label": "查看文章",
        }
    elif status == "deleted" and filename:
        notice = {
            "kind": "success",
            "text": f"已删除 {filename}，关联文章资源也已一并处理。",
        }

    editor_post: Optional[dict[str, Any]] = None
    if selected_slug:
        try:
            editor_post = build_admin_editor_post(
                selected_slug,
                draft_markdown=draft_markdown,
                draft_primary_catalog=draft_primary_catalog,
                draft_secondary_catalog=draft_secondary_catalog,
                posts=all_posts,
            )
        except ValueError:
            if notice is None:
                notice = {"kind": "error", "text": "选中的文章不存在，已为你刷新文章列表。"}

    managed_posts = [
        {
            **decorate_post({**post, "view_count": get_views(post["slug"])}),
            "selected": post["slug"] == (editor_post or {}).get("slug"),
            "editor_path": f"/admin/upload?view=manage&edit={post['slug']}",
            "detail_path": f"/posts/{post['slug']}",
            "storage_path": str(post.get("storage_path") or ""),
            "download_path": f"/admin/download/{post['slug']}",
        }
        for post in sorted_posts
    ]

    return {
        "page_title": f"文章管理台 | {SITE_INFO['name']}",
        "notice": notice,
        "upload_limits": get_upload_limits(),
        "active_admin_view": active_admin_view,
        "upload_view_path": "/admin/upload?view=upload",
        "manage_view_path": "/admin/upload?view=manage",
        "managed_posts_filtered_total": len(sorted_posts),
        "managed_posts": managed_posts,
        "editor_post": editor_post,
        "catalog_tree": build_catalog_tree(all_posts, None),
        "total_articles": len(all_posts),
    }


def build_posts_api_payload(catalog: Optional[str], page: int, page_size: int) -> dict[str, Any]:
    all_posts = load_all_posts()
    selected_catalog_parts = parse_catalog_filter(catalog)
    if selected_catalog_parts:
        all_posts = [post for post in all_posts if catalog_matches(post, selected_catalog_parts)]

    total = len(all_posts)
    start = (page - 1) * page_size
    end = start + page_size
    paged_posts = all_posts[start:end]

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "posts": [
            {
                "slug": post["slug"],
                "title": post["title"],
                "date": post["date"],
                "updated": post["updated"],
                "catalog": post["catalog"],
                "catalog_parts": post["catalog_parts"],
                "summary": post["summary"],
                "reading_time": post["reading_time"],
            }
            for post in paged_posts
        ],
    }


def get_post_api_payload(slug: str) -> Optional[dict[str, Any]]:
    return find_post(slug)


def build_catalogs_api_payload() -> dict[str, Any]:
    return {"catalogs": build_catalog_api_tree(load_all_posts())}


def build_search_payload(query: Optional[str], page: int, page_size: int) -> dict[str, Any]:
    all_posts = load_all_posts()

    if query and query.strip():
        search_term = query.strip().lower()
        # 搜索标题和摘要
        filtered_posts = [
            post for post in all_posts
            if search_term in post.get("title", "").lower()
            or search_term in post.get("summary", "").lower()
        ]
    else:
        filtered_posts = all_posts

    total = len(filtered_posts)
    start = (page - 1) * page_size
    end = start + page_size
    paged_posts = filtered_posts[start:end]

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "query": query,
        "posts": [
            {
                "slug": post["slug"],
                "title": post["title"],
                "date": post["date"],
                "updated": post["updated"],
                "catalog": post["catalog"],
                "catalog_parts": post["catalog_parts"],
                "summary": post["summary"],
                "reading_time": post["reading_time"],
                "detail_path": f"/posts/{post['slug']}",
                "catalog_links": build_catalog_links(post["catalog_parts"]),
                "catalog_display": " / ".join(post["catalog_parts"]),
            }
            for post in paged_posts
        ],
    }
