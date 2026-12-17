import pytest
from gevent import socket

from protocol import Error, ProtocolHandler
from server import Server


@pytest.fixture
def address():
    server = Server(("127.0.0.1", 0))
    server.start()
    try:
        yield server.address
    finally:
        server.stop()


def test_pipelined_requests_on_one_connection(address):
    with socket.create_connection(address, timeout=3) as conn, conn.makefile("rb") as reader:
        conn.sendall(b"+SET key one\r\n+GET key\r\n+DELETE key\r\n")
        protocol = ProtocolHandler()
        assert [protocol.handle_request(reader) for _ in range(3)] == [1, b"one", 1]


@pytest.mark.parametrize("bad_request", [b"+UNKNOWN\r\n", b"+SET missing_value\r\n"])
def test_command_error_keeps_connection_open(address, bad_request):
    with socket.create_connection(address, timeout=3) as conn, conn.makefile("rb") as reader:
        conn.sendall(bad_request + b"+GET absent\r\n")
        protocol = ProtocolHandler()
        error = protocol.handle_request(reader)
        assert isinstance(error, Error) and error.message
        assert protocol.handle_request(reader) is None


@pytest.mark.parametrize("payload", [b"", b"*1\r\n", b"?"])
def test_connection_end(address, payload):
    with socket.create_connection(address, timeout=3) as conn, conn.makefile("rb") as reader:
        conn.sendall(payload)
        conn.shutdown(socket.SHUT_WR)
        if payload:
            assert isinstance(ProtocolHandler().handle_request(reader), Error)
        assert reader.read(1) == b""

    with socket.create_connection(address, timeout=3) as fresh:
        fresh.sendall(b"+FLUSH\r\n")
        with fresh.makefile("rb") as reader:
            assert ProtocolHandler().handle_request(reader) == 0


def test_clients_share_data_while_one_request_is_incomplete(address):
    protocol = ProtocolHandler()
    with socket.create_connection(address, timeout=3) as first, first.makefile("rb") as first_reader:
        first.sendall(b"+SET key one\r\n+GET ")
        assert protocol.handle_request(first_reader) == 1

        with socket.create_connection(address, timeout=3) as second, second.makefile("rb") as second_reader:
            second.sendall(b"+GET key\r\n+SET key two\r\n")
            assert protocol.handle_request(second_reader) == b"one"
            assert protocol.handle_request(second_reader) == 1

        first.sendall(b"key\r\n")
        assert protocol.handle_request(first_reader) == b"two"
