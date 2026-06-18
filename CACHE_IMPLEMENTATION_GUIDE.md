# Redis缓存实现指南

## 1. 概述

本指南详细说明了在数据可视化系统中实现的Redis缓存层。该缓存服务旨在优化数据查询性能，减少数据库负载，并提供可靠的缓存管理功能。

## 2. 核心组件

### CacheService类
位于 `data_visualization/services/cache_service.py`，提供了完整的Redis缓存操作接口。

#### 主要方法
- `get(key)`: 获取缓存数据
- `set(key, value, ttl)`: 设置缓存数据
- `delete(key)`: 删除单个缓存项
- `invalidate_pattern(pattern)`: 批量删除匹配模式的缓存项

#### 特性
- **自动连接池管理**: 使用Redis连接池优化性能
- **优雅降级**: Redis不可用时自动降级，不影响核心功能
- **JSON序列化**: 自动处理复杂数据结构的序列化/反序列化
- **错误处理**: 完善的日志记录和异常处理

## 3. 配置要求

### Django设置
在Django的settings.py中配置以下参数：

```python
# Redis配置
REDIS_HOST = 'localhost'  # Redis服务器地址
REDIS_PORT = 6379         # Redis端口
REDIS_DB = 0              # Redis数据库
REDIS_PASSWORD = None     # Redis密码（可选）
```

### 依赖安装
确保安装了redis-py库：
```bash
pip install redis
```

## 4. 使用示例

### 基本使用
```python
from data_visualization.services import cache_service

# 设置缓存
cache_service.set('user_data_123', {'name': 'John', 'age': 30}, ttl=3600)

# 获取缓存
user_data = cache_service.get('user_data_123')

# 删除缓存
cache_service.delete('user_data_123')
```

### 在数据聚合服务中使用
缓存服务已集成到`DataAggregationService`中，自动缓存聚合结果：

```python
from data_visualization.services.data_aggregation import DataAggregationService

service = DataAggregationService()
# 聚合结果会自动缓存，相同请求会直接返回缓存结果
result = service.aggregate_data_paginated(queryset, config)
```

### 批量缓存失效
当数据更新时，可以批量清除相关缓存：

```python
# 清除所有与用户相关的缓存
cache_service.invalidate_pattern('user:*')

# 清除所有可视化相关的缓存
cache_service.invalidate_pattern('visualization:*')
```

## 5. 缓存键设计规范

为确保缓存的有效性和可维护性，建议遵循以下缓存键命名规范：

### 键格式
```
{category}:{identifier}:{version}
```

### 示例
- `aggregation:{hash}:{size}` - 聚合结果缓存
- `visualization:rule:{id}` - 可视化规则缓存
- `dashboard:{id}:config` - 仪表盘配置缓存
- `user:{id}:preferences` - 用户偏好设置缓存

### 最佳实践
1. **包含版本信息**: 当数据结构变更时，通过版本号避免缓存不一致
2. **使用哈希值**: 对于复杂查询参数，使用哈希值作为标识符
3. **保持一致性**: 整个项目使用统一的命名约定
4. **合理设置TTL**: 根据数据更新频率设置合适的过期时间

## 6. 性能监控

### 日志记录
缓存服务会记录以下事件：
- 连接失败
- 缓存操作失败
- 缓存命中/未命中（可通过扩展添加）

### 监控指标建议
- 缓存命中率
- 平均响应时间
- Redis内存使用情况
- 连接池使用情况

## 7. 故障排除

### 常见问题
1. **Redis连接失败**: 检查Redis服务状态和网络连接
2. **缓存未生效**: 验证缓存键是否正确，检查TTL设置
3. **内存不足**: 调整Redis最大内存限制或优化缓存策略

### 调试技巧
- 启用DEBUG日志级别查看详细缓存操作
- 使用Redis CLI工具直接检查缓存内容
- 临时禁用缓存验证核心功能是否正常

## 8. 扩展建议

### 高级功能
- **分布式锁**: 在缓存失效时防止缓存击穿
- **多级缓存**: 结合内存缓存和Redis缓存
- **缓存预热**: 应用启动时预加载热点数据
- **智能TTL**: 根据访问模式动态调整过期时间

### 监控集成
- 集成Prometheus监控缓存指标
- 添加健康检查端点
- 实现缓存统计面板

---
**最后更新**: 2026-03-11  
**适用版本**: Django + Python + Redis