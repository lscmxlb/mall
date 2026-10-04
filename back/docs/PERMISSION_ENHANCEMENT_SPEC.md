# 权限增强规范

## 1. 概述

本文档详细说明了数据可视化系统中权限控制的增强方案。通过在`VisualizationRule`模型中添加细粒度的权限字段，实现了基于角色、部门和团队的数据访问控制。

## 2. 权限模型设计

### 权限级别
系统支持四个级别的权限控制：

| 权限级别 | 描述 | 访问范围 |
|---------|------|----------|
| `public` | 公开 | 所有用户 |
| `team` | 团队 | 指定团队成员 |
| `department` | 部门 | 指定部门成员 |
| `private` | 私有 | 仅所有者和指定角色 |

### 权限字段
在`VisualizationRule`模型中添加了以下字段：

#### 核心字段
- **`owner`**: `ForeignKey(User)` - 规则的所有者
- **`permission_level`**: `CharField` - 权限级别（public/team/department/private）

#### 访问控制列表
- **`allowed_roles`**: `JSONField` - 允许访问的角色列表
- **`allowed_departments`**: `JSONField` - 允许访问的部门列表  
- **`allowed_teams`**: `JSONField` - 允许访问的团队列表

### 数据库索引
为优化权限查询性能，添加了复合索引：
```python
models.Index(fields=['owner', 'permission_level'])
```

## 3. 权限验证逻辑

### can_access() 方法
`VisualizationRule`模型提供了`can_access()`方法用于权限验证：

```python
def can_access(self, user, user_roles=None, user_department=None, user_teams=None):
    """
    Check if a user has permission to access this visualization rule
    """
```

### 验证流程
1. **所有者检查**: 如果用户是规则所有者，直接返回True
2. **公开规则**: 如果权限级别为`public`，返回True
3. **团队级别**: 检查用户是否属于允许的团队
4. **部门级别**: 检查用户是否属于允许的部门
5. **角色检查**: 检查用户是否具有允许的角色
6. **默认拒绝**: 如果以上都不匹配，返回False

### 用户上下文
权限验证需要用户提供以下上下文信息：
- `user`: Django User对象
- `user_roles`: 用户的角色列表
- `user_department`: 用户的部门
- `user_teams`: 用户的团队列表

## 4. API集成

### 查询过滤
在API层，应该根据当前用户的权限上下文过滤可视化规则：

```python
# 获取用户上下文
user_context = {
    'roles': get_user_roles(request.user),
    'department': get_user_department(request.user),
    'teams': get_user_teams(request.user)
}

# 过滤可访问的规则
accessible_rules = []
for rule in VisualizationRule.objects.filter(is_active=True):
    if rule.can_access(request.user, **user_context):
        accessible_rules.append(rule)
```

### 性能优化
对于大量规则的场景，建议使用数据库级别的过滤：

```python
# 公开规则
public_rules = VisualizationRule.objects.filter(permission_level='public')

# 用户自己的规则
own_rules = VisualizationRule.objects.filter(owner=request.user)

# 团队规则（需要JOIN查询）
team_rules = VisualizationRule.objects.filter(
    permission_level='team',
    allowed_teams__contains=user_team
)

# 合并查询结果
accessible_rules = (public_rules | own_rules | team_rules).distinct()
```

## 5. 前端集成

### 权限信息暴露
API响应中应包含权限相关信息：

```json
{
  "id": 123,
  "name": "销售仪表盘",
  "permission_level": "team",
  "owner": "john.doe",
  "can_edit": true,
  "can_delete": false,
  "can_share": true
}
```

### 动态UI控制
前端应根据权限信息动态显示/隐藏操作按钮：

- **编辑权限**: 仅所有者或具有管理角色的用户
- **删除权限**: 仅所有者
- **分享权限**: 所有可访问用户

## 6. 安全考虑

### 数据隔离
- 确保不同权限级别的数据完全隔离
- 防止权限提升攻击
- 验证所有API端点的权限检查

### 审计日志
建议记录以下权限相关事件：
- 规则创建/修改
- 权限级别变更
- 访问被拒绝的尝试

### 默认安全
- 新创建的规则默认为`private`级别
- 所有者始终拥有完全控制权
- 严格的输入验证防止注入攻击

## 7. 测试用例

### 必要的测试场景
1. **所有者访问**: 所有者应能访问自己的所有规则
2. **公开规则**: 所有用户应能访问公开规则
3. **团队访问**: 团队成员应能访问团队规则
4. **部门访问**: 部门成员应能访问部门规则
5. **角色访问**: 具有指定角色的用户应能访问
6. **拒绝访问**: 无权限用户应被拒绝访问
7. **混合权限**: 测试多个条件组合

### 测试数据准备
```python
# 创建测试用户和上下文
user1 = User.objects.create(username='user1')
user2 = User.objects.create(username='user2')

# 创建测试规则
rule_public = VisualizationRule.objects.create(
    name='Public Rule',
    permission_level='public',
    owner=user1
)

rule_team = VisualizationRule.objects.create(
    name='Team Rule',
    permission_level='team',
    owner=user1,
    allowed_teams=['sales']
)
```

## 8. 扩展建议

### 未来功能
- **行级权限**: 基于数据内容的动态权限控制
- **列级权限**: 控制特定字段的可见性
- **时间限制**: 基于时间的临时访问权限
- **审批工作流**: 敏感规则的访问需要审批

### 集成方案
- **LDAP/AD集成**: 从企业目录同步角色和部门信息
- **SSO集成**: 与单点登录系统集成获取用户上下文
- **RBAC系统**: 与现有的基于角色的访问控制系统集成

---
**最后更新**: 2026-03-11  
**适用版本**: Django + Python