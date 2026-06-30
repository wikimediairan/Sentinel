from app.services.eventstream_listener import _parse_stream_line


def test_parse_ndjson_line():
    event = _parse_stream_line('{"user":"Alice","revision":{"new":1}}')
    assert event is not None
    assert event["user"] == "Alice"


def test_parse_sse_data_line():
    event = _parse_stream_line('data: {"user":"Bob","revision":{"new":2}}')
    assert event is not None
    assert event["user"] == "Bob"


def test_parse_ignores_empty_and_noise():
    assert _parse_stream_line("") is None
    assert _parse_stream_line(": keepalive") is None