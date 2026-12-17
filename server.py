from gevent.pool import Pool
from gevent.server import StreamServer

from commands import CommandError, CommandStore
from protocol import Disconnect, Error, ProtocolError, ProtocolHandler


class Server(StreamServer):
    def __init__(self, listener=("127.0.0.1", 31337), max_clients=64):
        self.store = CommandStore()
        self.protocol = ProtocolHandler()
        super().__init__(listener, spawn=Pool(max_clients))

    def handle(self, connection, address):
        try:
            with connection.makefile("rwb") as stream:
                self._serve_requests(stream)
        except ConnectionError:
            return

    def _serve_requests(self, stream):
        while True:
            try:
                request = self.protocol.handle_request(stream)
            except Disconnect:
                return
            except ProtocolError as error:
                self.protocol.write_response(stream, Error(str(error).encode("utf-8")))
                return

            try:
                reply = self.store.get_response(request)
            except CommandError as error:
                reply = Error(str(error).encode("utf-8"))
            self.protocol.write_response(stream, reply)


if __name__ == "__main__":
    Server().serve_forever()
