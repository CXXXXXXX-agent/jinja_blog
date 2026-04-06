#!/usr/bin/env bash

# 本地运行：构建并推送 Docker 镜像到阿里云容器仓库
docker login --username=aliyun7340088020 crpi-nnehjnymq8gms8xo.cn-hangzhou.personal.cr.aliyuncs.com

IMAGE_NAME="blog-backend"
ACR_IMAGE_REPO="crpi-nnehjnymq8gms8xo.cn-hangzhou.personal.cr.aliyuncs.com/docker-utils/my_docker"
IMAGE_TAG=$(date +%Y%m%d-%H%M%S)
REMOTE_IMAGE="${ACR_IMAGE_REPO}:${IMAGE_TAG}"

echo "[信息] 开始构建 Docker 镜像"
docker build -t "${IMAGE_NAME}" .

echo "[信息] 标记镜像"
docker tag "${IMAGE_NAME}" "${REMOTE_IMAGE}"

echo "[信息] 推送镜像到仓库"
docker push "${REMOTE_IMAGE}"
docker tag "${IMAGE_NAME}" "${ACR_IMAGE_REPO}:web-latest"
docker push "${ACR_IMAGE_REPO}:web-latest"

echo "[信息] 完成: ${REMOTE_IMAGE}"
