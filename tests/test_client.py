import gevent
import pytest
from gevent.server import StreamServer

from client import Client
from commands import CommandError
from protocol import Disconnect, ProtocolError, ProtocolHandler


def test_execute_and_close(address):
    with Client(*address, timeout=3) as client:
        assert client.execute("SET", b"two words", [1, None]) == 1
        assert client.execute("GET", b"two words") == [1, None]
    client.close()
    with pytest.raises(ValueError, match="closed"):
        client.execute("GET", b"two words")


def test_command_and_encoding_errors_leave_connection_usable(address):
    with Client(*address, timeout=3) as client:
        with pytest.raises(CommandError, match="Unknown command"):
            client.execute("unknown")
        with pytest.raises(ProtocolError):
            client.execute("SET", b"x", object())
        assert client.execute("GET", b"x") is None


def test_tutorial_session(address):
    with Client(*address, timeout=3) as client:
        assert client.mset("k1", "v1", "k2", ["v2-0", 1, "v2-2"], "k3", "v3") == 3
        assert client.get("k2") == [b"v2-0", 1, b"v2-2"]
        assert client.mget("k3", "k1") == [b"v3", b"v1"]
        assert client.delete("k1") == 1
        assert client.get("k1") is None
        assert client.delete("k1") == 0
        assert client.set("kx", {"vx": {"vy": 0, "vz": [1, 2, 3]}}) == 1
        assert client.get("kx") == {b"vx": {b"vy": 0, b"vz": [1, 2, 3]}}
        assert client.flush() == 3
        assert client.mget("k2", "k3", "kx") == [None, None, None]


def test_concurrent_calls_receive_their_own_replies(address):
    with Client(*address, timeout=3) as client:
        client.mset("a", 1, "b", 2)
        reads = [gevent.spawn(client.get, key) for key in ("b", "a", "a", "b")]
        assert [read.get(timeout=3) for read in reads] == [2, 1, 1, 2]


@pytest.mark.parametrize("response,error", [(b"", Disconnect), (b"?", ProtocolError)])
def test_unreadable_reply_closes_client(response, error):
    def handle(connection, address):
        with connection.makefile("rb") as reader:
            ProtocolHandler().handle_request(reader)
        connection.sendall(response)

    server = StreamServer(("127.0.0.1", 0), handle)
    server.start()
    try:
        with Client(*server.address, timeout=3) as client:
            with pytest.raises(error):
                client.get("key")
            with pytest.raises(ValueError, match="closed"):
                client.get("key")
    finally:
        server.stop()
