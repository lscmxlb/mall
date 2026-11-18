"""CRM API（M4-6）：线索/商机/活动/合同/阶段与漏斗。"""
from django.contrib.auth import get_user_model
from django.db.models import Q
from rest_framework import status
from rest_framework.authentication import SessionAuthentication, TokenAuthentication
from rest_framework.decorators import api_view, authentication_classes
from rest_framework.response import Response

from roles.permissions import require_permission

from . import services
from .models import (
    CRMActivity,
    CRMContract,
    Lead,
    LeadSource,
    Opportunity,
    SalesStage,
)
from .serializers import (
    ActivityCompleteSerializer,
    CRMActivitySerializer,
    CRMActivityWriteSerializer,
    CRMContractSerializer,
    CRMContractWriteSerializer,
    LeadConvertSerializer,
    LeadQualificationSerializer,
    LeadQualifySerializer,
    LeadSerializer,
    LeadSourceSerializer,
    LeadWriteSerializer,
    OpportunityQuoteSerializer,
    OpportunitySerializer,
    OpportunityStageSerializer,
    OpportunityWriteSerializer,
    SalesStageSerializer,
)

User = get_user_model()


def _paginate(request, qs, serializer_class):
    page = int(request.GET.get('page', 1))
    page_size = min(int(request.GET.get('page_size', 20)), 200)
    start = (page - 1) * page_size
    return Response({
        'count': qs.count(), 'page': page, 'page_size': page_size,
        'results': serializer_class(qs[start:start + page_size], many=True).data,
    })


def _error(exc):
    return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)


def _has(request, key):
    from roles.services import has_permission

    return has_permission(request.user, key)


def _user(pk):
    return User.objects.filter(pk=pk).first() if pk else None


def _source(pk):
    return LeadSource.objects.filter(pk=pk).first() if pk else None


def _campaign(pk):
    if not pk:
        return None
    from sales.models import Campaign

    return Campaign.objects.filter(pk=pk).first()


def _channel(pk):
    if not pk:
        return None
    from sales.models import Channel

    return Channel.objects.filter(pk=pk).first()


def _partner(pk):
    if not pk:
        return None
    from partners.models import BusinessPartner

    return BusinessPartner.objects.filter(pk=pk).first()


def _stage(pk):
    return SalesStage.objects.filter(pk=pk).first() if pk else None


def _lead(pk):
    return Lead.objects.filter(pk=pk).first() if pk else None


def _opportunity(pk):
    return Opportunity.objects.filter(pk=pk).first() if pk else None


def _currency(pk):
    if not pk:
        return None
    from common_doc.models import Currency

    return Currency.objects.filter(pk=pk).first()


def _quotation(pk):
    if not pk:
        return None
    from sales.models import Quotation

    return Quotation.objects.filter(pk=pk).first()


def _payment_term(pk):
    if not pk:
        return None
    from finance.models import PaymentTerm

    return PaymentTerm.objects.filter(pk=pk).first()


def _price_list(pk):
    if not pk:
        return None
    from pricing.models import PriceList

    return PriceList.objects.filter(pk=pk).first()


def _warehouse(pk):
    if not pk:
        return None
    from warehouse.models import Warehouse

    return Warehouse.objects.filter(pk=pk).first()


# ---------------------------------------------------------------------------
# 销售阶段 / 来源
# ---------------------------------------------------------------------------

