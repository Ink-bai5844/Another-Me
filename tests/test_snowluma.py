from __future__ import annotations

import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from app import snowluma


class FakeSocket:
    def __init__(self, chunks):
        self.chunks = list(chunks)
        self.sent = []

    def recv(self, size):
        if not self.chunks:
            return b""
        chunk = self.chunks.pop(0)
        if len(chunk) <= size:
            return chunk
        self.chunks.insert(0, chunk[size:])
        return chunk[:size]

    def sendall(self, data):
        self.sent.append(data)


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()


class SnowLumaMessageTests(unittest.TestCase):
    def test_message_segments_are_normalized(self):
        message = [
            {"type": "text", "data": {"text": "你好"}},
            {"type": "at", "data": {"qq": "123"}},
            {"type": "image", "data": {"file": "not-read"}},
            {"type": "unknown", "data": {}},
        ]

        self.assertEqual("你好@123[图片][unknown]", snowluma._message_text(message))

    def test_raw_message_is_used_when_segments_have_no_content(self):
        self.assertEqual("后备文本", snowluma._message_text([], " 后备文本 "))

    def test_message_mentions_extract_structured_and_raw_account_ids(self):
        message = [
            {"type": "text", "data": {"text": "先咬"}},
            {"type": "at", "data": {"qq": "24799347", "name": "24799347"}},
            {"type": "at", "data": {"qq": "3211981700"}},
        ]
        self.assertEqual(["24799347", "3211981700"], snowluma._message_mentions(message))
        self.assertEqual(["24799347"], snowluma._message_mentions("@24799347"))
        self.assertEqual(["24799347"], snowluma._message_mentions("[CQ:at,qq=24799347]"))


