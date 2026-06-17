## 安全与隐私规则（Google Standard — Launch Blocking）

### Launch-Security Flag（发布阻断级）
- 任何对外发布的功能必须 LS-Cleared
- Design Doc 阶段自动分配 LS-Flag
- LS-Pending → 禁止发布
- 高风险变更必须完整 Security Design Review

### 安全编码（强制）
- 所有不可信输入必须验证和清理
- SQL 使用参数化查询（禁止字符串拼接）
- HTML 输出强制转义（防 XSS）
- CSRF token 用于所有状态变更请求
- 密钥和凭证存储在 Secret Manager（禁止硬编码）
- 敏感数据禁止在日志中输出

### 加密与传输
- 传输层 TLS 1.2+（禁止明文通信）
- 静态数据加密（AES-256-GCM 或等效）
- 密码哈希使用 bcrypt/scrypt/Argon2（禁止 MD5/SHA1）
- 会话 token 使用安全随机数生成器

### 认证与授权
- 支持 2FA
- 会话管理遵循 OWASP 标准
- 权限边界明确，默认拒绝
- API 速率限制（防暴力破解和 DoS）

### 模糊测试（强制）
- 所有处理不可信输入的代码必须集成模糊测试
- ClusterFuzz / OSS-Fuzz 集成
- 自动 crash → bug 创建 + 分配给 owner
- 连续回归检测

### 依赖安全
- 第三方依赖已知漏洞扫描（每次 CI）
- Critical: < 72h 修复
- High: < 7d 修复
- Medium: < 30d 修复
- 禁止引入 GPL/AGPL 许可证依赖

### 隐私
- 新增用户数据字段 → 隐私影响评估触发
- 数据存储位置变更 → Privacy Working Group 审查
- 第三方数据共享 → 需要 DPA 协议
- 使用 W3C Privacy Questionnaire 作为自评工具

### 安全事件日志
- 安全事件日志保留 ≥ 90 天
- 认证失败、授权拒绝、权限变更 → 记录
- 日志不包含 PII（个人身份信息）