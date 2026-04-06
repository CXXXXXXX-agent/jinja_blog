from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from blog.core.config import SITE_INFO
from blog.schemas.common import ApiResponse, ok_response
from blog.schemas.posts import CatalogsPayload, HealthPayload, PostDetailPayload, PostsPagePayload
from blog.schemas.site import SiteInfoPayload
from blog.services.blog_service import build_catalogs_api_payload, build_posts_api_payload, get_post_api_payload

router = APIRouter(prefix="/api")


@router.get("/health", name="api_health", response_model=ApiResponse[HealthPayload])
def api_health() -> ApiResponse[HealthPayload]:
    return ok_response(HealthPayload(status="ok"), message="Service is healthy")


@router.get("/posts", name="api_get_posts", response_model=ApiResponse[PostsPagePayload])
def api_get_posts(
    catalog: Optional[str] = Query(default=None, description="Filter by two-level catalog"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=50),
) -> ApiResponse[PostsPagePayload]:
    payload = PostsPagePayload.model_validate(build_posts_api_payload(catalog, page, page_size))
    return ok_response(payload, message="Posts retrieved")


@router.get("/posts/{slug}", name="api_get_post", response_model=ApiResponse[PostDetailPayload])
def api_get_post(slug: str) -> ApiResponse[PostDetailPayload]:
    post = get_post_api_payload(slug)
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found")

    payload = PostDetailPayload.model_validate(post)
    return ok_response(payload, message="Post retrieved")


@router.get("/catalogs", name="api_get_catalogs", response_model=ApiResponse[CatalogsPayload])
def api_get_catalogs() -> ApiResponse[CatalogsPayload]:
    payload = CatalogsPayload.model_validate(build_catalogs_api_payload())
    return ok_response(payload, message="Catalogs retrieved")


@router.get("/site-info", name="api_get_site_info", response_model=ApiResponse[SiteInfoPayload])
def api_get_site_info() -> ApiResponse[SiteInfoPayload]:
    payload = SiteInfoPayload.model_validate(SITE_INFO)
    return ok_response(payload, message="Site info retrieved")


@router.get("/search", name="api_search", response_model=ApiResponse[PostsPagePayload])
def api_search(
    q: Optional[str] = Query(default=None, description="Search query"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=50),
) -> ApiResponse[PostsPagePayload]:
    from blog.services.blog_service import build_search_payload
    payload = build_search_payload(q, page, page_size)
    return ok_response(payload, message="Search results")
