from io import BytesIO

import pytest

from protocol import MAX_NESTING, ProtocolError, ProtocolHandler


def decode(wire):
    return ProtocolHandler().handle_request(BytesIO(wire))


def test_nested_array_leaves_next_frame_intact():
    stream = BytesIO(b"*3\r\n*0\r\n*2\r\n:7\r\n$-1\r\n+x\r\n:42\r\n")
    codec = ProtocolHandler()
    assert codec.handle_request(stream) == [[], [7, None], b"x"]
    assert codec.handle_request(stream) == 42


@pytest.mark.parametrize("wire", [b"*1\r\n", b"*-2\r\n", b"*two\r\n"])
def test_invalid_array(wire):
    with pytest.raises(ProtocolError):
        decode(wire)


def test_nesting_boundary():
    assert decode(b"*1\r\n" * MAX_NESTING + b":0\r\n")
    with pytest.raises(ProtocolError, match="nesting"):
        decode(b"*1\r\n" * (MAX_NESTING + 1) + b":0\r\n")


def test_map_count_is_pairs_and_values_can_nest():
    wire = b"%2\r\n+a\r\n%0\r\n:2\r\n*1\r\n%1\r\n+k\r\n+v\r\n"
    assert decode(wire) == {b"a": {}, 2: [{b"k": b"v"}]}


@pytest.mark.parametrize("wire", [
    b"%1\r\n+x\r\n", b"%1\r\n*0\r\n:0\r\n", b"%-3\r\n",
])
def test_invalid_map(wire):
    with pytest.raises(ProtocolError):
        decode(wire)
