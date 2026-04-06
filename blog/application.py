from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from blog.core.config import APP_TITLE, APP_VERSION, POSTS_DIR, POST_ASSETS_URL_PREFIX, STATIC_DIR, TEMPLATES_DIR
from blog.core.database import init_database
from blog.web.exception_handlers import register_exception_handlers
from blog.web.routes.api import router as api_router
from blog.web.routes.pages import router as pages_router
from blog.web.routes.uploads import router as uploads_router


def create_app() -> FastAPI:
    app = FastAPI(title=APP_TITLE, version=APP_VERSION)
    register_exception_handlers(app)

    # Jinja2 templates - store in app state for route access
    app.state.templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
    app.mount(POST_ASSETS_URL_PREFIX, StaticFiles(directory=str(POSTS_DIR)), name="post-assets")
    app.include_router(pages_router)
    app.include_router(uploads_router)
    app.include_router(api_router)

    # 启动时初始化数据库
    init_database()

    return app


app = create_app()
