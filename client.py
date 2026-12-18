from gevent import socket
from gevent.lock import Semaphore

from commands import CommandError
from protocol import Disconnect, Error, ProtocolError, ProtocolHandler


class Client:
    """Send commands over one persistent Mini Redis connection."""

    def __init__(self, host="127.0.0.1", port=31337, timeout=None):
        self._protocol = ProtocolHandler()
        self._lock = Semaphore()
        with socket.create_connection((host, port), timeout=timeout) as connection:
            self._stream = connection.makefile("rwb")

    def execute(self, *args):
        with self._lock:
            if self._stream.closed:
                raise ValueError("Client is closed")
            try:
                self._protocol.write_response(self._stream, args)
                try:
                    reply = self._protocol.handle_request(self._stream)
                except ProtocolError:
                    self.close()
                    raise
            except (Disconnect, OSError):
                self.close()
                raise
            if isinstance(reply, Error):
                raise CommandError(reply.message.decode("utf-8", errors="replace"))
            return reply

    def get(self, key):
        return self.execute("GET", key)

    def set(self, key, value):
        return self.execute("SET", key, value)

    def delete(self, key):
        return self.execute("DELETE", key)

    def flush(self):
        return self.execute("FLUSH")

    def mget(self, *keys):
        return self.execute("MGET", *keys)

    def mset(self, *items):
        return self.execute("MSET", *items)

    def close(self):
        self._stream.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        self.close()
