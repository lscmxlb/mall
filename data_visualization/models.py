from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, MaxValueValidator
import json
from typing import Dict, Any, Optional

class Dashboard(models.Model):
    """
    仪表盘模型 - 用于组织和展示可视化图表
    """
    name = models.CharField(max_length=200, verbose_name="仪表盘名称")
    description = models.TextField(blank=True, verbose_name="描述")
    owner = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name="所有者")
    shared_with = models.ManyToManyField(User, related_name='shared_dashboards', blank=True, verbose_name="共享给用户")
    is_public = models.BooleanField(default=False, verbose_name="是否公开")
    layout_config = models.JSONField(default=dict, blank=True, verbose_name="布局配置")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="更新时间")
    is_active = models.BooleanField(default=True, verbose_name="是否激活")
    
    class Meta:
        verbose_name = "仪表盘"
        verbose_name_plural = "仪表盘"
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['owner', 'is_active']),
            models.Index(fields=['is_public', 'is_active']),
        ]
    
    def __str__(self):
        return f"{self.name} ({self.owner.username})"


class ChartConfig(models.Model):
    """
    图表配置模型 - 定义单个图表的配置
    """
    CHART_TYPES = [
        ('line', '折线图'),
        ('bar', '柱状图'),
        ('pie', '饼图'),
        ('scatter', '散点图'),
        ('area', '面积图'),
        ('table', '表格'),
        ('kpi', 'KPI指标'),
        ('heatmap', '热力图'),
    ]
    
    name = models.CharField(max_length=200, verbose_name="图表名称")
    description = models.TextField(blank=True, verbose_name="描述")
    dashboard = models.ForeignKey(Dashboard, on_delete=models.CASCADE, related_name='chart_configs', verbose_name="所属仪表盘")
    chart_type = models.CharField(max_length=20, choices=CHART_TYPES, verbose_name="图表类型")
    data_source = models.CharField(max_length=100, verbose_name="数据源")  # e.g., 'audit', 'workflow', 'tools', 'users'
    query_config = models.JSONField(default=dict, verbose_name="查询配置")
    visualization_config = models.JSONField(default=dict, verbose_name="可视化配置")
    position = models.PositiveIntegerField(default=0, verbose_name="位置序号")
    refresh_interval = models.PositiveIntegerField(default=300, verbose_name="刷新间隔(秒)")  # 5分钟默认
    is_active = models.BooleanField(default=True, verbose_name="是否激活")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="更新时间")
    
    class Meta:
        verbose_name = "图表配置"
        verbose_name_plural = "图表配置"
        ordering = ['dashboard', 'position']
        indexes = [
            models.Index(fields=['dashboard', 'is_active']),
            models.Index(fields=['data_source', 'is_active']),
        ]
    
    def __str__(self):
        return f"{self.name} - {self.get_chart_type_display()}"


class DataMetric(models.Model):
    """
    数据指标模型 - 存储预计算的指标数据
    """
    METRIC_TYPES = [
        ('count', '计数'),
        ('sum', '求和'),
        ('avg', '平均值'),
        ('min', '最小值'),
        ('max', '最大值'),
        ('rate', '比率'),
        ('trend', '趋势'),
    ]
    
    name = models.CharField(max_length=200, verbose_name="指标名称")
    code = models.CharField(max_length=100, unique=True, verbose_name="指标代码")
    description = models.TextField(blank=True, verbose_name="描述")
    metric_type = models.CharField(max_length=20, choices=METRIC_TYPES, verbose_name="指标类型")
    data_source = models.CharField(max_length=100, verbose_name="数据源")
    calculation_formula = models.TextField(blank=True, verbose_name="计算公式")
    aggregation_level = models.CharField(max_length=50, default='daily', verbose_name="聚合级别")  # daily, hourly, weekly, monthly
    is_active = models.BooleanField(default=True, verbose_name="是否激活")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="更新时间")
    
    class Meta:
        verbose_name = "数据指标"
        verbose_name_plural = "数据指标"
        ordering = ['name']
        indexes = [
            models.Index(fields=['code']),
            models.Index(fields=['data_source', 'is_active']),
        ]
    
    def __str__(self):
        return f"{self.name} ({self.code})"


