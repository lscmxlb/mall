# mall 后端镜像（dev 测试服务器 / 生产同构）：Django 6.1 + gunicorn
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# 国内构建走阿里云源；海外/CI 可 --build-arg PIP_INDEX_URL=https://pypi.org/simple/
ARG PIP_INDEX_URL=https://mirrors.aliyun.com/pypi/simple/
WORKDIR /app

COPY requirements.txt ./
RUN pip install --index-url "${PIP_INDEX_URL}" -r requirements.txt

COPY . .

RUN useradd --create-home --uid 1000 app \
    && mkdir -p /app/media /app/staticfiles /app/var \
    && chown -R app:app /app
USER app

EXPOSE 8020

CMD ["gunicorn", "django_project.wsgi:application", \
     "--bind", "0.0.0.0:8020", \
     "--workers", "2", "--threads", "2", "--timeout", "120", \
     "--access-logfile", "-", "--error-logfile", "-"]
