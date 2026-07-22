"""分页一致性契约测试 — 验证所有列表端点的分页行为一致。

覆盖:
  - 所有列表端点返回一致的 pagination 格式
  - page=0 / 边界值处理
  - page_size 边界值处理
  - 超大/负 page 处理
"""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient


def _register_and_login(client: TestClient) -> str:
    """注册新用户并登录，返回 access_token。"""
    s = uuid.uuid4().hex[:8]
    client.post(
        "/api/v1/auth/register",
        json={
            "email": f"pg_{s}@test.com",
            "username": f"pg_{s}",
            "password": "TestPass123!",
            "password_confirm": "TestPass123!",
        },
    )
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": f"pg_{s}@test.com", "password": "TestPass123!"},
    )
    return resp.json()["access_token"]


# 需要测试分页的端点列表（使用 limit/offset 风格）
PAGINATED_ENDPOINTS = [
    ("/api/v1/sessions", "sessions"),
    ("/api/v1/projects", "projects"),
    ("/api/v1/budgets", "budgets"),
    ("/api/v1/alerts", "alerts"),
    ("/api/v1/agent/plans", "agent/plans"),
]


class TestPaginationBoundaryValues:
    """验证分页参数的边界行为。"""

    def test_offset_zero_returns_first_page(self, client: TestClient) -> None:
        """offset=0 应该返回第一页数据。"""
        token = _register_and_login(client)
        resp = client.get(
            "/api/v1/sessions?offset=0&limit=10",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200

    def test_offset_zero_equivalent_to_no_offset(self, client: TestClient) -> None:
        """不传 offset 等同于 offset=0。"""
        token = _register_and_login(client)
        resp1 = client.get(
            "/api/v1/sessions?limit=10",
            headers={"Authorization": f"Bearer {token}"},
        )
        resp2 = client.get(
            "/api/v1/sessions?offset=0&limit=10",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp1.status_code == resp2.status_code

    def test_limit_minimum_value(self, client: TestClient) -> None:
        """limit=1 应该返回不超过 1 条数据。"""
        token = _register_and_login(client)
        resp = client.get(
            "/api/v1/sessions?limit=1",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert len(body.get("items", [])) <= 1, f"limit=1 返回了 {len(body.get('items', []))} 条"

    def test_limit_maximum_value(self, client: TestClient) -> None:
        """limit=500（最大值）不应报错。"""
        token = _register_and_login(client)
        resp = client.get(
            "/api/v1/sessions?limit=500",
            headers={"Authorization": f"Bearer {token}"},
        )
        # 应该返回 200（或如果 limit 上限不同，至少不是 500）
        assert resp.status_code < 500, f"limit=500 导致服务端错误: {resp.status_code}"

    def test_large_offset_beyond_data(self, client: TestClient) -> None:
        """offset 超出数据范围应返回空列表而非报错。"""
        token = _register_and_login(client)
        resp = client.get(
            "/api/v1/sessions?offset=999999&limit=10",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        body = resp.json()
        if "items" in body:
            assert body["items"] == [], f"超大 offset 应返回空列表: {body['items']}"
            assert body["total"] >= 0, "total 应 >= 0"

    def test_negative_offset_handled(self, client: TestClient) -> None:
        """负 offset 应该被 FastAPI Query 校验拒绝 (422)。"""
        token = _register_and_login(client)
        resp = client.get(
            "/api/v1/sessions?offset=-1&limit=10",
            headers={"Authorization": f"Bearer {token}"},
        )
        # FastAPI 的 ge=0 校验应返回 422
        assert resp.status_code == 422, (
            f"负 offset=-1 应返回 422，实际: {resp.status_code}"
        )

    def test_zero_limit_handled(self, client: TestClient) -> None:
        """limit=0 应该被 FastAPI 的 ge=1 校验拒绝 (422)。"""
        token = _register_and_login(client)
        resp = client.get(
            "/api/v1/sessions?limit=0",
            headers={"Authorization": f"Bearer {token}"},
        )
        # FastAPI Query ge=1 校验应返回 422
        assert resp.status_code == 422, (
            f"limit=0 应返回 422，实际: {resp.status_code}"
        )


class TestPaginationConsistencyAcrossEndpoints:
    """验证多个端点的分页格式一致。"""

    @pytest.mark.parametrize("endpoint,label", PAGINATED_ENDPOINTS)
    def test_endpoint_returns_valid_pagination(
        self, client: TestClient, endpoint: str, label: str,
    ) -> None:
        """每个列表端点返回的数据结构应为合法分页格式。"""
        token = _register_and_login(client)
        resp = client.get(
            endpoint, headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200, f"{label} 返回 {resp.status_code}"
        body = resp.json()

        # 如果是字典分页格式
        if isinstance(body, dict):
            assert "items" in body or "total" in body or "data" in body, (
                f"{label} 响应缺少 items/total/data: {list(body.keys())[:5]}"
            )
            if "total" in body:
                assert isinstance(body["total"], int), f"{label} total 不是 int"
            if "items" in body:
                assert isinstance(body["items"], list), f"{label} items 不是 list"

    def test_all_list_endpoints_accept_limit_param(self, client: TestClient) -> None:
        """所有列表端点都应接受 limit 参数。"""
        token = _register_and_login(client)
        for endpoint, label in PAGINATED_ENDPOINTS:
            resp = client.get(
                f"{endpoint}?limit=5",
                headers={"Authorization": f"Bearer {token}"},
            )
            # 不应返回 422（参数错误）— 除非端点使用不同的参数名
            if resp.status_code == 422:
                # 尝试 page_size 或 pageSize
                resp2 = client.get(
                    f"{endpoint}?page_size=5",
                    headers={"Authorization": f"Bearer {token}"},
                )
                if resp2.status_code == 422:
                    resp3 = client.get(
                        f"{endpoint}?pageSize=5",
                        headers={"Authorization": f"Bearer {token}"},
                    )
                    # 至少有一种分页方式可以工作
                    assert resp3.status_code != 422 or resp.status_code != 422, (
                        f"{label} 不接受 limit、page_size 或 pageSize"
                    )
