from io import BytesIO

import pytest

from protocol import Error, ProtocolError, ProtocolHandler


@pytest.mark.parametrize("value,wire,decoded", [
    ("café", b"$5\r\ncaf\xc3\xa9\r\n", "café".encode()),
    (b"\0\r\n", b"$3\r\n\0\r\n\r\n", b"\0\r\n"),
    (-7, b":-7\r\n", -7), (None, b"$-1\r\n", None),
    (Error(b"ERR test"), b"-ERR test\r\n", Error(b"ERR test")),
    ((), b"*0\r\n", []), ({}, b"%0\r\n", {}),
    ((3, None), b"*2\r\n:3\r\n$-1\r\n", [3, None]),
    ({"x": 2}, b"%1\r\n$1\r\nx\r\n:2\r\n", {b"x": 2}),
])
def test_wire_encoding(value, wire, decoded):
    codec = ProtocolHandler()
    stream = BytesIO()
    codec.write_response(stream, value)
    assert stream.getvalue() == wire
    stream.seek(0)
    assert codec.handle_request(stream) == decoded


@pytest.mark.parametrize("value", [
    [1, object()], Error(b"multi\nline"), True, {(1, 2): 3}, {"x": 1, b"x": 2},
])
def test_invalid_values_leave_destination_untouched(value):
    destination = BytesIO()
    with pytest.raises(ProtocolError):
        ProtocolHandler().write_response(destination, value)
    assert destination.getvalue() == b""


def test_encoder_bounds_nesting():
    value = []
    value.append(value)
    with pytest.raises(ProtocolError, match="nesting"):
        ProtocolHandler().write_response(BytesIO(), value)


def test_short_writes_complete_before_flush():
    class ShortWriter(BytesIO):
        flushed = False

        def write(self, data):
            return super().write(data[:2])

        def flush(self):
            self.flushed = True
            super().flush()

    stream = ShortWriter()
    ProtocolHandler().write_response(stream, 1234)
    assert stream.getvalue() == b":1234\r\n"
    assert stream.flushed

def test_tutorial_values_round_trip_in_one_stream():
    codec = ProtocolHandler()
    stream = BytesIO()
    values = [[b"v2-0", 1, b"v2-2"], {b"vx": {b"vy": 0, b"vz": [1, 2, 3]}}]
    for value in values:
        codec.write_response(stream, value)
    stream.seek(0)
    assert [codec.handle_request(stream) for _ in values] == values
    assert stream.read() == b""