class SnowLumaClientTests(unittest.TestCase):
    def make_client(self):
        return snowluma.SnowLumaClient(Path("Z:/does-not-exist"))

    def test_config_selects_http_and_universal_ws_nodes_from_arrays(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            config_dir = root / "config"
            config_dir.mkdir()
            payload = {
                "mode": "snapshot",
                "networks": {
                    "httpServers": [{
                        "host": "0.0.0.0", "port": 3100, "path": "/onebot",
                        "accessToken": "fake-http-token",
                    }],
                    "wsServers": [
                        {"host": "127.0.0.1", "port": 3101, "path": "/api", "role": "Api"},
                        {
                            "host": "::", "port": 3102, "path": "/events", "role": "Universal",
                            "accessToken": "fake-ws-token",
                        },
                    ],
                },
            }
            (config_dir / "onebot_12345.json").write_text(json.dumps(payload), encoding="utf-8")
            client = snowluma.SnowLumaClient(root)

            loaded = client._config()

        self.assertEqual("http://127.0.0.1:3100/onebot", loaded["http_url"])
        self.assertEqual("ws://127.0.0.1:3102/events", loaded["ws_url"])
        self.assertEqual("fake-http-token", loaded["http_token"])
        self.assertEqual("fake-ws-token", loaded["ws_token"])

    def test_events_are_buffered_only_under_their_exact_target(self):
        client = self.make_client()
        client._self_id = "999"
        client._handle_event({
            "post_type": "message", "message_type": "private", "message_id": -10,
            "user_id": 101, "time": 10,
            "message": [{"type": "text", "data": {"text": "私聊消息"}}],
            "sender": {"nickname": "好友"},
        })
        client._handle_event({
            "post_type": "message", "message_type": "group", "message_id": 20,
            "group_id": 202, "user_id": 303, "time": 11,
            "message": [{"type": "text", "data": {"text": "群消息"}}],
            "sender": {"card": "群成员"},
        })

        self.assertEqual("私聊消息", client._buffers[("private", "101")][0]["content"])
        self.assertEqual("群消息", client._buffers[("group", "202")][0]["content"])
        self.assertNotIn(("private", "202"), client._buffers)
        self.assertEqual("-10", client._buffers[("private", "101")][0]["message_id"])

    def test_group_mentions_mark_only_the_current_account(self):
        client = self.make_client()
        client._self_id = "24799347"
        client._handle_event({
            "post_type": "message", "message_type": "group", "message_id": 21,
            "group_id": 202, "user_id": 321, "time": 10,
            "message": [
                {"type": "at", "data": {"qq": "24799347"}},
                {"type": "text", "data": {"text": "咬我"}},
            ],
            "sender": {"nickname": "霁"},
        })
        client._handle_event({
            "post_type": "message", "message_type": "group", "message_id": 22,
            "group_id": 202, "user_id": 321, "time": 11,
            "message": [
                {"type": "at", "data": {"qq": "3211981700"}},
                {"type": "text", "data": {"text": "抱走"}},
            ],
            "sender": {"nickname": "霁"},
        })

        rows = list(client._buffers[("group", "202")])
        self.assertTrue(rows[0]["mentions_self"])
        self.assertEqual(["24799347"], rows[0]["mention_user_ids"])
        self.assertFalse(rows[1]["mentions_self"])
        self.assertEqual(["3211981700"], rows[1]["mention_user_ids"])

    def test_history_is_merged_as_baseline_and_marks_self_messages(self):
        client = self.make_client()
        client.ensure_listener = mock.Mock()
        client._connected = True
        client._config = mock.Mock(return_value={"account": "999"})
        client._action = mock.Mock(return_value={"messages": [
            {
                "message_type": "private", "message_id": 1, "user_id": 101,
                "time": 1, "message": [{"type": "text", "data": {"text": "对方"}}],
                "sender": {"nickname": "好友"},
            },
            {
                "message_type": "private", "message_id": 2, "user_id": 999,
                "time": 2, "message": [{"type": "text", "data": {"text": "自己"}}],
                "sender": {"nickname": "自己"},
            },
        ]})

        snapshot = client.snapshot({"target_type": "private", "target_id": "101"})

        self.assertTrue(snapshot["ok"])
        self.assertEqual([False, True], [row["is_self"] for row in snapshot["messages"]])
        action, params = client._action.call_args.args
        self.assertEqual("get_friend_msg_history", action)
        self.assertEqual(101, params["user_id"])
        self.assertEqual(0, params["message_id"])

    def test_group_history_marks_own_and_other_messages_from_account_id(self):
        client = self.make_client()
        client.ensure_listener = mock.Mock()
        client._connected = True
        client._config = mock.Mock(return_value={"account": "24799347"})
        client._action = mock.Mock(return_value={"messages": [
            {
                "message_type": "group", "message_id": 1, "group_id": 202,
                "user_id": 24799347, "time": 1,
                "message": [{"type": "text", "data": {"text": "自己发的"}}],
                "sender": {"nickname": "自己"},
            },
            {
                "message_type": "group", "message_id": 2, "group_id": 202,
                "user_id": 3211981700, "time": 2,
                "message": [{"type": "text", "data": {"text": "别人发的"}}],
                "sender": {"nickname": "群友"},
            },
        ]})

        snapshot = client.snapshot({"target_type": "group", "target_id": "202"})

        self.assertEqual("24799347", snapshot["self_id"])
        self.assertEqual([True, False], [row["is_self"] for row in snapshot["messages"]])

    def test_history_is_refreshed_once_per_websocket_generation(self):
        client = self.make_client()
        client.ensure_listener = mock.Mock()
        client._connected = True
        client._connection_generation = 1
        client._config = mock.Mock(return_value={"account": "999"})
        first = {
            "message_type": "private", "message_id": 1, "user_id": 101,
            "time": 1, "message": [{"type": "text", "data": {"text": "基线"}}],
            "sender": {"nickname": "好友"},
        }
        missed = {
            "message_type": "private", "message_id": 2, "user_id": 101,
            "time": 2, "message": [{"type": "text", "data": {"text": "断线期间"}}],
            "sender": {"nickname": "好友"},
        }
        client._action = mock.Mock(side_effect=[{"messages": [first]}, {"messages": [first, missed]}])

        initial = client.snapshot({"target_type": "private", "target_id": "101"})
        unchanged = client.snapshot({"target_type": "private", "target_id": "101"})
        client._connection_generation = 2
        reconnected = client.snapshot({"target_type": "private", "target_id": "101"})

        self.assertFalse(initial["history_resynced"])
        self.assertFalse(unchanged["history_resynced"])
        self.assertTrue(reconnected["history_resynced"])
        self.assertEqual(2, client._action.call_count)

    def test_friend_and_group_lists_are_normalized(self):
        client = self.make_client()
        client._action = mock.Mock(side_effect=[
            [{"user_id": 101, "remark": "备注", "nickname": "昵称"}],
            [{"group_id": 202, "group_name": "测试群", "member_count": 8}],
        ])

        friends = client.list_targets("private")
        groups = client.list_targets("group")

        self.assertEqual({"id": "101", "name": "备注", "nickname": "昵称", "type": "private"}, friends[0])
        self.assertEqual("202", groups[0]["id"])
        self.assertEqual("测试群", groups[0]["name"])

    def test_group_send_builds_validated_reply_at_and_text_segments(self):
        client = self.make_client()
        client._action = mock.Mock(return_value={"message_id": 88})

        result = client.send("group", "202", "我觉得可以", reply_to="-11", mention="303")

        action, params = client._action.call_args.args
        self.assertEqual("send_group_msg", action)
        self.assertEqual([
            {"type": "reply", "data": {"id": "-11"}},
            {"type": "at", "data": {"qq": "303"}},
            {"type": "text", "data": {"text": " "}},
            {"type": "text", "data": {"text": "我觉得可以"}},
        ], params["message"])
        self.assertTrue(result["ok"])

    def test_http_action_uses_bearer_auth_without_returning_the_token(self):
        client = self.make_client()
        token = "test-secret-token"
        client._config = mock.Mock(return_value={
            "http_url": "http://127.0.0.1:3000/",
            "http_token": token,
        })
        captured = []

        def open_request(request, timeout):
            captured.append(request)
            payload = json.dumps({"status": "ok", "retcode": 0, "data": {"online": True}}).encode()
            return FakeResponse(payload)

        with mock.patch.object(snowluma.urllib.request, "urlopen", side_effect=open_request):
            result = client._action("get_status")

        self.assertEqual(f"Bearer {token}", captured[0].get_header("Authorization"))
        self.assertNotIn(token, json.dumps(result))

    def test_handshake_reader_preserves_a_frame_from_the_same_packet(self):
        ws = snowluma._WebSocket.__new__(snowluma._WebSocket)
        ws._rx_buffer = bytearray()
        ws.sock = FakeSocket([
            b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\n\r\n\x81\x02ok"
        ])

        headers = ws._read_headers()

        self.assertIn("101 Switching Protocols", headers)
        self.assertEqual("ok", ws.receive_text())


if __name__ == "__main__":
    unittest.main()
