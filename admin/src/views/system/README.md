# 系统配置管理模块

## 功能概述
- 系统配置列表展示
- 系统配置创建、编辑、删除
- 配置项详情查看

## API 接口
- GET `/system-configs/` - 获取系统配置列表
- GET `/system-configs/{key}/` - 获取系统配置详情
- POST `/system-configs/` - 创建系统配置
- PUT `/system-configs/{key}/` - 更新系统配置
- DELETE `/system-configs/{key}/` - 删除系统配置

## 组件结构
- `SystemConfig.tsx` - 系统配置管理主界面