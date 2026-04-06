from __future__ import annotations

from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

PayloadT = TypeVar("PayloadT")


class ApiErrorDetail(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field: str | None = None
    message: str
    type: str | None = None


class ApiResponse(BaseModel, Generic[PayloadT]):
    model_config = ConfigDict(extra="forbid")

    success: bool = True
    code: str = "OK"
    message: str = "Request succeeded"
    data: PayloadT | None = None
    errors: list[ApiErrorDetail] = Field(default_factory=list)


def ok_response(
    data: PayloadT,
    *,
    message: str = "Request succeeded",
    code: str = "OK",
) -> ApiResponse[PayloadT]:
    return ApiResponse[PayloadT](success=True, code=code, message=message, data=data)


def error_response(
    *,
    message: str,
    code: str,
    errors: list[ApiErrorDetail] | None = None,
) -> ApiResponse[None]:
    return ApiResponse[None](success=False, code=code, message=message, errors=errors or [])
