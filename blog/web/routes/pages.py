import io
import zipfile
import uuid
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse, StreamingResponse

from blog.core.config import POSTS_DIR, SITE_INFO
from blog.repositories.post_repository import find_post
from blog.services.blog_service import (
    build_admin_edit_page_context,
    build_admin_upload_page_context,
    build_home_page_context,
    build_not_found_context,
    build_post_detail_page_context,
    load_all_posts,
)

router = APIRouter()


def render_template(request: Request, template_name: str, context: dict[str, Any], status_code: int = 200) -> HTMLResponse:
    """Render template with site context merged in."""
    full_context = {
        **context,
        "site": SITE_INFO,
        "current_path": str(request.url.path),
    }
    return request.app.state.templates.TemplateResponse(
        request, template_name, full_context, status_code=status_code
    )


@router.get("/", name="home_page", response_class=HTMLResponse)
async def home_page(
    request: Request,
    catalog: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    q: Optional[str] = Query(default=None),
) -> HTMLResponse:
    ctx = build_home_page_context(catalog, page, q)
    if isinstance(ctx, RedirectResponse):
        return ctx
    return render_template(request, "home.html", ctx)


@router.get("/posts/{slug}", name="post_detail", response_class=HTMLResponse)
async def post_detail_page(request: Request, slug: str) -> HTMLResponse:
    ctx = build_post_detail_page_context(slug)
    if ctx is None:
        not_found_ctx = build_not_found_context()
        return render_template(request, "not_found.html", not_found_ctx, status_code=404)
    return render_template(request, "post_detail.html", ctx)


@router.get("/admin/upload", name="admin_upload_page", response_class=HTMLResponse)
async def admin_upload_page(
    request: Request,
    view: Optional[str] = Query(default=None),
    edit: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    slug: Optional[str] = Query(default=None),
    filename: Optional[str] = Query(default=None),
    assets: int = Query(default=0),
    error: Optional[str] = Query(default=None),
    draft_markdown: Optional[str] = Query(default=None),
    draft_primary_catalog: Optional[str] = Query(default=None),
    draft_secondary_catalog: Optional[str] = Query(default=None),
) -> HTMLResponse:
    ctx = build_admin_upload_page_context(
        status=status,
        slug=slug,
        filename=filename,
        assets=assets,
        error=error,
        edit=edit,
        view=view,
        draft_markdown=draft_markdown,
        draft_primary_catalog=draft_primary_catalog,
        draft_secondary_catalog=draft_secondary_catalog,
    )
    return render_template(request, "admin_upload.html", ctx)


@router.get("/admin/edit/{slug}", name="admin_edit", response_class=HTMLResponse)
async def admin_edit_page(request: Request, slug: str, error: Optional[str] = Query(default=None)) -> HTMLResponse:
    ctx = build_admin_edit_page_context(slug, error)
    if ctx is None:
        not_found_ctx = build_not_found_context()
        return render_template(request, "not_found.html", not_found_ctx, status_code=404)
    return render_template(request, "admin_edit.html", ctx)


@router.get("/admin/download/{slug}", name="admin_download_post")
def admin_download_post(slug: str) -> StreamingResponse:
    """下载指定文章的 ZIP 包（包含 Markdown 和所有资源文件）"""
    posts = load_all_posts()
    post = find_post(slug, posts)

    if post is None:
        raise HTTPException(status_code=404, detail="文章不存在")

    storage_path = post.get("storage_path")
    if not storage_path:
        raise HTTPException(status_code=404, detail="文章存储路径不存在")

    # storage_path 是相对于 POSTS_DIR 的文件路径，需要获取其父目录
    file_path = POSTS_DIR / storage_path
    folder_path = file_path.parent
    if not folder_path.exists() or not folder_path.is_dir():
        raise HTTPException(status_code=404, detail="文章文件夹不存在")

    # 创建 ZIP 内存流
    zip_buffer = io.BytesIO()

    # 使用 slug + UUID 生成文件名，避免中文和重复
    safe_title = f"{slug}_{uuid.uuid4().hex[:8]}"

    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for file_path in folder_path.rglob("*"):
            if file_path.is_file():
                arcname = file_path.relative_to(folder_path)
                zf.write(file_path, arcname)

    zip_buffer.seek(0)

    return StreamingResponse(
        iter([zip_buffer.getvalue()]),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{safe_title}.zip"'}
    )
