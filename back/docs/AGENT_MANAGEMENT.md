# 子代理管理文档

> **目标**: 建立完整的多代理协作开发流程  
> **代理角色**: 
> - 主代理（当前）：项目协调和架构设计
> - 前端子代理：前端界面开发
> - 测试子代理：质量保证和测试

## 1. 子代理创建命令

### 1.1 创建前端子代理
```bash
# 创建前端开发子代理
sessions_spawn \
  --runtime=subagent \
  --label="frontend-dev" \
  --task="前端开发代理：负责React+Ant Design管理后台界面开发" \
  --model=qwen-portal/coder-model
```

### 1.2 创建测试子代理
```bash
# 创建测试质量保证子代理
sessions_spawn \
  --runtime=subagent \
  --label="test-qa" \
  --task="测试代理：负责编写测试用例、执行测试、生成测试报告" \
  --model=qwen-3-coder-plus
```

## 2. 子代理协作流程

### 2.1 开发流程
```
主代理 → (分配任务) → 前端子代理
主代理 → (分配任务) → 测试子代理
前端子代理 → (开发完成) → 通知主代理
测试子代理 → (测试完成) → 提交测试报告
主代理 → (整合) → 发布版本
```

### 2.2 通信协议
- **任务分配**: 使用 `sessions_send` 发送任务指令
- **进度汇报**: 子代理定期发送进度更新
- **问题反馈**: 通过消息通道实时沟通
- **文档共享**: 共享 workspace 文件系统

## 3. 文件系统约定

| 目录 | 用途 | 所有者 |
|------|------|--------|
| `/code/django/frontend/` | 前端代码 | 前端子代理 |
| `/code/django/tests/` | 测试代码 | 测试子代理 |
| `/code/django/docs/` | 文档文件 | 主代理协调 |
| `/code/django/TEST_CASES.md` | 测试用例 | 测试子代理 |
| `/code/django/TEST_REPORT.md` | 测试报告 | 测试子代理 |

## 4. 示例：任务分配

### 4.1 分配前端开发任务
```bash
# 向前端子代理发送任务
sessions_send "frontend-dev" "请开发用户管理界面，包括列表页、创建页、编辑页和删除功能"
```

### 4.2 分配测试任务
```bash
# 向测试子代理发送任务
sessions_send "test-qa" "请为用户管理模块编写测试用例，覆盖创建、查询、编辑、删除功能"
```

## 5. 监控和管理

### 5.1 查看子代理状态
```bash
subagents --action=list
```

### 5.2 控制子代理
```bash
# 向特定子代理发送指令
subagents --action=steer --target="frontend-dev" --message="请开始开发用户列表页面"

# 终止子代理
subagents --action=kill --target="frontend-dev"
```

## 6. 预期输出

### 6.1 前端子代理输出
- 完整的React前端代码
- 用户管理界面组件
- 角色管理界面组件
- API服务集成

### 6.2 测试子代理输出
- 测试用例文档 (TEST_CASES.md)
- 测试报告 (TEST_REPORT.md)
- 自动化测试脚本
- 测试覆盖率报告

---

> **文档版本**: v1.0  
> **最后更新**: 2026-03-10  
> **作者**: 刘顺