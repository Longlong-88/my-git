"""OWASP Top 10 安全渗透测试套件。

测试覆盖:
  - A01:2021 访问控制破坏 → test_auth_bypass.py
  - A02:2021 加密失败 → test_auth_bypass.py (JWT), test_cors_config.py
  - A03:2021 注入 → test_sql_injection.py, test_input_validation.py
  - A04:2021 不安全设计 → test_rate_limiting.py
  - A05:2021 安全配置错误 → test_cors_config.py
  - A06:2021 易受攻击和过时的组件 → config/security/safety-policy.yml
  - A07:2021 身份识别和身份验证失败 → test_auth_bypass.py
  - A08:2021 软件和数据完整性故障 → test_input_validation.py
  - A09:2021 安全日志和监控失败 → (log monitoring, 由现有测试覆盖)
  - A10:2021 服务器端请求伪造 → test_input_validation.py (URL validation)

运行: pytest tests/security/ -v
"""
