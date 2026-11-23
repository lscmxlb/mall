from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    MemberCardBatchViewSet,
    MemberCardViewSet,
    StoredCardBatchViewSet,
    StoredCardFaceViewSet,
    StoredCardRewardViewSet,
    StoredCardViewSet,
)

router = DefaultRouter()
router.register('faces', StoredCardFaceViewSet, basename='stored-card-face')
router.register('batches', StoredCardBatchViewSet, basename='stored-card-batch')
router.register('cards', StoredCardViewSet, basename='stored-card')
router.register('rewards', StoredCardRewardViewSet, basename='stored-card-reward')
router.register('member-card-batches', MemberCardBatchViewSet, basename='member-card-batch')
router.register('member-cards', MemberCardViewSet, basename='member-card')

urlpatterns = router.urls