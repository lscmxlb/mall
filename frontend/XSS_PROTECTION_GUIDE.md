# XSS防护指南

## 1. 概述

跨站脚本攻击（XSS）是Web应用中最常见的安全漏洞之一。本指南详细说明了在React + TypeScript项目中实施XSS防护的最佳实践。

## 2. HTML转义函数

### escapeHtml函数实现

```typescript
export const escapeHtml = (unsafe: string): string => {
  if (typeof unsafe !== 'string') {
    return String(unsafe);
  }
  
  return unsafe
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
};
```

### 使用场景

- 所有用户输入的显示
- 动态内容渲染
- 数据导出前的处理
- API响应数据的预处理

## 3. 输入验证

### validateInput函数实现

```typescript
export const validateInput = (input: any, maxLength: number = 1000): boolean => {
  if (input === null || input === undefined) {
    return false;
  }
  
  const stringValue = String(input);
  
  // 长度检查
  if (stringValue.length > maxLength) {
    return false;
  }
  
  // 特殊字符检查（可选）
  const dangerousPatterns = [
    /<script/i,
    /javascript:/i,
    /on\w+\s*=/i,
    /<iframe/i,
    /<object/i,
    /<embed/i
  ];
  
  return !dangerousPatterns.some(pattern => pattern.test(stringValue));
};
```

### 组件级验证

在组件中使用输入验证：

```typescript
// 在MetricCard.tsx中的使用示例
if (!validateInput(title, 100)) {
  console.warn('Invalid title input detected');
  return <div>Invalid Input</div>;
}
```

## 4. 安全的数据导出

### CSV导出安全措施

```typescript
// 转义CSV特殊字符
const escapeCsvValue = (value: string): string => {
  if (typeof value !== 'string') {
    return String(value);
  }
  
  // 转义可能引起公式注入的字符
  if (value.startsWith('=')) {
    value = `'${value}`;
  }
  
  // 转义引号和换行符
  if (value.includes('"') || value.includes(',') || value.includes('\n')) {
    value = `"${value.replace(/"/g, '""')}"`;
  }
  
  return escapeHtml(value);
};
```

### PDF导出安全措施

- 确保所有文本内容经过HTML转义
- 避免直接嵌入用户提供的HTML内容
- 使用安全的PDF生成库

## 5. React特定防护

### 避免使用dangerouslySetInnerHTML

永远不要直接使用`dangerouslySetInnerHTML`，除非绝对必要且内容已经过严格验证和转义。

### 使用安全的属性设置

```typescript
// 不安全的做法
<div dangerouslySetInnerHTML={{ __html: userInput }} />

// 安全的做法
<div>{escapeHtml(userInput)}</div>
```

## 6. 权限控制集成

前端权限检查应该与后端权限系统保持一致：

```typescript
// 在组件中检查权限
import { hasPermission } from '../utils/permissions';

const SecureComponent = () => {
  if (!hasPermission('view_sensitive_data')) {
    return <div>无权访问</div>;
  }
  
  return <div>敏感数据内容</div>;
};
```

## 7. 测试建议

### 单元测试

为escapeHtml和validateInput函数编写全面的单元测试：

```typescript
// 测试用例示例
test('escapeHtml should escape special characters', () => {
  expect(escapeHtml('<script>alert("xss")</script>'))
    .toBe('&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt;');
});
```

### 渗透测试

- 使用包含XSS payload的测试数据
- 验证所有用户输入点的安全性
- 检查导出文件是否包含未转义的内容

## 8. 监控和日志

- 记录可疑的输入尝试
- 监控异常的用户行为
- 定期审计安全日志

## 9. 持续改进

- 定期更新依赖库
- 关注新的XSS攻击向量
- 进行安全培训和代码审查

## 10. 参考资源

- [OWASP XSS Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html)
- [React Security Best Practices](https://reactjs.org/docs/security.html)
- [CSP (Content Security Policy) Guide](https://developer.mozilla.org/en-US/docs/Web/HTTP/CSP)

---
**最后更新**: 2026-03-11
**版本**: 1.0