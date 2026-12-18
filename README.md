# Mini Redis

## Description of the Project

Mini Redis is a Python key-value store with a TCP server and a client. Keys stay in memory for the life of the server. Clients can store binary strings, integers, lists and dictionaries, then read them back from another connection. Text comes back as bytes, and a missing key returns `None`.

## User Stories

- I can keep one connection open to read and update several keys.
- I can fetch several values in one request and get them back in the order I asked for them.
- I can use two clients to see changes to the same store.

## Setup

### Prerequisites

The project was tested with Python 3.12. From the project directory on macOS or Linux, run the following commands.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

### Running the Server and Client

Start the server in one terminal. It listens on `127.0.0.1` at port `31337`.

```sh
python -m server
```

Open a second terminal in the same directory, activate the virtual environment and start Python. This session stores a list and asks for it alongside a missing key.

```python
from client import Client

with Client() as db:
    db.set("cart", ["tea", 2])
    print(db.mget("cart", "missing"))
```

```text
[[b'tea', 2], None]
```

| Method | Return value |
| --- | --- |
| `get(key)` | Stored value, or `None` for a missing key |
| `set(key, value)` | 1 after inserting or replacing the value |
| `delete(key)` | 1 if the key existed, otherwise 0 |
| `mget(*keys)` | One value per key, in request order |
| `mset(*items)` | Number of key-value pairs written |
| `flush()` | Number of keys removed from the store |

### Running the Tests

```sh
python -m pytest -q
```

## Technologies Used

Python, gevent, TCP sockets and pytest.

## Demo

`examples.client_session` starts its own server on an available local port and runs all six commands. It writes three keys, deletes one and adds a nested dictionary. The final flush removes three keys. The other two examples show how individual values and nested collections travel over the wire.

```sh
python -m examples.client_session
python -m examples.read_values
python -m examples.round_trip
```

## Resources

- [Write your own miniature Redis with Python](https://charlesleifer.com/blog/building-a-simple-redis-server-with-python/) by Charles Leifer
