from dataclasses import dataclass
from io import BytesIO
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


MAX_NESTING = 64


class ProtocolHandler:
    def handle_request(self, stream: BinaryIO):
        """Consume one value and leave the next frame on the stream."""
        return self._read_value(stream, 0)

    def _read_value(self, stream, depth):
        prefix = stream.read(1)
        if not prefix:
            if depth:
                raise ProtocolError("Incomplete collection")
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
        if prefix in (b"*", b"%"):
            if depth >= MAX_NESTING:
                raise ProtocolError("Collection nesting limit exceeded")
            count = _integer(_read_line(stream))
            if count < 0:
                raise ProtocolError("Invalid collection size")
            if prefix == b"*":
                return [self._read_value(stream, depth + 1) for _ in range(count)]
            pairs = {}
            for _ in range(count):
                key = self._read_value(stream, depth + 1)
                if isinstance(key, (list, dict)):
                    raise ProtocolError("Collection keys must be scalar values")
                pairs[key] = self._read_value(stream, depth + 1)
            return pairs
        raise ProtocolError(f"Unknown frame prefix {prefix!r}")

    def write_response(self, stream: BinaryIO, value) -> None:
        """Encode a complete response before writing it to a buffered stream."""
        buffer = BytesIO()
        self._write_value(buffer, value, 0)
        data = buffer.getbuffer()
        while data:
            written = stream.write(data)
            if not written:
                raise OSError("Response stream did not accept data")
            data = data[written:]
        stream.flush()

    def _write_value(self, buffer, value, depth):
        if isinstance(value, str):
            value = value.encode("utf-8")
        if isinstance(value, bytes):
            buffer.write(b"$%d\r\n" % len(value))
            buffer.write(value)
            buffer.write(b"\r\n")
        elif type(value) is int:
            buffer.write(b":%d\r\n" % value)
        elif value is None:
            buffer.write(b"$-1\r\n")
        elif isinstance(value, Error):
            if not isinstance(value.message, bytes) or any(c in value.message for c in (b"\r", b"\n")):
                raise ProtocolError("Expected a single-line error message in bytes")
            buffer.write(b"-" + value.message + b"\r\n")
        elif isinstance(value, (list, tuple, dict)):
            if depth >= MAX_NESTING:
                raise ProtocolError("Collection nesting limit exceeded")
            if isinstance(value, dict):
                buffer.write(b"%%%d\r\n" % len(value))
                keys = set()
                for key, item in value.items():
                    if isinstance(key, tuple):
                        raise ProtocolError("Collection keys must be scalar values")
                    wire_key = key.encode("utf-8") if isinstance(key, str) else key
                    if wire_key in keys:
                        raise ProtocolError("Duplicate key after encoding")
                    keys.add(wire_key)
                    self._write_value(buffer, wire_key, depth + 1)
                    self._write_value(buffer, item, depth + 1)
            else:
                buffer.write(b"*%d\r\n" % len(value))
                for item in value:
                    self._write_value(buffer, item, depth + 1)
        else:
            raise ProtocolError(f"Unsupported value type: {type(value).__name__}")
