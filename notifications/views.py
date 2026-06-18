from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from .models import SMSLog, EmailLog
from .serializers import SMSLogSerializer, EmailLogSerializer


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def sms_log_list(request):
    """短信日志列表"""
    qs = SMSLog.objects.all()
    phone = request.GET.get('phone')
    status_filter = request.GET.get('status')
    if phone:
        qs = qs.filter(phone=phone)
    if status_filter:
        qs = qs.filter(status=status_filter)

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    end = start + page_size

    total = qs.count()
    serializer = SMSLogSerializer(qs.order_by('-created_at')[start:end], many=True)
    return Response({'count': total, 'page': page, 'page_size': page_size, 'results': serializer.data})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def email_log_list(request):
    """邮件日志列表"""
    qs = EmailLog.objects.all()
    to_email = request.GET.get('to_email')
    status_filter = request.GET.get('status')
    if to_email:
        qs = qs.filter(to_email__icontains=to_email)
    if status_filter:
        qs = qs.filter(status=status_filter)

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    end = start + page_size

    total = qs.count()
    serializer = EmailLogSerializer(qs.order_by('-created_at')[start:end], many=True)
    return Response({'count': total, 'page': page, 'page_size': page_size, 'results': serializer.data})
