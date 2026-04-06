from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class PackageValidationCheck(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: str
    status: Literal["success", "error"]
    detail: str


class PackageStructureNode(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["directory", "file"]
    name: str
    size: int | None = None
    is_markdown: bool | None = None
    children: list["PackageStructureNode"] = Field(default_factory=list)


class PackageValidationSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    folder_name: str
    file_count: int
    total_size: int
    markdown_count: int
    asset_count: int


class PackageValidationPreview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    slug: str
    date: str
    updated: str | None = None
    catalog: str
    reading_time: int
    word_count: int
    markdown_path: str


class PackageValidationPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    valid: bool
    summary: PackageValidationSummary | None = None
    checks: list[PackageValidationCheck] = Field(default_factory=list)
    structure: list[PackageStructureNode] = Field(default_factory=list)
    preview: PackageValidationPreview | None = None

    @classmethod
    def from_service_result(cls, result: dict[str, Any]) -> "PackageValidationPayload":
        preview = result.get("preview")
        serialized_preview: dict[str, Any] | None = None
        if preview:
            serialized_preview = {
                "title": preview["title"],
                "slug": preview["slug"],
                "date": preview["date"],
                "updated": preview["updated"],
                "catalog": preview["catalog"],
                "reading_time": preview["reading_time"],
                "word_count": preview["word_count"],
                "markdown_path": result["markdown_path"],
            }

        return cls.model_validate(
            {
                "valid": result["valid"],
                "summary": result["summary"],
                "checks": result["checks"],
                "structure": result["structure"],
                "preview": serialized_preview,
            }
        )


PackageStructureNode.model_rebuild()
