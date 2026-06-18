from rest_framework.decorators import api_view, permission_classes, authentication_classes
from rest_framework.permissions import IsAdminUser, AllowAny
from rest_framework.authentication import TokenAuthentication, SessionAuthentication
from rest_framework.response import Response
from rest_framework import status
from .models import ScreeningPrice
from .serializers import ScreeningPriceSerializer


@api_view(['GET'])
@permission_classes([AllowAny])
def screening_price_list(request):
    items = ScreeningPrice.objects.filter(is_active=True)
    return Response({'results': ScreeningPriceSerializer(items, many=True).data})


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def screening_price_admin_list(request):
    items = ScreeningPrice.objects.all()
    return Response({'count': items.count(), 'results': ScreeningPriceSerializer(items, many=True).data})


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def screening_price_create(request):
    serializer = ScreeningPriceSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data, status=status.HTTP_201_CREATED)


@api_view(['PUT'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def screening_price_update(request, pk):
    try:
        item = ScreeningPrice.objects.get(pk=pk)
    except ScreeningPrice.DoesNotExist:
        return Response({'error': '不存在'}, status=404)
    serializer = ScreeningPriceSerializer(item, data=request.data, partial=True)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response(serializer.data)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAdminUser])
def screening_price_delete(request, pk):
    try:
        ScreeningPrice.objects.get(pk=pk).delete()
        return Response({'message': '删除成功'})
    except ScreeningPrice.DoesNotExist:
        return Response({'error': '不存在'}, status=404)
