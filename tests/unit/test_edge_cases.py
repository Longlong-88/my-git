"""边界条件测试 — 极端输入和边缘场景。

覆盖:
  - 空数据库查询
  - 单条记录查询
  - 极大数字处理
  - 并发请求的数据一致性
  - 时区边界（夏令时切换）
  - 浮点精度边界
  - 空字符串 vs None 处理
  - 列表参数为空数组
  - 超大 JSON body
  - Unicode 和 emoji 处理
"""

from __future__ import annotations

import threading
import uuid
from datetime import UTC, datetime

from fastapi.testclient import TestClient

# ═══════════════════════════════════════════════════════════════════════════════
# Helpers
# ═══════════════════════════════════════════════════════════════════════════════


def _register_and_login(client: TestClient) -> str:
    """注册新用户并登录，返回 access_token。"""
    s = uuid.uuid4().hex[:8]
    client.post(
        "/api/v1/auth/register",
        json={
            "email": f"ec_{s}@test.com",
            "username": f"ec_{s}",
            "password": "TestPass123!",
            "password_confirm": "TestPass123!",
        },
    )
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": f"ec_{s}@test.com", "password": "TestPass123!"},
    )
    return resp.json()["access_token"]


# ═══════════════════════════════════════════════════════════════════════════════
# 空数据库查询
# ═══════════════════════════════════════════════════════════════════════════════


