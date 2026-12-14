from dataclasses import dataclass
from typing import BinaryIO


class Disconnect(EOFError):
    """The peer closed the connection between frames."""


class ProtocolError(ValueError):
    """A frame is malformed or incomplete."""


@dataclass(frozen=True)
class Error:
    message: bytes


def _read_line(stream: BinaryIO) -> bytes:
    line = stream.readline()
    if not line.endswith(b"\r\n") or b"\r" in line[:-2]:
        raise ProtocolError("Expected a CRLF-terminated line")
    return line[:-2]


def _integer(raw: bytes) -> int:
    digits = raw[1:] if raw[:1] in (b"-", b"+") else raw
    if not digits.isdigit():
        raise ProtocolError("Expected a decimal integer")
    try:
        return int(raw)
    except ValueError as error:
        raise ProtocolError("Integer exceeds the supported digit count") from error


def _read_exact(stream: BinaryIO, length: int) -> bytes:
    data = bytearray()
    while len(data) < length:
        chunk = stream.read(min(length - len(data), 65536))
        if not chunk:
            raise ProtocolError("Incomplete bulk string")
        data.extend(chunk)
    return bytes(data)


class ProtocolHandler:
    def handle_request(self, stream: BinaryIO):
        """Consume one value and leave the next frame on the stream."""
        prefix = stream.read(1)
        if not prefix:
            raise Disconnect()
        if prefix == b"+":
            return _read_line(stream)
        if prefix == b"-":
            return Error(_read_line(stream))
        if prefix == b":":
            return _integer(_read_line(stream))
        if prefix == b"$":
            length = _integer(_read_line(stream))
            if length == -1:
                return None
            if length < 0:
                raise ProtocolError("Invalid bulk string length")
            data = _read_exact(stream, length)
            if _read_exact(stream, 2) != b"\r\n":
                raise ProtocolError("Missing bulk string terminator")
            return data
        raise ProtocolError(f"Unknown frame prefix {prefix!r}")
