from io import BytesIO

import pytest

from protocol import Disconnect, Error, ProtocolError, ProtocolHandler


def read(data):
    return ProtocolHandler().handle_request(BytesIO(data))


@pytest.mark.parametrize("frame,value", [
    (b"+ready\r\n", b"ready"), (b"+\r\n", b""),
    (b"-ERR unknown command\r\n", Error(b"ERR unknown command")),
    (b":0\r\n", 0), (b":-17\r\n", -17), (b":+3\r\n", 3),
])
def test_line_values(frame, value):
    assert read(frame) == value


def test_clean_eof():
    with pytest.raises(Disconnect):
        read(b"")


@pytest.mark.parametrize("frame", [
    b"+unfinished", b"+bare LF\n", b"+extra\rCR\r\n", b"!unknown\r\n",
    b":1_0\r\n", b": 3\r\n", b":-\r\n",
])
def test_invalid_line(frame):
    with pytest.raises(ProtocolError):
        read(frame)


@pytest.mark.parametrize("frame,value", [
    (b"$0\r\n\r\n", b""), (b"$-1\r\n", None),
    (b"$5\r\n\x00\xff\r\nA\r\n", b"\x00\xff\r\nA"),
])
def test_bulk_values(frame, value):
    assert read(frame) == value


@pytest.mark.parametrize("frame", [
    b"$-2\r\n", b"$two\r\n", b"$4\r\nab", b"$2\r\nab\r", b"$2\r\nabXX",
])
def test_invalid_bulk_string(frame):
    with pytest.raises(ProtocolError):
        read(frame)


def test_short_reads_and_adjacent_frames():
    class ShortReader(BytesIO):
        def read(self, size=-1):
            return super().read(min(2, size))

    source = ShortReader(b"$5\r\nhello\r\n:42\r\n")
    handler = ProtocolHandler()
    assert handler.handle_request(source) == b"hello"
    assert handler.handle_request(source) == 42
    with pytest.raises(Disconnect):
        handler.handle_request(source)
