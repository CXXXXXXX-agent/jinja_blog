from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class SiteInfoPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    author: str
    tagline: str
    location: str
    github_url: str
