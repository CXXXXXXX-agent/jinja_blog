# 使用 DaoCloud 镜像站
FROM python:3.13-slim

WORKDIR /blog_app

# Keep Python from writing .pyc files.
ENV PYTHONDONTWRITEBYTECODE=1

# Flush Python logs directly to stdout/stderr.
ENV PYTHONUNBUFFERED=1

# 使用清华 PyPI 镜像
COPY requirements.txt ./
RUN pip install --no-cache-dir -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt

COPY app.py ./app.py
COPY blog ./blog
COPY posts ./posts
COPY static ./static
COPY templates ./templates

EXPOSE 8088

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8088"]
