from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict, Field


class HealthPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str


class PostListItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    slug: str
    title: str
    date: str
    updated: str | None = None
    catalog: str
    catalog_parts: list[str] = Field(default_factory=list)
    summary: str
    reading_time: int
    view_count: int = 0


class PostsPagePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    total: int
    page: int
    page_size: int
    posts: list[PostListItem] = Field(default_factory=list)


class PostDetailPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    slug: str
    title: str
    date: str
    updated: str | None = None
    sort_date: date
    catalog: str
    catalog_parts: list[str] = Field(default_factory=list)
    summary: str
    content_md: str
    content_html: str
    toc_html: str
    word_count: int
    reading_time: int
    source_name: str
    view_count: int = 0


class CatalogChildNode(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    count: int
    path: str


class CatalogNode(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    count: int
    path: str
    children: list[CatalogChildNode] = Field(default_factory=list)


class CatalogsPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    catalogs: list[CatalogNode] = Field(default_factory=list)
