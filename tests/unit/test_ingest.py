"""数据采集模块测试 — ingest schema、API Key 模型、路由端点。"""

import pytest
from pydantic import ValidationError

from src.data.models.project_api_key import (
    KEY_PREFIX,
    ProjectApiKeyModel,
    generate_api_key,
    verify_api_key,
)
from src.schemas.ingest import (
    IngestBatchRequest,
    IngestEventRequest,
    IngestSessionRequest,
    ProjectApiKeyCreate,
)


class TestIngestSessionSchema:
    """验证采集请求 Schema 的数据校验逻辑。"""

    def test_minimal_session_valid(self):
        r = IngestSessionRequest(session_id="abc-123", model="claude-opus")
        assert r.session_id == "abc-123"
        assert r.model == "claude-opus"
        assert r.input_tokens == 0
        assert r.cost_total == 0.0
        assert r.status == "completed"
        assert r.tool_events == []

    def test_full_session_valid(self):
        r = IngestSessionRequest(
            session_id="sess-001",
            model="claude-opus-4-7",
            project_name="my-app",
            cwd="/home/user/projects/my-app",
            input_tokens=5000,
            output_tokens=1200,
            cache_hit_tokens=200,
            cost_input=0.05,
            cost_output=0.10,
            cost_total=0.15,
            tool_calls_count=8,
            duration_minutes=12.5,
            status="completed",
            tool_events=[
                {
                    "tool_name": "Read",
                    "tool_input_size": 100,
                    "tool_result_size": 5000,
                    "estimated_input_tokens": 50,
                    "estimated_result_tokens": 2500,
                    "latency_ms": 150,
                    "event_type": "post",
                }
            ],
        )
        assert r.input_tokens == 5000
        assert r.output_tokens == 1200
        assert r.cost_total == 0.15
        assert r.tool_events[0].tool_name == "Read"

    def test_session_id_required(self):
        with pytest.raises(ValidationError):
            IngestSessionRequest(model="claude-opus")

    def test_model_required(self):
        with pytest.raises(ValidationError):
            IngestSessionRequest(session_id="abc")

    def test_negative_tokens_rejected(self):
        with pytest.raises(ValidationError):
            IngestSessionRequest(session_id="abc", model="claude", input_tokens=-1)

    def test_negative_cost_rejected(self):
        with pytest.raises(ValidationError):
            IngestSessionRequest(session_id="abc", model="claude", cost_total=-0.01)


class TestIngestBatchSchema:
    """批量上报 Schema 测试。"""

    def test_batch_valid(self):
        batch = IngestBatchRequest(
            sessions=[
                IngestSessionRequest(session_id="s1", model="m1"),
                IngestSessionRequest(session_id="s2", model="m2"),
            ]
        )
        assert len(batch.sessions) == 2

    def test_batch_empty(self):
        batch = IngestBatchRequest(sessions=[])
        assert batch.sessions == []

    def test_batch_max_size(self):
        """500 条在限制内。"""
        sessions = [
            IngestSessionRequest(session_id=f"s{i}", model="m")
            for i in range(500)
        ]
        batch = IngestBatchRequest(sessions=sessions)
        assert len(batch.sessions) == 500


class TestIngestEventSchema:
    def test_event_valid(self):
        evt = IngestEventRequest(session_id="sid", tool_name="Read")
        assert evt.session_id == "sid"
        assert evt.event_type == "post"


class TestProjectApiKey:
    """API Key 生成和验证测试。"""

    def test_generate_key_format(self):
        full, prefix, hash_val = generate_api_key()
        assert full.startswith(KEY_PREFIX)
        assert len(full) == len(KEY_PREFIX) + 64  # 32 bytes = 64 hex chars
        assert prefix == full[:12]
        assert len(hash_val) == 64  # SHA256 hex

    def test_generate_key_uniqueness(self):
        """连续生成的 Key 都不同。"""
        keys = [generate_api_key()[0] for _ in range(10)]
        assert len(set(keys)) == 10

    def test_verify_correct_key(self):
        full, _, hash_val = generate_api_key()
        assert verify_api_key(full, hash_val)

    def test_verify_wrong_key(self):
        _, _, hash_val = generate_api_key()
        assert not verify_api_key("cc_pk_deadbeef", hash_val)

    def test_verify_tampered_key(self):
        full, _, hash_val = generate_api_key()
        tampered = full[::-1]  # 反转
        assert not verify_api_key(tampered, hash_val)

    def test_verify_constant_time(self):
        """错误 Key 不应泄露任何时序信息。"""
        full, _, hash_val = generate_api_key()
        wrong = full[:-4] + "0000"
        # 仅验证结果正确，不实际测量时间
        assert not verify_api_key(wrong, hash_val)

    def test_key_prefix_constant(self):
        """确保前缀常量不变（DSN 格式依赖它）。"""
        assert KEY_PREFIX == "cc_pk_"


class TestProjectApiKeySchema:
    def test_create_request_valid(self):
        r = ProjectApiKeyCreate(name="my-key", permission="write")
        assert r.name == "my-key"
        assert r.permission == "write"

    def test_create_request_defaults(self):
        r = ProjectApiKeyCreate()
        assert r.name == "default"
        assert r.permission == "write"


class TestIngestRouterExists:
    """验证路由已正确注册。"""

    def test_router_has_endpoints(self):
        from src.api.routers.ingest import router

        paths = {r.path for r in router.routes}
        assert "/ingest/session" in paths
        assert "/ingest/event" in paths
        assert "/ingest/batch" in paths
        assert "/ingest/health" in paths
