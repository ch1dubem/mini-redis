import pytest

from server import Server


@pytest.fixture
def address():
    server = Server(("127.0.0.1", 0))
    server.start()
    try:
        yield server.address
    finally:
        server.stop()
