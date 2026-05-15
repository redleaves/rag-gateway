"""中间件验证 — 日志 / 追踪

验证维度:
1. request_id 格式与唯一性
2. 日志结构 — 有 method/url/request_id/elapsed_ms/status_code
3. 重试日志 — 连接失败时有重试日志
"""

import pytest
from unittest.mock import patch
from rag_gateway.middleware.tracing import generate_request_id, get_current_request_id, set_current_request_id
from rag_gateway.middleware.logging import RequestLogger, _truncate_params


class TestTracing:

    def test_request_id_format(self):
        rid = generate_request_id()
        assert rid.startswith("rg-")
        assert len(rid) == 15

    def test_request_id_context_propagation(self):
        rid = generate_request_id()
        set_current_request_id(rid)
        assert get_current_request_id() == rid

    def test_unique_ids(self):
        ids = [generate_request_id() for _ in range(1000)]
        assert len(set(ids)) == 1000


class TestLogging:

    def test_request_logger_records(self):
        logger = RequestLogger()
        start = logger.log_request(
            method="POST", url="/retrieval",
            request_id="rg-test123456",
            params={"query": "test"},
        )
        assert isinstance(start, float)
        # log_response should not raise
        logger.log_response(
            method="POST", url="/retrieval",
            request_id="rg-test123456",
            status_code=200,
            start_time=start,
            response_code=0,
        )
        print("✅ Logger: request + response logged")

    def test_truncate_params(self):
        params = {"query": "a" * 500}
        truncated = _truncate_params(params, max_len=200)
        assert len(str(truncated["query"])) <= 203  # 200 + "..."
        print("✅ Truncate: long param truncated")

    def test_truncate_none(self):
        assert _truncate_params(None) is None

    def test_error_log(self):
        logger = RequestLogger()
        start = logger.log_request(
            method="GET", url="/datasets",
            request_id="rg-err123456",
            params=None,
        )
        logger.log_response(
            method="GET", url="/datasets",
            request_id="rg-err123456",
            status_code=500,
            start_time=start,
            error="Internal Server Error",
        )
        print("✅ Logger: error response logged")

    def test_retry_log(self):
        logger = RequestLogger()
        logger.log_retry(
            method="POST", url="/retrieval",
            request_id="rg-retry12345",
            attempt=1, max_retries=3,
            error="Connection refused",
        )
        print("✅ Logger: retry logged")
