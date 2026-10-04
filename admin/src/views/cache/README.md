# 缓存管理模块

## 功能概述
- 缓存条目列表展示
- 缓存条目创建、删除
- 缓存状态显示（有效/过期/永不过期）

## API 接口
- GET `/cache-entries/` - 获取缓存条目列表
- POST `/cache-entries/` - 创建缓存条目
- DELETE `/cache-entries/{key}/` - 删除缓存条目

## 组件结构
- `CacheManagement.tsx` - 缓存管理主界面