from io import BytesIO

import pytest

from commands import CommandError, CommandStore
from protocol import ProtocolHandler


def test_get_missing_key():
    assert CommandStore().get_response(b"gEt missing") is None


@pytest.mark.parametrize("request_data", [
    b"", [], 42, [None], b"bogus", b"GET", b"GET a b", [b"GET", []],
])
def test_reject_invalid_request(request_data):
    with pytest.raises(CommandError):
        CommandStore().get_response(request_data)


def test_set_replaces_existing_value_and_preserves_nested_values():
    store = CommandStore()
    assert store.get_response(b"set key first") == 1
    nested = {b"items": [None, 0, b"two words"]}
    assert store.get_response([b"SET", b"key", nested]) == 1
    assert store.get_response(b"GET key") == nested
    assert CommandStore().get_response(b"GET key") is None


def test_delete_counts_a_stored_null_once():
    store = CommandStore()
    store.get_response([b"SET", b"k", None])
    assert store.get_response(b"delete k") == 1
    assert store.get_response(b"delete k") == 0


def test_flush_counts_distinct_keys():
    store = CommandStore()
    for command in (b"set a 1", b"set b 1", b"set a 2"):
        store.get_response(command)
    assert store.get_response(b"flush") == 2
    assert store.get_response(b"get b") is None
    assert store.get_response(b"flush") == 0


def test_mget_preserves_order_repeats_and_missing_keys():
    store = CommandStore()
    store.get_response(b"set a first")
    store.get_response(b"set b second")
    assert store.get_response(b"mget b x a b") == [b"second", None, b"first", b"second"]
    assert store.get_response(b"mget") == []


def test_mset_counts_pairs_and_last_duplicate_wins():
    store = CommandStore()
    assert store.get_response(b"mset a 1 a 2 b 3") == 3
    assert store.get_response(b"mget b a") == [b"3", b"2"]
    assert store.get_response(b"mset") == 0


@pytest.mark.parametrize("tail", [[b"orphan"], [[], 1]])
def test_failed_mset_preserves_existing_data(tail):
    store = CommandStore()
    store.get_response(b"set a old")
    with pytest.raises(CommandError):
        store.get_response([b"MSET", b"a", b"new", *tail])
    assert store.get_response(b"get a") == b"old"


@pytest.mark.parametrize("request_data", [
    b"SET key", b"DELETE a b", b"FLUSH extra", [b"SET", {}, 1],
    [b"DELETE", []], [b"MGET", b"ok", {}],
])
def test_invalid_arguments_leave_data_intact(request_data):
    store = CommandStore()
    store.get_response(b"SET k original")
    with pytest.raises(CommandError):
        store.get_response(request_data)
    assert store.get_response(b"GET k") == b"original"


def test_decoded_commands_and_replies_share_the_protocol():
    store = CommandStore()
    protocol = ProtocolHandler()
    requests = BytesIO()
    replies = BytesIO()
    key = b"spaced key\r\n"
    nested = [1, {b"name": b"a\x00b"}]
    commands = [
        [b"MSET", key, nested, b"x", 0],
        [b"MGET", b"x", key, b"missing"],
        [b"DELETE", b"x"],
        [b"FLUSH"],
    ]
    for command in commands:
        protocol.write_response(requests, command)
    requests.seek(0)
    for _ in commands:
        reply = store.get_response(protocol.handle_request(requests))
        protocol.write_response(replies, reply)
    replies.seek(0)
    assert [protocol.handle_request(replies) for _ in commands] == [
        2, [0, nested, None], 1, 1,
    ]
