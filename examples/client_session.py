from client import Client
from server import Server


def main():
    server = Server(("127.0.0.1", 0))
    server.start()
    try:
        with Client(*server.address) as client:
            print(client.mset("k1", "v1", "k2", ["v2-0", 1, "v2-2"], "k3", "v3"))
            print(client.get("k2"))
            print(client.mget("k3", "k1"))
            print(client.delete("k1"))
            print(client.get("k1"))
            print(client.delete("k1"))
            print(client.set("kx", {"vx": {"vy": 0, "vz": [1, 2, 3]}}))
            print(client.get("kx"))
            print(client.flush())
    finally:
        server.stop()


if __name__ == "__main__":
    main()
