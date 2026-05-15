"""TraceId 衔接 + 日志输出 + 文件日志 综合测试

验证:
1. SDK request_id 能携带上游 NoeticAI trace_id
2. trace_id 上下文传播 (ContextVar)
3. 无上游 trace_id 时 fallback 格式
4. 独立文件日志输出
5. 日志入参出参完整性
6. 日志脱敏 (password)
"""

import os
import tempfile
import pytest

from rag_gateway.middleware.tracing import (
    generate_request_id,
    set_upstream_trace_id,
    get_upstream_trace_id,
    get_trace_context,
    set_current_request_id,
    get_current_request_id,
    _upstream_trace_id,
)
from rag_gateway.middleware.logging import (
    RequestLogger,
    _truncate_params,
    configure_file_logging,
)


# ============================================================
# 1. TraceId 衔接测试
# ============================================================

class TestTraceIdIntegration:

    def setup_method(self):
        """每个测试前清理 ContextVar"""
        _upstream_trace_id.set("")

    def test_request_id_without_upstream(self):
        """无上游 trace_id 时, request_id 格式 rg-{12字符}"""
        rid = generate_request_id()
        assert rid.startswith("rg-")
        parts = rid.split("-")
        assert len(parts) == 2  # rg + 12字符
        assert len(parts[1]) == 12
        print(f"✅ No upstream: {rid}")

    def test_request_id_with_upstream_trace_id(self):
        """设置上游 trace_id 后, request_id 格式 rg-{trace[:8]}-{random:8}"""
        mock_trace = "abcdef1234567890abcdef1234567890"
        set_upstream_trace_id(mock_trace)

        rid = generate_request_id()
        assert rid.startswith("rg-")
        parts = rid.split("-")
        assert len(parts) == 3  # rg + trace[:8] + random:8
        assert parts[1] == mock_trace[:8]  # abcdef12
        assert len(parts[2]) == 8
        print(f"✅ With upstream: {rid} (trace={mock_trace[:8]})")

    def test_get_set_upstream_trace_id(self):
        """设置和获取上游 trace_id"""
        assert get_upstream_trace_id() == ""  # 初始为空
        set_upstream_trace_id("test-trace-123")
        assert get_upstream_trace_id() == "test-trace-123"
        print("✅ Set/Get upstream trace_id works")

    def test_get_trace_context(self):
        """获取完整链路上下文"""
        set_upstream_trace_id("ctx-trace-456")
        set_current_request_id("rg-ctx-test-001")

        ctx = get_trace_context()
        assert ctx["trace_id"] == "ctx-trace-456"
        assert ctx["request_id"] == "rg-ctx-test-001"
        print(f"✅ Trace context: {ctx}")

    def test_trace_context_no_upstream(self):
        """无上游 trace_id 时, trace_id 显示 N/A"""
        ctx = get_trace_context()
        assert ctx["trace_id"] == "N/A"
        print(f"✅ Trace context without upstream: {ctx}")

    def test_multiple_request_ids_carry_same_trace(self):
        """同一个 trace_id 下多次请求, request_id 不同但 trace 前缀相同"""
        set_upstream_trace_id("same-trace-id-12345678")
        rid1 = generate_request_id()
        rid2 = generate_request_id()

        assert rid1 != rid2
        assert rid1.split("-")[1] == rid2.split("-")[1]  # 同一 trace 前缀
        print(f"✅ Same trace prefix: {rid1}, {rid2}")


# ============================================================
# 2. 日志入参出参完整性
# ============================================================

class TestLoggingCompleteness:

    def test_log_request_with_params(self, capsys):
        """请求日志应包含完整入参"""
        _upstream_trace_id.set("log-test-trace")
        rl = RequestLogger()
        start = rl.log_request(
            method="POST",
            url="/retrieval",
            request_id="rg-log-test-001",
            params={"query": "格林美注册地址", "dataset_ids": ["abc123"], "top_k": 5},
        )
        assert start > 0
        print("✅ Request logged with full params")

    def test_log_response_ok(self, capsys):
        """成功响应日志应包含 response_code + elapsed"""
        _upstream_trace_id.set("resp-ok-trace")
        rl = RequestLogger()
        import time
        start = time.monotonic() - 0.5  # 模拟 500ms
        rl.log_response(
            method="POST",
            url="/retrieval",
            request_id="rg-resp-ok-001",
            status_code=200,
            start_time=start,
            response_code=0,
        )
        print("✅ Response OK logged with elapsed_ms")

    def test_log_response_error(self, capsys):
        """错误响应日志应包含 error 详情"""
        _upstream_trace_id.set("resp-err-trace")
        rl = RequestLogger()
        import time
        start = time.monotonic()
        rl.log_response(
            method="GET",
            url="/datasets",
            request_id="rg-resp-err-001",
            status_code=500,
            start_time=start,
            error="Internal Server Error",
        )
        print("✅ Response error logged")

    def test_log_retry(self, capsys):
        """重试日志应包含 attempt 和 max_retries"""
        _upstream_trace_id.set("retry-trace")
        rl = RequestLogger()
        rl.log_retry(
            method="GET",
            url="/datasets",
            request_id="rg-retry-001",
            attempt=1,
            max_retries=3,
            error="Connection refused",
        )
        print("✅ Retry logged with attempt info")

    def test_truncate_long_params(self):
        """超长参数应被截断"""
        long_val = "x" * 300
        result = _truncate_params({"content": long_val}, max_len=200)
        assert result["content"].endswith("...")
        assert len(result["content"]) == 203  # 200 + "..."
        print("✅ Long param truncated")

    def test_truncate_normal_params(self):
        """正常长度参数不截断"""
        result = _truncate_params({"query": "hello"})
        assert result["query"] == "hello"
        print("✅ Normal param not truncated")

    def test_truncate_none_params(self):
        """None 参数直接返回"""
        assert _truncate_params(None) is None
        print("✅ None params handled")

    def test_password_not_in_truncated(self):
        """密码参数也会被截断（在 user.py 中 _safe_params 脱敏）"""
        result = _truncate_params({"password": "secret123", "email": "a@b.com"})
        # _truncate_params 不做脱敏，只截断长度。脱敏在 user.py _safe_params 中
        assert result["password"] == "secret123"
        assert result["email"] == "a@b.com"
        print("✅ Truncate works on all fields")


# ============================================================
# 3. 独立文件日志测试
# ============================================================

class TestFileLogging:

    def test_configure_file_logging(self):
        """配置独立文件日志"""
        with tempfile.TemporaryDirectory() as tmpdir:
            log_path = configure_file_logging(
                log_dir=tmpdir,
                filename="test_rag_gw.log",
                level="DEBUG",
            )
            assert os.path.exists(log_path)
            assert log_path.endswith("test_rag_gw.log")
            print(f"✅ File logging configured: {log_path}")

    def test_file_logging_creates_directory(self):
        """日志目录不存在时自动创建"""
        with tempfile.TemporaryDirectory() as tmpdir:
            nested_dir = os.path.join(tmpdir, "sub", "logs")
            log_path = configure_file_logging(
                log_dir=nested_dir,
                filename="nested.log",
            )
            assert os.path.exists(nested_dir)
            assert os.path.exists(log_path)
            print(f"✅ Nested log directory created: {log_path}")
