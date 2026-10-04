#!/bin/bash
# Django 环境设置脚本

echo "正在设置 Django 开发环境..."

# 检查虚拟环境
if [ -d "django-env" ]; then
    echo "✓ 虚拟环境已创建"
else
    echo "✗ 虚拟环境未创建"
    exit 1
fi

# 安装 Django
echo "安装 Django..."
./django-env/bin/pip install django --quiet

# 验证安装
if ./django-env/bin/python -c "import django; print('Django 版本:', django.get_version())" >/dev/null 2>&1; then
    echo "✓ Django 安装成功"
    
    # 创建 Django 项目
    echo "创建 Django 项目..."
    ./django-env/bin/python -m django startproject mysite .
    
    if [ -d "mysite" ]; then
        echo "✓ Django 项目创建成功"
        echo "开发环境准备完成！"
        echo ""
        echo "使用方法："
        echo "1. 激活环境: source django-env/bin/activate"
        echo "2. 运行开发服务器: python manage.py runserver"
        echo "3. 访问: http://localhost:8000"
    else
        echo "✗ 项目创建失败"
    fi
else
    echo "✗ Django 安装失败"
fi