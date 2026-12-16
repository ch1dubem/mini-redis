class CommandError(ValueError):
    """The request cannot be executed by the store."""


def _key(value):
    if isinstance(value, (list, dict)):
        raise CommandError("A key must be a scalar value")
    return value


class CommandStore:
    """Dispatch decoded requests against one in-memory key-value store."""

    def __init__(self):
        self._data = {}
        self._commands = {
            b"GET": (1, self._get),
            b"SET": (2, self._set),
            b"DELETE": (1, self._delete),
            b"FLUSH": (0, self._flush),
            b"MGET": (None, self._mget),
            b"MSET": (None, self._mset),
        }

    def get_response(self, request):
        if isinstance(request, bytes):
            request = request.split()
        if not isinstance(request, list) or not request:
            raise CommandError("Expected a nonempty command")
        name, *args = request
        if not isinstance(name, bytes):
            raise CommandError("Expected a command name in bytes")
        command = name.upper()
        if command not in self._commands:
            raise CommandError(f"Unknown command {name!r}")
        arity, handler = self._commands[command]
        if arity is not None and len(args) != arity:
            raise CommandError(f"{command.decode()} expects {arity} arguments")
        return handler(*args)

    def _get(self, key):
        return self._data.get(_key(key))

    def _set(self, key, value):
        self._data[_key(key)] = value
        return 1

    def _delete(self, key):
        key = _key(key)
        if key in self._data:
            del self._data[key]
            return 1
        return 0

    def _flush(self):
        count = len(self._data)
        self._data.clear()
        return count

    def _mget(self, *keys):
        return [self._get(key) for key in keys]

    def _mset(self, *items):
        if len(items) % 2:
            raise CommandError("MSET expects key-value pairs")
        pairs = {_key(items[i]): items[i + 1] for i in range(0, len(items), 2)}
        self._data.update(pairs)
        return len(items) // 2
