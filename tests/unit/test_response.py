"""Unit tests for src.utils.response — unified API response helpers."""

from __future__ import annotations

from src.utils.response import (
    APIErrorResponse,
    APIResponse,
    created,
    error,
    paginated,
    success,
)


class TestAPIResponse:
    def test_default_response(self):
        resp = APIResponse()
        assert resp.code == 200
        assert resp.message == "success"
        assert resp.data is None

    def test_custom_response(self):
        resp = APIResponse(code=201, message="created", data={"id": 1})
        assert resp.code == 201
        assert resp.message == "created"
        assert resp.data == {"id": 1}


class TestAPIErrorResponse:
    def test_error_response(self):
        resp = APIErrorResponse(code=404, message="not found")
        assert resp.code == 404
        assert resp.message == "not found"
        assert resp.detail is None

    def test_error_response_with_detail(self):
        resp = APIErrorResponse(code=422, message="validation error", detail={"field": "email"})
        assert resp.code == 422
        assert resp.detail == {"field": "email"}


class TestSuccess:
    def test_basic_success(self):
        result = success()
        assert result["code"] == 200
        assert result["message"] == "success"
        assert result["data"] is None

    def test_success_with_data(self):
        result = success(data={"items": [1, 2, 3]})
        assert result["code"] == 200
        assert result["data"] == {"items": [1, 2, 3]}

    def test_success_with_custom_message(self):
        result = success(message="operation completed")
        assert result["message"] == "operation completed"


class TestCreated:
    def test_basic_created(self):
        result = created()
        assert result["code"] == 201
        assert result["message"] == "created"
        assert result["data"] is None

    def test_created_with_data(self):
        result = created(data={"id": 42})
        assert result["code"] == 201
        assert result["data"] == {"id": 42}

    def test_created_with_custom_message(self):
        result = created(message="resource created")
        assert result["message"] == "resource created"


class TestError:
    def test_basic_error(self):
        result = error(code=400, message="bad request")
        assert result["code"] == 400
        assert result["message"] == "bad request"
        assert "detail" not in result

    def test_error_with_detail(self):
        result = error(code=422, message="validation", detail={"field": "name"})
        assert result["code"] == 422
        assert result["detail"] == {"field": "name"}

    def test_error_server_error(self):
        result = error(code=500, message="internal server error")
        assert result["code"] == 500


class TestPaginated:
    def test_basic_paginated(self):
        result = paginated(items=[1, 2], total=100, limit=10, offset=0)
        assert result["code"] == 200
        assert result["data"]["items"] == [1, 2]
        assert result["data"]["total"] == 100
        assert result["data"]["limit"] == 10
        assert result["data"]["offset"] == 0

    def test_paginated_empty(self):
        result = paginated(items=[], total=0, limit=10, offset=20)
        assert result["data"]["items"] == []
        assert result["data"]["total"] == 0

    def test_paginated_custom_message(self):
        result = paginated(items=[], total=0, limit=10, offset=0, message="no results")
        assert result["message"] == "no results"
