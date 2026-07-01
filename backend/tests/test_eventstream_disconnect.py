import httpcore
import httpx

from app.services.eventstream_listener import _is_expected_stream_disconnect


def test_expected_disconnect_errors():
    assert _is_expected_stream_disconnect(httpx.RemoteProtocolError("peer closed"))
    assert _is_expected_stream_disconnect(httpcore.RemoteProtocolError("peer closed"))


def test_unexpected_errors():
    assert not _is_expected_stream_disconnect(ValueError("bad payload"))
    assert not _is_expected_stream_disconnect(httpx.HTTPStatusError("404", request=None, response=None))