class MetricDataPoint(models.Model):
    """
    指标数据点模型 - 存储具体的指标数值
    """
    metric = models.ForeignKey(DataMetric, on_delete=models.CASCADE, related_name='data_points', verbose_name="指标")
    value = models.DecimalField(max_digits=20, decimal_places=6, verbose_name="数值")
    timestamp = models.DateTimeField(verbose_name="时间戳")
    dimension_values = models.JSONField(default=dict, blank=True, verbose_name="维度值")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")
    
    class Meta:
        verbose_name = "指标数据点"
        verbose_name_plural = "指标数据点"
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['metric', 'timestamp']),
            models.Index(fields=['timestamp']),
        ]
        unique_together = ['metric', 'timestamp']
    
    def __str__(self):
        return f"{self.metric.name}: {self.value} at {self.timestamp}"


class VisualizationRule(models.Model):
    """
    可视化规则模型 - 定义数据如何被可视化和过滤
    """
    RULE_TYPES = [
        ('filter', '过滤规则'),
        ('transform', '转换规则'),
        ('aggregate', '聚合规则'),
        ('format', '格式化规则'),
    ]
    
    PERMISSION_LEVELS = [
        ('public', '公开'),
        ('team', '团队'),
        ('department', '部门'),
        ('private', '私有'),
    ]
    
    name = models.CharField(max_length=200, verbose_name="规则名称")
    description = models.TextField(blank=True, verbose_name="描述")
    rule_type = models.CharField(max_length=20, choices=RULE_TYPES, verbose_name="规则类型")
    rule_config = models.JSONField(default=dict, verbose_name="规则配置")
    data_source = models.CharField(max_length=100, verbose_name="适用数据源")
    priority = models.PositiveIntegerField(default=100, validators=[MinValueValidator(1), MaxValueValidator(1000)], verbose_name="优先级")
    is_active = models.BooleanField(default=True, verbose_name="是否激活")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="更新时间")
    
    # 权限控制字段
    owner = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name="所有者")
    permission_level = models.CharField(max_length=20, choices=PERMISSION_LEVELS, default='private', verbose_name="权限级别")
    allowed_roles = models.JSONField(default=list, blank=True, verbose_name="允许的角色列表")
    allowed_departments = models.JSONField(default=list, blank=True, verbose_name="允许的部门列表")
    allowed_teams = models.JSONField(default=list, blank=True, verbose_name="允许的团队列表")
    
    class Meta:
        verbose_name = "可视化规则"
        verbose_name_plural = "可视化规则"
        ordering = ['priority', 'name']
        indexes = [
            models.Index(fields=['data_source', 'is_active']),
            models.Index(fields=['rule_type', 'priority']),
            models.Index(fields=['owner', 'permission_level']),
        ]
    
    def __str__(self):
        return f"{self.name} ({self.get_rule_type_display()})"

    def can_access(self, user, user_roles=None, user_department=None, user_teams=None):
        """
        Check if a user has permission to access this visualization rule
        
        Args:
            user: User object
            user_roles: List of user's roles
            user_department: User's department
            user_teams: List of user's teams
            
        Returns:
            bool: True if user can access, False otherwise
        """
        # Owner always has access
        if self.owner == user:
            return True
            
        # Public rules are accessible to everyone
        if self.permission_level == 'public':
            return True
            
        # Team level access
        if self.permission_level == 'team' and user_teams:
            if any(team in self.allowed_teams for team in user_teams):
                return True
                
        # Department level access
        if self.permission_level == 'department' and user_department:
            if user_department in self.allowed_departments:
                return True
                
        # Role-based access
        if self.permission_level in ['team', 'department', 'private'] and user_roles:
            if any(role in self.allowed_roles for role in user_roles):
                return True
                
        return False