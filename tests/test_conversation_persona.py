from __future__ import annotations

import json
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from app import conversation_persona, db


def ts(year: int, month: int = 1, day: int = 1) -> int:
    return int(datetime(year, month, day, 12, 0).timestamp() * 1000)


class ConversationPersonaTests(unittest.TestCase):
    def setUp(self):
        self.conn = db.init_db(":memory:")
        self.conn.execute(
            """INSERT INTO conversations
               (id, external_key, type, title, message_count, created_at, updated_at)
               VALUES (1, 'test', 'private', '秘密联系人', 0, ?, ?)""",
            (db.now_str(), db.now_str()),
        )
        self.conn.execute(
            "INSERT INTO people (id, kind, canonical_name) VALUES ('peer', 'peer', '小秘密')"
        )
        self.conn.execute(
            """INSERT INTO conversation_members
               (conversation_id, person_id, display_name, message_count)
               VALUES (1, 'peer', '小秘密', 1)"""
        )

    def tearDown(self):
        self.conn.close()

    def add_messages(self, count: int, *, year: int = 2025, start_id: int = 1,
                     text: str = "共同主题"):
        for offset in range(count):
            message_id = start_id + offset
            stamp = ts(year) + offset * 1000
            content = f"{text} {message_id}"
            self.conn.execute(
                """INSERT INTO messages
                   (id, external_message_id, conversation_id, sender_person_id, is_self,
                    message_kind, ts_ms, local_date, plain_text, display_text, semantic_text, search_text)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                (message_id, f"m-{message_id}", 1, "peer", int(offset % 2 == 1),
                 "user_message", stamp, f"{year}-01-01", content, content, content, content),
            )
        self.conn.commit()

    def fake_complete(self, system, user, max_tokens=0):
        if "聊天行为分析器" in system:
            return {
                "label": "项目开发状态",
                "summary": "和秘密联系人小秘密讨论开发时简洁直接",
                "activation_signals": ["出现项目和实现问题"],
                "voice_rules": ["先给结论"],
                "interaction_rules": ["明确下一步"],
                "avoid": ["不寒暄"],
                "search_terms": ["项目", "开发"],
                "confidence": 0.9,
            }
        return {
            "summary": "在这个聊天中偏向务实协作",
            "relationship_posture": ["合作"],
            "voice_rules": ["简洁"],
            "state_routing_rules": ["项目出现时进入开发状态"],
            "boundaries": ["不代替用户承诺"],
            "confidence": 0.8,
        }

    def test_segment_plan_covers_up_to_1000_and_samples_larger_histories(self):
        complete = conversation_persona.plan_state_segments([{"id": i} for i in range(1000)])
        sampled = conversation_persona.plan_state_segments([{"id": i} for i in range(1001)])

        self.assertEqual(10, len(complete["segments"]))
        self.assertEqual(1000, complete["covered_count"])
        self.assertEqual("complete", complete["sampling"])
        self.assertEqual(10, len(sampled["segments"]))
        self.assertTrue(all(len(segment) <= 100 for segment in sampled["segments"]))
        self.assertEqual("evenly_distributed_windows", sampled["sampling"])
        self.assertEqual(0, sampled["segments"][0][0]["id"])
        self.assertEqual(1000, sampled["segments"][-1][-1]["id"])

    def test_api_concurrency_is_clamped_to_explicit_1_to_1000_range(self):
        self.assertEqual(1, conversation_persona.clamp_api_concurrency(0))
        self.assertEqual(37, conversation_persona.clamp_api_concurrency("37"))
        self.assertEqual(1000, conversation_persona.clamp_api_concurrency(2000))
        self.assertEqual(4, conversation_persona.clamp_api_concurrency("invalid", 4))

    def test_state_distillation_uses_shared_concurrent_request_pool(self):
        self.add_messages(300)
        lock = threading.Lock()
        active = 0
        maximum = 0

        def concurrent_complete(system, user, max_tokens=0):
            nonlocal active, maximum
            if "聊天行为分析器" not in system:
                return self.fake_complete(system, user, max_tokens)
            with lock:
                active += 1
                maximum = max(maximum, active)
            time.sleep(0.03)
            with lock:
                active -= 1
            return self.fake_complete(system, user, max_tokens)

        with tempfile.TemporaryDirectory() as temp, ThreadPoolExecutor(max_workers=2) as executor:
            service = conversation_persona.ConversationPersonaService(
                self.conn, {"chat_model": "fake"}, completer=concurrent_complete,
                root=Path(temp), request_executor=executor,
            )
            result = service.distill(1, "2025")

        self.assertEqual(3, result["segment_count"])
        self.assertEqual(2, maximum)

    def test_period_filter_uses_only_messages_in_selected_year(self):
        self.add_messages(2, year=2024, start_id=1, text="旧时期")
        self.add_messages(3, year=2025, start_id=10, text="新时期")

        rows = conversation_persona.messages_for_period(self.conn, 1, "2025")

        self.assertEqual(3, len(rows))
        self.assertTrue(all("新时期" in row["display_text"] for row in rows))

    def test_distillation_persists_conversation_and_state_markdown_without_names(self):
        self.add_messages(130)
        with tempfile.TemporaryDirectory() as temp:
            service = conversation_persona.ConversationPersonaService(
                self.conn, {"chat_model": "fake"}, completer=self.fake_complete, root=Path(temp)
            )
            result = service.distill(1, "2025")

            self.assertEqual(2, result["segment_count"])
            parent = self.conn.execute("SELECT * FROM conversation_personas").fetchone()
            states = self.conn.execute("SELECT * FROM state_personas ORDER BY segment_index").fetchall()
            self.assertEqual(130, parent["source_message_count"])
            self.assertEqual(2, len(states))
            markdown = Path(states[0]["markdown_path"]).read_text(encoding="utf-8")
            self.assertNotIn("秘密联系人", markdown)
            self.assertNotIn("小秘密", markdown)
            self.assertTrue("[NAME]" in markdown or "[已隐去]" in markdown)
            manifest = json.loads(Path(temp, "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(1.0, manifest["coverage"])

    def test_state_selection_and_retrieval_keep_separate_70_30_scopes(self):
        self.add_messages(150)
        with tempfile.TemporaryDirectory() as temp:
            service = conversation_persona.ConversationPersonaService(
                self.conn, {"chat_model": "fake"}, completer=self.fake_complete, root=Path(temp)
            )
            service.distill(1, "2025")
            bundle = conversation_persona.load_bundle(self.conn, 1, "2025")
            first_state = bundle["states"][0]

            selected = conversation_persona.select_state(
                self.conn, {}, 1, "2025", [{"speaker": "other", "content": "继续项目"}],
                completer=lambda _system, _user: {"state_id": first_state["id"]},
            )
            found = conversation_persona.hierarchical_retrieve(
                self.conn,
                {"embedding_mode": "off", "hierarchical_state_results": 5,
                 "hierarchical_period_results": 5},
                1, "2025", selected, "共同主题",
            )

            self.assertEqual(first_state["id"], selected["id"])
            self.assertEqual(5, len(found["state"]))
            self.assertEqual(5, len(found["conversation_period"]))
            self.assertTrue(all(item["scope"] == "state" and item["score"] <= 0.7
                                for item in found["state"]))
            self.assertTrue(all(item["scope"] == "conversation_period" and item["score"] <= 0.3
                                for item in found["conversation_period"]))

    def test_persona_detail_returns_period_conversation_states_manifest_and_profiles(self):
        self.add_messages(130)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp, "conversation-personas")
            persona_root = Path(temp, "persona")
            persona_root.mkdir(parents=True)
            persona_root.joinpath("profile.json").write_text(json.dumps({
                "period_personas": [{
                    "period": "2025",
                    "label": "开发时期",
                    "voice_rules": ["先说结论"],
                    "confidence": 0.9,
                }]
            }, ensure_ascii=False), encoding="utf-8")
            service = conversation_persona.ConversationPersonaService(
                self.conn, {"chat_model": "fake"}, completer=self.fake_complete, root=root
            )
            service.distill(1, "2025")
            persona_id = self.conn.execute("SELECT id FROM conversation_personas").fetchone()["id"]

            detail = conversation_persona.persona_detail(
                self.conn, persona_id, root=root, persona_root=persona_root
            )

            self.assertEqual("秘密联系人", detail["conversation"]["title"])
            self.assertIn("开发时期", detail["period_persona"]["markdown"])
            self.assertEqual("开发时期", detail["period_persona"]["profile"]["label"])
            self.assertIn("聊天子人格", detail["conversation_persona"]["markdown"])
            self.assertEqual(2, len(detail["states"]))
            self.assertTrue(all(state["markdown"] for state in detail["states"]))
            self.assertEqual(130, detail["manifest"]["source_message_count"])
            self.assertEqual(100, detail["states"][0]["source_message_count"])

    def test_current_period_detail_uses_global_persona_markdown(self):
        self.add_messages(2)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp, "conversation-personas")
            persona_root = Path(temp, "persona")
            persona_root.mkdir(parents=True)
            persona_root.joinpath("llm_persona.md").write_text(
                "# 当前总人格\n\n这是完整总人格。", encoding="utf-8"
            )
            persona_root.joinpath("profile.json").write_text(
                json.dumps({"summary": "结构化总人格"}, ensure_ascii=False), encoding="utf-8"
            )
            service = conversation_persona.ConversationPersonaService(
                self.conn, {"chat_model": "fake"}, completer=self.fake_complete, root=root
            )
            service.distill(1, "current")
            persona_id = self.conn.execute("SELECT id FROM conversation_personas").fetchone()["id"]

            detail = conversation_persona.persona_detail(
                self.conn, persona_id, root=root, persona_root=persona_root
            )

            self.assertEqual("llm_persona.md", detail["period_persona"]["source"])
            self.assertIn("这是完整总人格", detail["period_persona"]["markdown"])
            self.assertEqual("结构化总人格", detail["period_persona"]["profile"]["summary"])

    def test_persona_detail_rejects_outside_paths_and_tolerates_malformed_json(self):
        self.add_messages(2)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp, "conversation-personas")
            outside = Path(temp, "outside.md")
            outside.write_text("不应读取", encoding="utf-8")
            service = conversation_persona.ConversationPersonaService(
                self.conn, {"chat_model": "fake"}, completer=self.fake_complete, root=root
            )
            service.distill(1, "2025")
            parent = self.conn.execute("SELECT * FROM conversation_personas").fetchone()
            Path(parent["markdown_path"]).parent.joinpath("manifest.json").write_text(
                "{broken", encoding="utf-8"
            )
            self.conn.execute(
                "UPDATE conversation_personas SET profile_json=? WHERE id=?", ("{broken", parent["id"])
            )
            self.conn.execute(
                "UPDATE state_personas SET profile_json=?, markdown_path=? WHERE conversation_persona_id=?",
                ("{broken", str(outside), parent["id"]),
            )
            self.conn.commit()

            detail = conversation_persona.persona_detail(self.conn, parent["id"], root=root)

            self.assertEqual({}, detail["conversation_persona"]["profile"])
            self.assertEqual({}, detail["manifest"])
            self.assertEqual({}, detail["states"][0]["profile"])
            self.assertEqual("", detail["states"][0]["markdown"])
            self.assertIsNone(conversation_persona.persona_detail(self.conn, 999999, root=root))


if __name__ == "__main__":
    unittest.main()
