# 批量操作管理模块

## 功能概述
- 批量操作列表展示
- 批量操作详情查看
- 批量操作创建、编辑、删除
- 批量操作项目明细查看

## API 接口
- GET `/batch-operations/` - 获取批量操作列表
- GET `/batch-operations/{id}/` - 获取批量操作详情
- GET `/batch-operations/{id}/items/` - 获取批量操作项目
- DELETE `/batch-operations/{id}/` - 删除批量操作

## 组件结构
- `BatchOperations.tsx` - 批量操作列表主界面
- `BatchOperationDetail.tsx` - 批量操作详情界面