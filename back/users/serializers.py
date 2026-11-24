from rest_framework import serializers
from django.contrib.auth.models import User as AuthUser
from .models import User, user_customer_group_id, set_user_customer_group

class UserSerializer(serializers.ModelSerializer):
    """
    用户序列化器
    """
    role_name = serializers.SerializerMethodField()
    
    class Meta:
        model = User
        fields = [
            'id', 'username', 'name', 'email', 'phone',
            'nickname', 'gender', 'city', 'address',
            'is_active', 'date_joined', 'last_login',
            'role_name'
        ]
        read_only_fields = ['id', 'date_joined', 'last_login']
    
    def get_role_name(self, obj):
        if hasattr(obj, 'groups') and obj.groups.exists():
            return obj.groups.first().name
        return '无角色'

class UserCreateSerializer(serializers.ModelSerializer):
    """
    用户创建序列化器（密码字段特殊处理）
    """
    password = serializers.CharField(write_only=True, min_length=6)
    
    class Meta:
        model = User
        fields = [
            'username', 'name', 'email', 'phone', 'password',
            'nickname', 'gender', 'city', 'address',
            'is_active'
        ]
    
    def create(self, validated_data):
        password = validated_data.pop('password')
        user = User.objects.create(**validated_data)
        user.set_password(password)
        user.save()
        return user

class AccountSerializer(serializers.Serializer):
    """账号读写序列化器（对齐 AUTH_USER_MODEL）。

    背景：`/api/users/` 早期读写 `users.User`（`users_user` 表）。项目实际登录、订单、
    角色、AdminProfile 全部挂在 `settings.AUTH_USER_MODEL`（`auth_user`）上，`users_user`
    恒为空表 —— 于是后台「用户管理」列表永远空白、注册的账号也进不了登录体系。
    本序列化器把读写统一到真实账号模型，同时保留前端既有列名：
      name   -> first_name（姓名）
      phone  -> AdminProfile.phone（工作电话）
      nickname/gender/city/address -> 账号模型无对应列，只读返回空串（不再写入遗留表）
    """

    id = serializers.IntegerField(read_only=True)
    username = serializers.CharField(max_length=150)
    name = serializers.CharField(max_length=100, required=False, allow_blank=True)
    email = serializers.EmailField(required=False, allow_blank=True)
    phone = serializers.CharField(max_length=50, required=False, allow_blank=True)
    nickname = serializers.CharField(max_length=100, required=False, allow_blank=True)
    gender = serializers.CharField(max_length=10, required=False, allow_blank=True)
    city = serializers.CharField(max_length=100, required=False, allow_blank=True)
    address = serializers.CharField(max_length=255, required=False, allow_blank=True)
    is_active = serializers.BooleanField(required=False)
    is_staff = serializers.BooleanField(required=False)
    is_superuser = serializers.BooleanField(required=False)
    customer_group = serializers.IntegerField(required=False, allow_null=True)
    customer_group_name = serializers.SerializerMethodField()
    date_joined = serializers.DateTimeField(read_only=True)
    last_login = serializers.DateTimeField(read_only=True, required=False)
    role_name = serializers.SerializerMethodField()
    password = serializers.CharField(write_only=True, min_length=6, required=False)

    def get_customer_group_name(self, obj):
        profile = getattr(obj, 'customer_profile', None)
        return profile.customer_group.name if profile and profile.customer_group_id else ''

    def get_role_name(self, obj):
        if obj.groups.exists():
            return obj.groups.first().name
        return '无角色'

    def _profile(self, user):
        return getattr(user, 'admin_profile', None)

    def to_representation(self, user):
        return {
            'id': user.id,
            'username': user.username,
            'name': user.first_name or '',
            'email': user.email or '',
            'phone': getattr(self._profile(user), 'phone', '') or '',
            'nickname': '',
            'gender': '',
            'city': '',
            'address': '',
            'is_active': user.is_active,
            'is_staff': user.is_staff,
            'is_superuser': user.is_superuser,
            'customer_group': user_customer_group_id(user),
            'customer_group_name': self.get_customer_group_name(user),
            'date_joined': user.date_joined,
            'last_login': user.last_login,
            'role_name': self.get_role_name(user),
        }

    def create(self, validated_data):
        from django.contrib.auth import get_user_model
        password = validated_data.pop('password', None) or ''
        name = validated_data.pop('name', '')
        phone = validated_data.pop('phone', '')
        for readonly in ('nickname', 'gender', 'city', 'address', 'role_name', 'customer_group_name'):
            validated_data.pop(readonly, None)
        group_id = validated_data.pop('customer_group', None)
        user = get_user_model()(**validated_data)
        user.first_name = name
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save()
        set_user_customer_group(user, group_id)
        _set_profile_phone(user, phone)
        return user

    def update(self, user, validated_data):
        name = validated_data.pop('name', None)
        phone = validated_data.pop('phone', None)
        password = validated_data.pop('password', None)
        for readonly in ('nickname', 'gender', 'city', 'address', 'role_name', 'id', 'customer_group_name'):
            validated_data.pop(readonly, None)
        has_group = 'customer_group' in validated_data
        group_id = validated_data.pop('customer_group', None)
        for field, value in validated_data.items():
            setattr(user, field, value)
        if name is not None:
            user.first_name = name
        if password:
            user.set_password(password)
        user.save()
        if has_group:
            set_user_customer_group(user, group_id)
        if phone is not None:
            _set_profile_phone(user, phone)
        return user


def _set_profile_phone(user, phone):
    """工作电话落在 AdminProfile（账号扩展位），没有就建一个。"""
    profile = getattr(user, 'admin_profile', None)
    if profile is None:
        from users.models import AdminProfile
        profile = AdminProfile.objects.create(user=user)
    profile.phone = phone or ''
    profile.save(update_fields=['phone', 'updated_at'])