@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('crm:stage:view')
def stage_list(request):
    if request.method == 'GET':
        qs = SalesStage.objects.all()
        if request.GET.get('active') in ('1', 'true'):
            qs = qs.filter(is_active=True)
        return Response(SalesStageSerializer(qs, many=True).data)
    if not _has(request, 'crm:stage:manage'):
        return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
    data = request.data
    try:
        stage = services.create_stage(
            code=data.get('code', ''), name=data.get('name', ''),
            sort_order=data.get('sort_order', 0),
            probability=data.get('probability', 0),
            is_won=bool(data.get('is_won')), is_lost=bool(data.get('is_lost')),
            description=data.get('description', ''),
        )
    except (ValueError, TypeError) as exc:
        return _error(exc)
    return Response(SalesStageSerializer(stage).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'PUT', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('crm:stage:view')
def stage_detail(request, pk):
    stage = SalesStage.objects.filter(pk=pk).first()
    if stage is None:
        return Response({'error': '销售阶段不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(SalesStageSerializer(stage).data)
    if not _has(request, 'crm:stage:manage'):
        return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
    if request.method == 'DELETE':
        try:
            services.delete_stage(stage)
        except ValueError as exc:
            return _error(exc)
        return Response({'ok': True})
    try:
        stage = services.update_stage(stage, **request.data)
    except (ValueError, TypeError) as exc:
        return _error(exc)
    return Response(SalesStageSerializer(stage).data)


@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('crm:source:view')
def source_list(request):
    if request.method == 'GET':
        return Response(LeadSourceSerializer(LeadSource.objects.all(), many=True).data)
    if not _has(request, 'crm:source:manage'):
        return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
    data = request.data
    try:
        source = services.create_lead_source(
            code=data.get('code', ''), name=data.get('name', ''),
            channel=_channel(data.get('channel_id')),
            description=data.get('description', ''),
        )
    except (ValueError, TypeError) as exc:
        return _error(exc)
    return Response(LeadSourceSerializer(source).data, status=status.HTTP_201_CREATED)


# ---------------------------------------------------------------------------
# 线索
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('crm:lead:view')
def lead_list(request):
    qs = Lead.objects.select_related('source', 'campaign', 'partner', 'owner')
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(
            Q(code__icontains=q) | Q(name__icontains=q)
            | Q(contact_person__icontains=q) | Q(phone__icontains=q)
        )
    for field in ('status', 'rating'):
        value = request.GET.get(field)
        if value:
            qs = qs.filter(**{field: value})
    if request.GET.get('owner_id'):
        qs = qs.filter(owner_id=request.GET['owner_id'])
    return _paginate(request, qs.order_by('-created_at'), LeadSerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('crm:lead:create')
def lead_create(request):
    serializer = LeadWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        lead = services.create_lead(
            name=data['name'], contact_person=data.get('contact_person', ''),
            phone=data.get('phone', ''), email=data.get('email', ''),
            source=_source(data.get('source_id')),
            campaign=_campaign(data.get('campaign_id')),
            partner=_partner(data.get('partner_id')),
            rating=data.get('rating', Lead.Rating.WARM),
            estimated_value=data.get('estimated_value', 0),
            owner=_user(data.get('owner_id')), note=data.get('note', ''),
            operator=request.user,
        )
    except ValueError as exc:
        return _error(exc)
    return Response(LeadSerializer(lead).data, status=status.HTTP_201_CREATED)


@api_view(['GET', 'PUT', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('crm:lead:view')
def lead_detail(request, pk):
    lead = _lead(pk)
    if lead is None:
        return Response({'error': '线索不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        data = LeadSerializer(lead).data
        data['activities'] = CRMActivitySerializer(
            lead.activities.order_by('-created_at')[:20], many=True).data
        data['opportunities'] = OpportunitySerializer(
            lead.opportunities.order_by('-created_at'), many=True).data
        return Response(data)
    if request.method == 'DELETE':
        if not _has(request, 'crm:lead:delete'):
            return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
        try:
            services.delete_lead(lead)
        except ValueError as exc:
            return _error(exc)
        return Response({'ok': True})
    if not _has(request, 'crm:lead:update'):
        return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
    serializer = LeadWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    mapping = {
        'source_id': ('source', _source), 'campaign_id': ('campaign', _campaign),
        'partner_id': ('partner', _partner), 'owner_id': ('owner', _user),
    }
    for key, (field, resolver) in mapping.items():
        if key in data:
            data[field] = resolver(data.pop(key))
    try:
        lead = services.update_lead(lead, **data)
    except ValueError as exc:
        return _error(exc)
    return Response(LeadSerializer(lead).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('crm:lead:qualify')
def lead_qualify(request, pk):
    lead = _lead(pk)
    if lead is None:
        return Response({'error': '线索不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = LeadQualifySerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    try:
        qualification = services.qualify_lead(lead, operator=request.user, **serializer.validated_data)
    except ValueError as exc:
        return _error(exc)
    return Response(LeadQualificationSerializer(qualification).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('crm:lead:convert')
def lead_convert(request, pk):
    lead = _lead(pk)
    if lead is None:
        return Response({'error': '线索不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = LeadConvertSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        opportunity = services.convert_lead(
            lead, partner=_partner(data.get('partner_id')),
            opportunity_name=data.get('opportunity_name', ''),
            amount=data.get('amount'), stage=_stage(data.get('stage_id')),
            owner=_user(data.get('owner_id')), operator=request.user,
        )
    except ValueError as exc:
        return _error(exc)
    return Response(OpportunitySerializer(opportunity).data,
                    status=status.HTTP_201_CREATED)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('crm:lead:update')
def lead_lose(request, pk):
    lead = _lead(pk)
    if lead is None:
        return Response({'error': '线索不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        lead = services.lose_lead(lead)
    except ValueError as exc:
        return _error(exc)
    return Response(LeadSerializer(lead).data)


# ---------------------------------------------------------------------------
# 商机
# ---------------------------------------------------------------------------

@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('crm:opportunity:view')
def opportunity_list(request):
    qs = Opportunity.objects.select_related(
        'partner', 'stage', 'lead', 'campaign', 'channel', 'quotation', 'owner')
    q = request.GET.get('q', '').strip()
    if q:
        qs = qs.filter(
            Q(code__icontains=q) | Q(name__icontains=q)
            | Q(partner__name__icontains=q))
    for field in ('status',):
        value = request.GET.get(field)
        if value:
            qs = qs.filter(**{field: value})
    if request.GET.get('stage_id'):
        qs = qs.filter(stage_id=request.GET['stage_id'])
    if request.GET.get('owner_id'):
        qs = qs.filter(owner_id=request.GET['owner_id'])
    if request.GET.get('partner_id'):
        qs = qs.filter(partner_id=request.GET['partner_id'])
    return _paginate(request, qs.order_by('-created_at'), OpportunitySerializer)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('crm:opportunity:create')
def opportunity_create(request):
    serializer = OpportunityWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    partner = _partner(data.get('partner_id'))
    if partner is None:
        return Response({'error': '客户不存在'}, status=status.HTTP_400_BAD_REQUEST)
    try:
        opportunity = services.create_opportunity(
            name=data['name'], partner=partner, amount=data.get('amount', 0),
            stage=_stage(data.get('stage_id')), lead=_lead(data.get('lead_id')),
            campaign=_campaign(data.get('campaign_id')),
            channel=_channel(data.get('channel_id')),
            currency=_currency(data.get('currency_id')),
            expected_close_date=data.get('expected_close_date'),
            owner=_user(data.get('owner_id')), note=data.get('note', ''),
            operator=request.user,
        )
    except ValueError as exc:
        return _error(exc)
    return Response(OpportunitySerializer(opportunity).data,
                    status=status.HTTP_201_CREATED)


@api_view(['GET', 'PUT', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('crm:opportunity:view')
def opportunity_detail(request, pk):
    opportunity = _opportunity(pk)
    if opportunity is None:
        return Response({'error': '商机不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        data = OpportunitySerializer(opportunity).data
        data['activities'] = CRMActivitySerializer(
            opportunity.activities.order_by('-created_at')[:20], many=True).data
        data['contracts'] = CRMContractSerializer(
            opportunity.contracts.order_by('-id'), many=True).data
        return Response(data)
    if request.method == 'DELETE':
        if not _has(request, 'crm:opportunity:delete'):
            return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
        try:
            services.delete_opportunity(opportunity)
        except ValueError as exc:
            return _error(exc)
        return Response({'ok': True})
    if not _has(request, 'crm:opportunity:update'):
        return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
    serializer = OpportunityWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    mapping = {
        'partner_id': ('partner', _partner), 'campaign_id': ('campaign', _campaign),
        'channel_id': ('channel', _channel), 'currency_id': ('currency', _currency),
        'owner_id': ('owner', _user),
    }
    for key, (field, resolver) in mapping.items():
        if key in data:
            data[field] = resolver(data.pop(key))
    data.pop('stage_id', None)
    data.pop('lead_id', None)
    try:
        opportunity = services.update_opportunity(opportunity, **data)
    except ValueError as exc:
        return _error(exc)
    return Response(OpportunitySerializer(opportunity).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('crm:opportunity:advance')
def opportunity_advance(request, pk):
    opportunity = _opportunity(pk)
    if opportunity is None:
        return Response({'error': '商机不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = OpportunityStageSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    stage = _stage(serializer.validated_data['stage_id'])
    if stage is None:
        return Response({'error': '销售阶段不存在'}, status=status.HTTP_400_BAD_REQUEST)
    try:
        opportunity = services.advance_opportunity(
            opportunity, stage, operator=request.user)
    except ValueError as exc:
        return _error(exc)
    return Response(OpportunitySerializer(opportunity).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('crm:opportunity:advance')
def opportunity_win(request, pk):
    opportunity = _opportunity(pk)
    if opportunity is None:
        return Response({'error': '商机不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        opportunity = services.win_opportunity(opportunity, operator=request.user)
    except ValueError as exc:
        return _error(exc)
    return Response(OpportunitySerializer(opportunity).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('crm:opportunity:advance')
def opportunity_lose(request, pk):
    opportunity = _opportunity(pk)
    if opportunity is None:
        return Response({'error': '商机不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        opportunity = services.lose_opportunity(opportunity, operator=request.user)
    except ValueError as exc:
        return _error(exc)
    return Response(OpportunitySerializer(opportunity).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('crm:opportunity:quote')
def opportunity_quote(request, pk):
    opportunity = _opportunity(pk)
    if opportunity is None:
        return Response({'error': '商机不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = OpportunityQuoteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        quotation = services.create_quotation_from_opportunity(
            opportunity, lines=data['lines'], doc_date=data.get('doc_date'),
            valid_until=data.get('valid_until'),
            currency=_currency(data.get('currency_id')),
            payment_term=_payment_term(data.get('payment_term_id')),
            price_list=_price_list(data.get('price_list_id')),
            salesperson=_user(data.get('salesperson_id')),
            warehouse=_warehouse(data.get('warehouse_id')),
            note=data.get('note', ''), operator=request.user,
        )
    except ValueError as exc:
        return _error(exc)
    from sales.serializers import QuotationSerializer

    return Response({
        'opportunity': OpportunitySerializer(opportunity).data,
        'quotation': QuotationSerializer(quotation).data,
    }, status=status.HTTP_201_CREATED)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('crm:opportunity:contract')
def opportunity_contract(request, pk):
    opportunity = _opportunity(pk)
    if opportunity is None:
        return Response({'error': '商机不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = CRMContractWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        contract = services.create_contract(
            name=data['name'],
            partner=_partner(data.get('partner_id')) or opportunity.partner,
            amount=data.get('amount', opportunity.amount),
            currency=_currency(data.get('currency_id')) or opportunity.currency,
            start_date=data.get('start_date'), end_date=data.get('end_date'),
            signed_at=data.get('signed_at'), opportunity=opportunity,
            quotation=_quotation(data.get('quotation_id')),
            owner=_user(data.get('owner_id')), note=data.get('note', ''),
            operator=request.user,
        )
    except ValueError as exc:
        return _error(exc)
    return Response(CRMContractSerializer(contract).data,
                    status=status.HTTP_201_CREATED)


# ---------------------------------------------------------------------------
# 活动
# ---------------------------------------------------------------------------

@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('crm:activity:view')
def activity_list(request):
    if request.method == 'GET':
        qs = CRMActivity.objects.select_related(
            'lead', 'opportunity', 'partner', 'assigned_to')
        for field in ('status', 'activity_type'):
            value = request.GET.get(field)
            if value:
                qs = qs.filter(**{field: value})
        if request.GET.get('lead_id'):
            qs = qs.filter(lead_id=request.GET['lead_id'])
        if request.GET.get('opportunity_id'):
            qs = qs.filter(opportunity_id=request.GET['opportunity_id'])
        if request.GET.get('partner_id'):
            qs = qs.filter(partner_id=request.GET['partner_id'])
        return _paginate(request, qs.order_by('-created_at'), CRMActivitySerializer)
    if not _has(request, 'crm:activity:manage'):
        return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
    serializer = CRMActivityWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    try:
        activity = services.create_activity(
            subject=data['subject'],
            activity_type=data.get('activity_type', CRMActivity.Type.CALL),
            description=data.get('description', ''),
            lead=_lead(data.get('lead_id')),
            opportunity=_opportunity(data.get('opportunity_id')),
            partner=_partner(data.get('partner_id')),
            assigned_to=_user(data.get('assigned_to_id')),
            scheduled_at=data.get('scheduled_at'), operator=request.user,
        )
    except ValueError as exc:
        return _error(exc)
    return Response(CRMActivitySerializer(activity).data,
                    status=status.HTTP_201_CREATED)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('crm:activity:view')
def activity_detail(request, pk):
    activity = CRMActivity.objects.filter(pk=pk).first()
    if activity is None:
        return Response({'error': '活动不存在'}, status=status.HTTP_404_NOT_FOUND)
    return Response(CRMActivitySerializer(activity).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('crm:activity:manage')
def activity_complete(request, pk):
    activity = CRMActivity.objects.filter(pk=pk).first()
    if activity is None:
        return Response({'error': '活动不存在'}, status=status.HTTP_404_NOT_FOUND)
    serializer = ActivityCompleteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    try:
        activity = services.complete_activity(
            activity, outcome=serializer.validated_data.get('outcome', ''),
            operator=request.user)
    except ValueError as exc:
        return _error(exc)
    return Response(CRMActivitySerializer(activity).data)


@api_view(['POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('crm:activity:manage')
def activity_cancel(request, pk):
    activity = CRMActivity.objects.filter(pk=pk).first()
    if activity is None:
        return Response({'error': '活动不存在'}, status=status.HTTP_404_NOT_FOUND)
    try:
        activity = services.cancel_activity(activity)
    except ValueError as exc:
        return _error(exc)
    return Response(CRMActivitySerializer(activity).data)


# ---------------------------------------------------------------------------
# 合同
# ---------------------------------------------------------------------------

@api_view(['GET', 'POST'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('crm:contract:view')
def contract_list(request):
    if request.method == 'GET':
        qs = CRMContract.objects.select_related(
            'partner', 'opportunity', 'quotation', 'owner')
        q = request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(Q(code__icontains=q) | Q(name__icontains=q))
        if request.GET.get('status'):
            qs = qs.filter(status=request.GET['status'])
        if request.GET.get('partner_id'):
            qs = qs.filter(partner_id=request.GET['partner_id'])
        return _paginate(request, qs.order_by('-created_at'), CRMContractSerializer)
    if not _has(request, 'crm:contract:create'):
        return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
    serializer = CRMContractWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    partner = _partner(data.get('partner_id'))
    if partner is None:
        return Response({'error': '客户不存在'}, status=status.HTTP_400_BAD_REQUEST)
    try:
        contract = services.create_contract(
            name=data['name'], partner=partner, amount=data.get('amount', 0),
            currency=_currency(data.get('currency_id')),
            start_date=data.get('start_date'), end_date=data.get('end_date'),
            signed_at=data.get('signed_at'),
            opportunity=_opportunity(data.get('opportunity_id')),
            quotation=_quotation(data.get('quotation_id')),
            owner=_user(data.get('owner_id')), note=data.get('note', ''),
            operator=request.user,
        )
    except ValueError as exc:
        return _error(exc)
    return Response(CRMContractSerializer(contract).data,
                    status=status.HTTP_201_CREATED)


@api_view(['GET', 'PUT', 'DELETE'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('crm:contract:view')
def contract_detail(request, pk):
    contract = CRMContract.objects.filter(pk=pk).first()
    if contract is None:
        return Response({'error': '合同不存在'}, status=status.HTTP_404_NOT_FOUND)
    if request.method == 'GET':
        return Response(CRMContractSerializer(contract).data)
    if request.method == 'DELETE':
        if not _has(request, 'crm:contract:delete'):
            return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
        try:
            services.delete_contract(contract)
        except ValueError as exc:
            return _error(exc)
        return Response({'ok': True})
    if not _has(request, 'crm:contract:update'):
        return Response({'error': '无权限'}, status=status.HTTP_403_FORBIDDEN)
    serializer = CRMContractWriteSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    data = serializer.validated_data
    for key, field, resolver in (
        ('partner_id', 'partner', _partner), ('currency_id', 'currency', _currency),
        ('owner_id', 'owner', _user),
    ):
        if key in data:
            data[field] = resolver(data.pop(key))
    data.pop('opportunity_id', None)
    data.pop('quotation_id', None)
    try:
        contract = services.update_contract(contract, operator=request.user, **data)
    except ValueError as exc:
        return _error(exc)
    return Response(CRMContractSerializer(contract).data)


@api_view(['GET'])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@require_permission('crm:opportunity:view')
def funnel(request):
    return Response({'stages': services.funnel_stats()})
