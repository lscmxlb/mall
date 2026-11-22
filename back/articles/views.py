from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response
from django.contrib.auth import get_user_model
from .models import Article, ArticleComment
from .serializers import ArticleSerializer, ArticleCreateSerializer, ArticleCommentSerializer

User = get_user_model()

@api_view(['GET'])
def article_list(request):
    """
    获取文章列表
    """
    articles = Article.objects.all()
    serializer = ArticleSerializer(articles, many=True)
    return Response(serializer.data)

@api_view(['POST'])
def article_create(request):
    """
    创建文章
    """
    serializer = ArticleCreateSerializer(data=request.data)
    if serializer.is_valid():
        article = serializer.save()
        response_serializer = ArticleSerializer(article)
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET'])
def article_detail(request, pk):
    """
    获取文章详情
    """
    try:
        article = Article.objects.get(pk=pk)
    except Article.DoesNotExist:
        return Response({'error': '文章不存在'}, status=status.HTTP_404_NOT_FOUND)
    
    serializer = ArticleSerializer(article)
    return Response(serializer.data)

@api_view(['PUT', 'PATCH'])
def article_update(request, pk):
    """
    更新文章
    """
    try:
        article = Article.objects.get(pk=pk)
    except Article.DoesNotExist:
        return Response({'error': '文章不存在'}, status=status.HTTP_404_NOT_FOUND)
    
    serializer = ArticleCreateSerializer(article, data=request.data, partial=True)
    if serializer.is_valid():
        article = serializer.save()
        response_serializer = ArticleSerializer(article)
        return Response(response_serializer.data)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(['DELETE'])
def article_delete(request, pk):
    """
    删除文章
    """
    try:
        article = Article.objects.get(pk=pk)
    except Article.DoesNotExist:
        return Response({'error': '文章不存在'}, status=status.HTTP_404_NOT_FOUND)
    
    article.delete()
    return Response({'message': '文章已删除'}, status=status.HTTP_204_NO_CONTENT)

@api_view(['GET'])
def article_comments(request, article_id):
    """
    获取文章评论
    """
    try:
        article = Article.objects.get(id=article_id)
    except Article.DoesNotExist:
        return Response({'error': '文章不存在'}, status=status.HTTP_404_NOT_FOUND)
    
    comments = article.articlecomment_set.all()
    status_filter = request.query_params.get('status')
    if status_filter:
        comments = comments.filter(status=status_filter)
    serializer = ArticleCommentSerializer(comments, many=True)
    return Response(serializer.data)

@api_view(['POST'])
def article_comment_create(request, article_id):
    """
    创建文章评论
    """
    try:
        article = Article.objects.get(id=article_id)
    except Article.DoesNotExist:
        return Response({'error': '文章不存在'}, status=status.HTTP_404_NOT_FOUND)
    
    serializer = ArticleCommentSerializer(data=request.data)
    if serializer.is_valid():
        comment = serializer.save(article=article)
        return Response(serializer.data, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['PATCH'])
def article_comment_status(request, pk):
    """
    审核文章评论（批准 / 拒绝 / 重置待审）
    """
    try:
        comment = ArticleComment.objects.get(pk=pk)
    except ArticleComment.DoesNotExist:
        return Response({'error': '评论不存在'}, status=status.HTTP_404_NOT_FOUND)

    new_status = request.data.get('status')
    valid_statuses = {choice[0] for choice in ArticleComment._meta.get_field('status').choices}
    if new_status not in valid_statuses:
        return Response({'error': '无效的评论状态'}, status=status.HTTP_400_BAD_REQUEST)

    comment.status = new_status
    comment.save(update_fields=['status', 'updated_at'])
    return Response(ArticleCommentSerializer(comment).data)


@api_view(['DELETE'])
def article_comment_delete(request, pk):
    """
    删除文章评论
    """
    try:
        comment = ArticleComment.objects.get(pk=pk)
    except ArticleComment.DoesNotExist:
        return Response({'error': '评论不存在'}, status=status.HTTP_404_NOT_FOUND)

    comment.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)