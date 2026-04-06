# blog-jinja

基于 FastAPI + Markdown 的文件博客系统，支持 Markdown 文章上传、分类管理、浏览量统计和暗色主题。

正常和暗色主题

![alt text](image-1.png)

![alt text](image.png)

博客页面

![alt text](image-2.png)

博客管理页面

![alt text](image-3.png)

上传文章页面

![alt text](image-4.png)

## 项目结构

```
blog_jinja/
├── app.py                    # 入口文件
├── requirements.txt          # Python 依赖
├── Dockerfile                # Docker 配置
├── run.sh                    # 构建推送脚本
│
├── blog/                     # 主应用包
│   ├── application.py        # FastAPI 应用工厂
│   ├── core/
│   │   ├── config.py         # 配置（路径、限制、数据库）
│   │   └── database.py       # MySQL 连接和浏览量表
│   ├── schemas/              # Pydantic 模型
│   ├── repositories/         # 数据访问层
│   │   ├── post_repository.py   # 文件系统文章读写
│   │   └── view_repository.py   # 浏览量查询
│   ├── services/             # 业务逻辑层
│   │   ├── post_service.py      # Markdown 解析、分类处理
│   │   ├── blog_service.py      # 页面上下文构建
│   │   ├── upload_service.py    # 上传包校验和保存
│   │   └── admin_service.py     # 文章 CRUD
│   └── web/
│       ├── routes/
│       │   ├── api.py         # REST API 端点
│       │   ├── pages.py       # 页面路由
│       │   └── uploads.py     # 上传管理路由
│       └── exception_handlers.py  # 统一异常处理
│
├── posts/                    # Markdown 文章存储目录
├── static/                   # 静态资源
│   ├── styles/
│   └── images/
└── templates/                # Jinja2 模板
    ├── base.html
    ├── home.html
    ├── post_detail.html
    ├── admin_upload.html
    └── admin_edit.html
```

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置环境变量

创建 `.env` 文件：

```env
# 数据库
MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=your_password
MYSQL_DATABASE=cx_blog

# 管理后台（建议修改默认密码）
ADMIN_USERNAME=admin
ADMIN_PASSWORD=your_password

# JWT 密钥（建议修改）
SECRET_KEY=your-secret-key-here
```

### 3. 启动服务

```bash
python app.py
# 或
uvicorn app:app --host 0.0.0.0 --port 8000 --reload
```

服务将在 http://localhost:8000 启动。

### 4. Docker 部署

```bash
docker build -t blog-jinja .
docker run -d -p 8000:8088 --env-file .env blog-jinja
```

## 文章格式

文章使用 Markdown + YAML front matter：

```markdown
---
title: "文章标题"
date: 2026-3-17
catalog: ai框架-openclaw
summary: "可选的摘要"
---

正文内容...
```