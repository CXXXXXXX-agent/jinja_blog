from fastapi import APIRouter, File, Form, UploadFile
from fastapi.responses import JSONResponse

from blog.schemas.common import ApiResponse, ok_response
from blog.schemas.uploads import PackageValidationCheck, PackageValidationPayload
from blog.services.admin_service import delete_post, update_post_markdown
from blog.services.post_service import build_query_path
from blog.services.upload_service import inspect_uploaded_package_entries, read_uploaded_package_entries, save_uploaded_package

router = APIRouter()


@router.post(
    "/admin/upload-folder/validate",
    name="validate_markdown_package",
    response_model=ApiResponse[PackageValidationPayload],
)
async def validate_markdown_package(
    package_files: list[UploadFile] = File(...),
    relative_paths: list[str] = Form(...),
) -> ApiResponse[PackageValidationPayload]:
    try:
        # 第一步：读取前端上传的目录文件和相对路径，并整理成统一的目录条目结构。
        package_entries, folder_name = await read_uploaded_package_entries(package_files, relative_paths)

        # 第二步：复用正式上传时的检测规则，先做目录包校验，避免预检和提交规则不一致。
        inspection = inspect_uploaded_package_entries(package_entries, folder_name)

        # 第三步：把 service 的内部检测结果转换成对外响应模型，统一放进 ApiResponse.data。
        payload = PackageValidationPayload.from_service_result(inspection)
        message = "Upload package is valid" if payload.valid else "Upload package is invalid"
        return ok_response(payload, message=message)
    except ValueError as exc:
        # 第四步：把可预期的业务校验失败转换成统一响应，前端继续按同一结构展示结果。
        payload = PackageValidationPayload(
            valid=False,
            summary=None,
            checks=[PackageValidationCheck(label="Package validation", status="error", detail=str(exc))],
            structure=[],
            preview=None,
        )
        return ok_response(payload, message="Upload package is invalid", code="UPLOAD_PACKAGE_INVALID")
    finally:
        # 第五步：无论检测成功还是失败，都关闭上传文件句柄，避免资源泄漏。
        for upload_file in package_files:
            await upload_file.close()


@router.post("/admin/upload-folder", name="upload_markdown_package")
async def upload_markdown_package(
    package_files: list[UploadFile] = File(...),
    relative_paths: list[str] = Form(...),
) -> JSONResponse:
    try:
        saved = await save_uploaded_package(package_files, relative_paths)
    except ValueError as exc:
        return JSONResponse(
            status_code=400,
            content={"success": False, "error": str(exc)},
        )

    return JSONResponse(
        status_code=200,
        content={
            "success": True,
            "slug": saved["slug"],
            "filename": saved["filename"],
            "asset_count": saved["asset_count"],
        },
    )


@router.post("/admin/post/update", name="update_markdown_post")
def update_markdown_post(
    slug: str = Form(...),
    content: str = Form(...),
    catalog_primary: str = Form(default=""),
    catalog_secondary: str = Form(default=""),
) -> JSONResponse:
    try:
        saved = update_post_markdown(
            slug,
            content,
            catalog_primary=catalog_primary,
            catalog_secondary=catalog_secondary,
        )
    except ValueError as exc:
        return JSONResponse(
            status_code=400,
            content={"success": False, "error": str(exc)},
        )

    return JSONResponse(
        status_code=200,
        content={
            "success": True,
            "slug": saved["slug"],
            "filename": saved["filename"],
        },
    )


@router.post("/admin/post/delete", name="delete_markdown_post")
def delete_markdown_post(
    slug: str = Form(...),
) -> JSONResponse:
    try:
        deleted = delete_post(slug)
    except ValueError as exc:
        return JSONResponse(
            status_code=400,
            content={"success": False, "error": str(exc)},
        )

    return JSONResponse(
        status_code=200,
        content={
            "success": True,
            "filename": deleted["filename"],
        },
    )