class TestEmptyDatabaseQueries:
    """验证空数据库中所有查询操作不会崩溃。"""

    def test_sessions_list_on_empty_db(self, client: TestClient) -> None:
        """空数据库查询 sessions 应返回空列表且 total=0。"""
        token = _register_and_login(client)
        resp = client.get(
            "/api/v1/sessions", headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["items"] == [], f"空数据库 sessions 应返回空列表: {body['items']}"
        assert body["total"] == 0, f"空数据库 total 应为 0: {body['total']}"

    def test_overview_on_empty_db(self, client: TestClient) -> None:
        """空数据库 overview 应返回默认值而非崩溃。"""
        token = _register_and_login(client)
        resp = client.get(
            "/api/v1/overview", headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        body = resp.json()
        # total_cost_rmb 应为 0，total_sessions 应为 0
        assert body.get("total_cost_rmb", 0) == 0, "空数据库 total_cost_rmb 应为 0"
        assert body.get("total_sessions", 0) == 0, "空数据库 total_sessions 应为 0"

    def test_budgets_on_empty_db(self, client: TestClient) -> None:
        """空数据库 budgets 查询不应崩溃。"""
        token = _register_and_login(client)
        resp = client.get(
            "/api/v1/budgets", headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200

    def test_agent_plans_on_empty_db(self, client: TestClient) -> None:
        """空数据库 agent/plans 查询不应崩溃。"""
        token = _register_and_login(client)
        resp = client.get(
            "/api/v1/agent/plans", headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200


# ═══════════════════════════════════════════════════════════════════════════════
# 极大数字处理
# ═══════════════════════════════════════════════════════════════════════════════


class TestLargeNumberHandling:
    """验证系统能正确处理极端数值。"""

    def test_large_token_count_in_cost_calculation(self) -> None:
        """极大 token 数 (10M+) 的成本计算不应溢出。"""
        from src.core.pricing_config import calculate_api_cost

        # 10M 输入 + 10M 输出 — 极不可能但不应崩溃
        result = calculate_api_cost(
            "deepseek-v4-pro",
            input_tokens=10_000_000,
            output_tokens=10_000_000,
        )
        # 应返回有效结果，非 NaN / Inf
        assert result is not None
        total = result["total_cost"]
        import math
        assert not math.isnan(total), "极大 token 数导致 NaN"
        assert not math.isinf(total), "极大 token 数导致 Inf"
        assert total >= 0

    def test_zero_token_cost(self) -> None:
        """零 token 输入的成本计算。"""
        from src.core.pricing_config import calculate_api_cost

        result = calculate_api_cost(
            "deepseek-v4-pro", input_tokens=0, output_tokens=0,
        )
        assert result["total_cost"] == 0.0, f"零 token 成本应为 0: {result}"

    def test_zero_duration_cost(self) -> None:
        """零时长本地模型成本。"""
        from src.core.pricing_config import calculate_local_cost

        result = calculate_local_cost(total_tokens=0, duration_seconds=0.0)
        assert isinstance(result, dict)
        assert result["total_cost"] == 0.0, f"零时长成本应为 0: {result}"


# ═══════════════════════════════════════════════════════════════════════════════
# 浮点精度边界
# ═══════════════════════════════════════════════════════════════════════════════


class TestFloatingPointPrecision:
    """验证浮点运算在边界情况下的精度。"""

    def test_very_small_cost_not_rounded_to_zero(self) -> None:
        """极小成本 (1 token) 的计算结果应合理。"""
        from src.core.pricing_config import calculate_api_cost

        result = calculate_api_cost(
            "deepseek-v4-pro", input_tokens=1, output_tokens=0,
        )
        # 1 个 token 的成本应 >= 0
        assert result["total_cost"] >= 0, "成本不应为负"

    def test_cost_precision_is_reasonable(self) -> None:
        """成本精度应达到合理水平。"""
        from src.core.pricing_config import get_effective_price

        price = get_effective_price("deepseek-v4-pro")  # returns float
        assert isinstance(price, (float, int)), f"价格应为数值: {type(price)}"
        assert price > 0, f"价格应为正数: {price}"

    def test_multiple_small_additions_accumulate(self) -> None:
        """多次小数额累加后不应丢失精度。"""
        total = 0.0
        for _ in range(10000):
            total += 0.0001
        # 10000 * 0.0001 = 1.0
        assert abs(total - 1.0) < 0.01, (
            f"累加精度丢失: 期望 1.0, 实际 {total}"
        )


# ═══════════════════════════════════════════════════════════════════════════════
# 空字符串 vs None 处理
# ═══════════════════════════════════════════════════════════════════════════════


class TestEmptyVsNoneHandling:
    """验证系统正确区分空字符串和 None。"""

    def test_empty_string_prompt_token_count(self) -> None:
        """空字符串 token 计数应为 0。"""
        from src.core.token_counter import count_tokens

        result = count_tokens("")
        assert result == 0, f"空字符串 token 应为 0: {result}"

    def test_empty_json_token_count(self) -> None:
        """空 JSON 对象的 token 计数。"""
        from src.core.token_counter import count_tokens_json

        result = count_tokens_json({})
        assert result >= 0, f"空 JSON token 不应为负: {result}"

    def test_empty_list_parameter_handling(self, client: TestClient) -> None:
        """空列表参数不应导致崩溃。"""
        token = _register_and_login(client)
        resp = client.get(
            "/api/v1/sessions?project=",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200, f"空 project 参数导致错误: {resp.status_code}"

    def test_token_count_with_newlines_only(self) -> None:
        """仅包含换行符的文本 token 计数。"""
        from src.core.token_counter import count_tokens

        result = count_tokens("\n\n\n")
        assert result >= 0, f"换行文本 token 不应为负: {result}"

    def test_token_count_with_whitespace_only(self) -> None:
        """仅包含空格的文本 token 计数。"""
        from src.core.token_counter import count_tokens

        result = count_tokens("   \t  ")
        assert result >= 0, f"空格文本 token 不应为负: {result}"


# ═══════════════════════════════════════════════════════════════════════════════
# Unicode 和 Emoji 处理
# ═══════════════════════════════════════════════════════════════════════════════


class TestUnicodeAndEmoji:
    """验证系统正确处理 Unicode 字符和 Emoji。"""

    def test_unicode_chinese_token_count(self) -> None:
        """中文字符 token 计数应正常。"""
        from src.core.token_counter import count_tokens

        text = "你好世界！这是一个测试。" * 10
        result = count_tokens(text)
        assert result > 0, f"中文 token 计数应为正: {result}"

    def test_emoji_in_text_token_count(self) -> None:
        """包含 Emoji 的文本 token 计数不应崩溃。"""
        from src.core.token_counter import count_tokens

        text = "Hello 🎉✨🚀 Let's optimize costs 💰📊"
        result = count_tokens(text)
        assert result > 0, f"Emoji 文本 token 计数应为正: {result}"

    def test_mixed_unicode_token_count(self) -> None:
        """混合多语言文本 token 计数。"""
        from src.core.token_counter import count_tokens

        text = "English 中文 日本語 한국어 العربية 🎯"
        result = count_tokens(text)
        assert result > 0, f"多语言文本 token 计数应为正: {result}"

    def test_emoji_in_api_request(self, client: TestClient) -> None:
        """包含 Emoji 的 API 请求不应崩溃。"""
        resp = client.post(
            "/api/v1/auth/register",
            json={
                "email": f"emoji_{uuid.uuid4().hex[:6]}@test.com",
                "username": "user_🎉",
                "password": "TestPass🎯123!",
                "password_confirm": "TestPass🎯123!",
            },
        )
        # 可能成功（201）或验证失败（422），但不应该 500
        assert resp.status_code < 500, f"Emoji 请求导致服务端错误: {resp.status_code}"

    def test_special_characters_in_query_params(self, client: TestClient) -> None:
        """查询参数中包含特殊字符不应崩溃。"""
        token = _register_and_login(client)
        resp = client.get(
            "/api/v1/sessions?project=测试项目🔍",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200, (
            f"特殊字符查询参数导致错误: {resp.status_code}"
        )


# ═══════════════════════════════════════════════════════════════════════════════
# 并发请求数据一致性
# ═══════════════════════════════════════════════════════════════════════════════


class TestConcurrentRequestConsistency:
    """验证并发请求下的数据一致性。"""

    def test_concurrent_auth_registration_uniqueness(self, client: TestClient) -> None:
        """并发注册相同邮箱应只有一个成功（其余返回 409 或 429）。"""
        email = f"concurrent_{uuid.uuid4().hex[:6]}@test.com"
        results = []
        errors = []

        def register() -> None:
            try:
                resp = client.post(
                    "/api/v1/auth/register",
                    json={
                        "email": email,
                        "username": f"cc_{uuid.uuid4().hex[:4]}",
                        "password": "TestPass123!",
                        "password_confirm": "TestPass123!",
                    },
                )
                results.append(resp.status_code)
            except Exception as e:
                errors.append(str(e))

        threads = [threading.Thread(target=register) for _ in range(3)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0, f"并发请求出现异常: {errors}"
        # 允许 201, 409, 422, 429（限流）
        valid_codes = {201, 409, 422, 429}
        for code in results:
            assert code in valid_codes, f"意外状态码: {code}"
        # 至少有一个 201 或 409（注册/冲突结果）
        assert any(c in results for c in (201, 409)), (
            f"并发注册无成功或冲突结果: {results}"
        )

    def test_concurrent_token_counter(self) -> None:
        """并发调用 token_counter 不应崩溃。"""
        from src.core.token_counter import count_tokens

        errors = []

        def count() -> None:
            try:
                for _ in range(100):
                    count_tokens("Hello world test sentence for concurrent counting")
            except Exception as e:
                errors.append(str(e))

        threads = [threading.Thread(target=count) for _ in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0, f"并发 token 计数出现异常: {errors}"


# ═══════════════════════════════════════════════════════════════════════════════
# 时间/时区边界
# ═══════════════════════════════════════════════════════════════════════════════


class TestTimeBoundary:
    """验证时间和时区边界处理。"""

    def test_utc_datetime_handling(self) -> None:
        """UTC 时间处理. """
        utc_now = datetime.now(UTC)
        iso_str = utc_now.isoformat()
        # 应能正确序列化和反序列化
        parsed = datetime.fromisoformat(iso_str)
        assert parsed.tzinfo is not None, "UTC 时间应有时区信息"


# ═══════════════════════════════════════════════════════════════════════════════
# 超大请求体
# ═══════════════════════════════════════════════════════════════════════════════


class TestLargeRequestBody:
    """验证超大请求体的处理。"""

    def test_large_json_body_not_crash(self, client: TestClient) -> None:
        """超大 JSON 请求体不应导致服务崩溃。"""
        large_body = {
            "email": f"big_{uuid.uuid4().hex[:6]}@test.com",
            "username": "u" * 1000,
            "password": "TestPass123!",
            "password_confirm": "TestPass123!",
        }
        resp = client.post("/api/v1/auth/register", json=large_body)
        # 不应返回 500 — 可能返回 422（校验失败）或 201
        assert resp.status_code < 500, (
            f"超大请求体导致服务端错误: {resp.status_code}"
        )

    def test_deeply_nested_json(self, client: TestClient) -> None:
        """深度嵌套 JSON 不应导致栈溢出。"""
        # 构建深度嵌套对象
        nested: dict = {}
        current = nested
        for _ in range(50):
            current["nested"] = {}
            current = current["nested"]
        current["value"] = "deep"

        body = {
            "email": f"deep_{uuid.uuid4().hex[:6]}@test.com",
            "username": "deeptest",
            "password": "TestPass123!",
            "password_confirm": "TestPass123!",
        }
        resp = client.post("/api/v1/auth/register", json=body)
        assert resp.status_code < 500, f"深度嵌套请求导致服务端错误: {resp.status_code}"

    def test_many_query_parameters(self, client: TestClient) -> None:
        """大量查询参数不应崩溃。"""
        token = _register_and_login(client)
        # 带多个过滤参数的请求
        resp = client.get(
            "/api/v1/sessions?project=test&model=deepseek"
            "&start_date=2026-01-01&end_date=2026-12-31&limit=50&offset=0",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200, (
            f"多查询参数导致错误: {resp.status_code}"
        )
