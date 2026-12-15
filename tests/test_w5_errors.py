"""W5: phân loại lỗi tool → message cho model."""
import httpx

from app.agent.errors import format_tool_error, http_status_from_exc


class _Resp:
    def __init__(self, code: int):
        self.status_code = code


class _HttpErr(Exception):
    def __init__(self, code: int):
        self.response = _Resp(code)
        super().__init__(f"HTTP {code}")


def test_http_status_from_exc():
    assert http_status_from_exc(_HttpErr(403)) == 403
    assert http_status_from_exc(RuntimeError("x")) is None


def test_format_maps_status_codes():
    assert "Access denied" in format_tool_error(None, _HttpErr(403))
    assert "Not found" in format_tool_error(None, _HttpErr(404))
    assert "Bad request" in format_tool_error(None, _HttpErr(400))
    assert "Rate limited" in format_tool_error(None, _HttpErr(429))
    assert "server error" in format_tool_error(None, _HttpErr(500)).lower()
    assert "server error" in format_tool_error(None, _HttpErr(502)).lower()


def test_format_timeout():
    assert "timed out" in format_tool_error(None, httpx.ReadTimeout("slow")).lower()
    assert "timed out" in format_tool_error(None, TimeoutError()).lower()
