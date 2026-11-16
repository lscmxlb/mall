"""M3-8 营销战役与渠道 API。"""
from django.db.models import Q
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from roles.permissions import require_permission

from . import marketing_services as services
from .models import Campaign, Channel
from .serializers_marketing import (
    CampaignSerializer,
    CampaignWriteSerializer,
    ChannelSerializer,
    ChannelWriteSerializer,
)


def _get_channel(pk):
    return Channel.objects.filter(pk=pk).first()


def _get_campaign(pk, user):
    return Campaign.objects.for_user(user).filter(pk=pk).first()


def _resolve_channel(pk):
    if pk is None:
        return None, None
    channel = Channel.objects.filter(pk=pk).first()
    if channel is None:
        return None, Response({'error': '渠道不存在'}, status=status.HTTP_400_BAD_REQUEST)
    return channel, None


# ---------------------------------------------------------------------------
# 渠道
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:channel:view')
def channel_list(request):
    qs = Channel.objects.all()
    active = request.GET.get('is_active')
    if active in ('true', 'false'):
        qs = qs.filter(is_active=active == 'true')
    channel_type = request.GET.get('channel_type')
    if channel_type:
        qs = qs.filter(channel_type=channel_type)
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(Q(code__icontains=q) | Q(name__icontains=q) | Q(note__icontains=q))

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    return Response({
        'count': qs.count(), 'page': page, 'page_size': page_size,
        'results': ChannelSerializer(qs[start:start + page_size], many=True).data,
    })


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:channel:create')
def channel_create(request):
    serializer = ChannelWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        channel = services.create_channel(
            name=data['name'], channel_type=data['channel_type'],
            is_active=data['is_active'], note=data.get('note', ''),
            operator=request.user,
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(ChannelSerializer(channel).data, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:channel:view')
def channel_detail(request, pk):
    channel = _get_channel(pk)
    if channel is None:
        return Response({'error': '渠道不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(ChannelSerializer(channel).data)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:channel:update')
def channel_update(request, pk):
    channel = _get_channel(pk)
    if channel is None:
        return Response({'error': '渠道不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = ChannelWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    try:
        channel = services.update_channel(channel, **serializer.validated_data)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(ChannelSerializer(channel).data)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:channel:delete')
def channel_delete(request, pk):
    channel = _get_channel(pk)
    if channel is None:
        return Response({'error': '渠道不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        services.delete_channel(channel)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(status=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# 营销战役
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:campaign:view')
def campaign_list(request):
    qs = Campaign.objects.for_user(request.user).select_related('channel', 'created_by')
    campaign_status = request.GET.get('status')
    if campaign_status:
        qs = qs.filter(status=campaign_status)
    channel_id = request.GET.get('channel_id')
    if channel_id:
        qs = qs.filter(channel_id=channel_id)
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(
            Q(code__icontains=q) | Q(name__icontains=q)
            | Q(channel__name__icontains=q) | Q(description__icontains=q)
        )

    page = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 20))
    start = (page - 1) * page_size
    return Response({
        'count': qs.count(), 'page': page, 'page_size': page_size,
        'results': CampaignSerializer(qs[start:start + page_size], many=True).data,
    })


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:campaign:create')
def campaign_create(request):
    serializer = CampaignWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    channel, error = _resolve_channel(data.get('channel_id'))
    if error:
        return error
    try:
        campaign = services.create_campaign(
            name=data['name'], channel=channel, status=data['status'],
            start_date=data.get('start_date'), end_date=data.get('end_date'),
            budget=data['budget'], actual_cost=data['actual_cost'],
            description=data.get('description', ''), note=data.get('note', ''),
            operator=request.user,
        )
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(CampaignSerializer(campaign).data, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:campaign:view')
def campaign_detail(request, pk):
    campaign = _get_campaign(pk, request.user)
    if campaign is None:
        return Response({'error': '营销战役不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(CampaignSerializer(campaign).data)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:campaign:update')
def campaign_update(request, pk):
    campaign = _get_campaign(pk, request.user)
    if campaign is None:
        return Response({'error': '营销战役不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = CampaignWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    kwargs = {
        key: value for key, value in data.items()
        if key in ('name', 'status', 'start_date', 'end_date', 'budget', 'actual_cost',
                   'description', 'note')
    }
    if 'channel_id' in data:
        channel, error = _resolve_channel(data['channel_id'])
        if error:
            return error
        kwargs['channel'] = channel
    try:
        campaign = services.update_campaign(campaign, **kwargs)
    except ValueError as exc:
        return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    return Response(CampaignSerializer(campaign).data)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('sales:campaign:delete')
def campaign_delete(request, pk):
    campaign = _get_campaign(pk, request.user)
    if campaign is None:
        return Response({'error': '营销战役不存在'}, status=status.HTTP_404_NOT_FOUND)
    services.delete_campaign(campaign)
    return Response(status=status.HTTP_204_NO_CONTENT)