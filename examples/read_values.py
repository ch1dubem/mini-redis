from io import BytesIO

from protocol import Disconnect, ProtocolHandler


def main():
    wire = BytesIO(b"+ready\r\n:42\r\n$4\r\na\r\nb\r\n$0\r\n\r\n$-1\r\n")
    handler = ProtocolHandler()
    while True:
        try:
            value = handler.handle_request(wire)
        except Disconnect:
            return
        print(repr(value))


if __name__ == "__main__":
    main()
