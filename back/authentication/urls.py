from django.urls import path
from . import views
from . import phone_auth

urlpatterns = [
    path('login/', views.api_login, name='api_login'),
    path('logout/', views.api_logout, name='api_logout'),
    path('user/', views.api_user, name='api_user'),
    path('status/', views.api_status, name='api_status'),
    path('check-session/', views.api_check_session, name='api_check_session'),
    path('csrf/', views.api_csrf, name='api_csrf'),
    # 微信小程序一键登录（code2session + openid 绑定）
    path('wechat/login/', views.wechat_login, name='wechat_login'),
    # 手机号验证码登录
    path('sms/send/', phone_auth.send_sms_code, name='send_sms_code'),
    path('sms/login/', phone_auth.sms_login, name='sms_login'),
]
