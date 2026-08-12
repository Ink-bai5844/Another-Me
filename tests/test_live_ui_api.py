from __future__ import annotations

import json
import unittest
from unittest import mock

from app import config, conversation_persona
from app.api import Api


class _Connection:
    def __init__(self):
        self.closed = False

    def close(self):
        self.closed = True


class LiveUiApiTests(unittest.TestCase):
    def test_settings_accept_ten_minute_auto_send_limit(self):
        api = Api()
        with (
            mock.patch.object(config, "load_settings", return_value=dict(config.DEFAULT_SETTINGS)),
            mock.patch.object(config, "save_settings", side_effect=lambda settings: settings),
        ):
            status, _, body = api.handle(
                "POST",
                "/api/settings",
                {},
                json.dumps({"max_auto_sends_per_10_minutes": 5000}).encode("utf-8"),
            )

        result = json.loads(body.decode("utf-8"))
        self.assertEqual(200, status)
        self.assertEqual(1000, result["settings"]["max_auto_sends_per_10_minutes"])

    def test_hierarchical_retrieval_route_returns_runtime_and_separate_scopes(self):
        api = Api()
        conn = _Connection()
        runtime = {
            "conversation": {"id": 4, "period": "2026", "summary": "聊天子人格"},
            "state": {"id": 9, "label": "项目开发", "segment_index": 2},
        }
        references = {
            "state": [{"kind": "message", "id": 1, "text": "状态命中", "score": 0.7}],
            "conversation_period": [{"kind": "memory", "id": 2, "text": "时期命中", "score": 0.3}],
            "combined": [],
        }
        with (
            mock.patch.object(api, "_conn", return_value=conn),
            mock.patch.object(conversation_persona, "runtime_personas", return_value=runtime),
            mock.patch.object(conversation_persona, "hierarchical_retrieve", return_value=references),
            mock.patch.object(conversation_persona, "sanitize_references", return_value=references),
        ):
            status, headers, body = api.handle(
                "POST",
                "/api/retrieval/hierarchical",
                {},
                json.dumps({
                    "conversation_id": 4,
                    "period": "2026",
                    "query": "怎么继续项目",
                    "live_context": [{"speaker": "other", "content": "继续吗"}],
                }, ensure_ascii=False).encode("utf-8"),
            )

        result = json.loads(body.decode("utf-8"))
        self.assertEqual(200, status)
        self.assertEqual("application/json; charset=utf-8", headers["Content-Type"])
        self.assertEqual("项目开发", result["state"]["label"])
        self.assertEqual(1, len(result["references"]["state"]))
        self.assertEqual(1, len(result["references"]["conversation_period"]))
        self.assertTrue(conn.closed)

    def test_hierarchical_retrieval_rejects_missing_query_without_opening_db(self):
        api = Api()
        with mock.patch.object(api, "_conn") as connect:
            status, _, body = api.handle(
                "POST",
                "/api/retrieval/hierarchical",
                {},
                json.dumps({"conversation_id": 4}).encode("utf-8"),
            )
        result = json.loads(body.decode("utf-8"))
        self.assertEqual(400, status)
        self.assertIn("query", result["error"])
        connect.assert_not_called()


if __name__ == "__main__":
    unittest.main()
