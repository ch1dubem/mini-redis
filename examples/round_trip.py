from io import BytesIO

from protocol import ProtocolHandler


def main():
    handler = ProtocolHandler()
    stream = BytesIO()
    values = [["v2-0", 1, "v2-2"], {"vx": {"vy": 0, "vz": [1, 2, 3]}}]
    for value in values:
        handler.write_response(stream, value)
    stream.seek(0)
    for _ in values:
        print(handler.handle_request(stream))


if __name__ == "__main__":
    main()
