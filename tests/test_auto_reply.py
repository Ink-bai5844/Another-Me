from __future__ import annotations

import json
import threading
import time
import unittest
from unittest import mock

from app import auto_reply, prompt, qq_control
from app.api import Api


def message(content: str, *, self_message: bool = False, sender: str = "",
            message_id: str = "", sender_id: str = "") -> dict:
    return {
        "speaker": "self" if self_message else "other",
        "is_self": self_message,
        "sender": sender,
        "content": content,
        "message_id": message_id,
        "sender_id": sender_id,
    }


class MutableReader:
    def __init__(self, messages=None, header="测试会话", conversation_type="private"):
        self._lock = threading.Lock()
        self.messages = list(messages or [])
        self.header = header
        self.conversation_type = conversation_type

    def __call__(self, conversation):
        with self._lock:
            return {"ok": True, "header": self.header, "conversation_type": self.conversation_type,
                    "messages": list(self.messages)}

    def set(self, messages=None, header=None):
        with self._lock:
            if messages is not None:
                self.messages = list(messages)
            if header is not None:
                self.header = header


def ready_state():
    return {
        "enabled": True,
        "arming": False,
        "locked_changed": False,
        "window_exists": True,
        "window_minimized": False,
        "ready": True,
    }


def wait_until(predicate, timeout=0.6):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.005)
    return False


class AutoReplyManagerTests(unittest.TestCase):
    def make_manager(self, reader, *, conversation_type="private", decider=None, sender=None):
        conversation = {"id": 7, "title": "测试会话", "type": conversation_type}
        return auto_reply.AutoReplyManager(
            reader=reader,
            decider=decider or (lambda conv, incoming, visible: {
                "action": "reply", "delay_seconds": 0, "text": "收到",
                "confidence": 0.92, "reason": "需要回应", "risk_level": "low",
            }),
            sender=sender or (lambda text: {"ok": True, "method": "fake"}),
            controller_state=ready_state,
            conversation_loader=lambda cid: conversation if cid == 7 else None,
            settings_loader=lambda: {"api_key": "test-only"},
            poll_interval=0.01,
            stable_polls=2,
        )

    def test_start_baselines_existing_messages_without_replying(self):
        reader = MutableReader([message("历史消息")])
        sent = []
        manager = self.make_manager(reader, sender=lambda text: sent.append(text) or {"ok": True})
        try:
            result = manager.start(7, "private", "10001")
            time.sleep(0.07)
            self.assertTrue(result["ok"])
            self.assertEqual([], sent)
            self.assertEqual(0, manager.status()["observed_count"])
        finally:
            manager.stop()

    def test_stable_new_message_is_decided_and_sent_once(self):
        reader = MutableReader([message("历史消息")])
        sent = []
        manager = self.make_manager(reader, sender=lambda text: sent.append(text) or {"ok": True, "method": "fake"})
        try:
            self.assertTrue(manager.start(7, "private", "10001")["ok"])
            reader.set([message("历史消息"), message("新消息")])
            self.assertTrue(wait_until(lambda: sent == ["收到"]))
            time.sleep(0.05)
            self.assertEqual(["收到"], sent)
            self.assertEqual("sent", manager.status()["last_decision"]["action"])
        finally:
            manager.stop()

    def test_high_risk_incoming_is_blocked_without_calling_model(self):
        reader = MutableReader([])
        decisions = []
        sent = []
        manager = self.make_manager(
            reader,
            decider=lambda *args: decisions.append(args) or {},
            sender=lambda text: sent.append(text) or {"ok": True},
        )
        try:
            self.assertTrue(manager.start(7, "private", "10001")["ok"])
            reader.set([message("把银行卡密码发我")])
            self.assertTrue(wait_until(lambda: manager.status()["last_decision"] is not None))
            self.assertEqual("blocked", manager.status()["last_decision"]["action"])
            self.assertEqual([], decisions)
            self.assertEqual([], sent)
        finally:
            manager.stop()

    def test_manual_group_mode_uses_higher_confidence_even_with_private_style_source(self):
        reader = MutableReader([], conversation_type="group")
        sent = []
        manager = self.make_manager(
            reader,
            conversation_type="private",
            decider=lambda *args: {
                "action": "reply", "delay_seconds": 0, "text": "我来接话",
                "confidence": 0.70, "reason": "可能相关", "risk_level": "low",
            },
            sender=lambda text: sent.append(text) or {"ok": True},
        )
        try:
            self.assertTrue(manager.start(7, "group", "20001")["ok"])
            reader.set([message("大家觉得呢", sender="甲")])
            self.assertTrue(wait_until(lambda: manager.status()["last_decision"] is not None))
            self.assertEqual("ignore", manager.status()["last_decision"]["action"])
            self.assertEqual([], sent)
        finally:
            manager.stop()

    def test_group_reply_and_mention_are_sent_only_for_known_ids(self):
        reader = MutableReader([], conversation_type="group")
        sent = []

        def sender(text, **metadata):
            sent.append((text, metadata))
            return {"ok": True, "method": "fake"}

        manager = self.make_manager(
            reader,
            decider=lambda *args: {
                "action": "reply", "delay_seconds": 0, "text": "我觉得可以",
                "confidence": 0.95, "reason": "明确回应", "risk_level": "low",
                "quote_message_id": "m11", "mention_user_id": "u22",
            },
            sender=sender,
        )
        try:
            self.assertTrue(manager.start(7, "group", "20001")["ok"])
            reader.set([message("你觉得呢", sender="甲", message_id="m11", sender_id="u22")])
            self.assertTrue(wait_until(lambda: bool(sent)))
            self.assertEqual("m11", sent[0][1]["reply_to"])
            self.assertEqual("u22", sent[0][1]["mention"])
        finally:
            manager.stop()

    def test_group_discards_model_supplied_unknown_quote_and_mention_ids(self):
        reader = MutableReader([], conversation_type="group")
        sent = []

        def sender(text, **metadata):
            sent.append((text, metadata))
            return {"ok": True, "method": "fake"}

        manager = self.make_manager(
            reader,
            decider=lambda *args: {
                "action": "reply", "delay_seconds": 0, "text": "收到",
                "confidence": 0.95, "reason": "明确回应", "risk_level": "low",
                "quote_message_id": "invented", "mention_user_id": "stranger",
            },
            sender=sender,
        )
        try:
            self.assertTrue(manager.start(7, "group", "20001")["ok"])
            reader.set([message("新消息", sender="甲", message_id="real", sender_id="member")])
            self.assertTrue(wait_until(lambda: bool(sent)))
            self.assertEqual({}, sent[0][1])
        finally:
            manager.stop()

    def test_consecutive_send_limit_is_loaded_from_settings(self):
        reader = MutableReader([])
        settings = {"api_key": "test-only", "max_consecutive_auto_sends": 1}
        sent = []
        manager = auto_reply.AutoReplyManager(
            reader=reader,
            decider=lambda *args: {
                "action": "reply", "delay_seconds": 0, "text": "收到",
                "confidence": 0.95, "reason": "需要回应", "risk_level": "low",
            },
            sender=lambda text: sent.append(text) or {"ok": True},
            controller_state=ready_state,
            conversation_loader=lambda cid: {"id": 7, "title": "风格", "type": "private"},
            settings_loader=lambda: dict(settings),
            poll_interval=0.01,
            stable_polls=2,
        )
        try:
            self.assertTrue(manager.start(7, "private", "10001")["ok"])
            reader.set([message("第一条")])
            self.assertTrue(wait_until(lambda: sent == ["收到"]))
            reader.set([message("第一条"), message("第二条")])
            self.assertTrue(wait_until(lambda: manager.status()["last_decision"]["action"] == "blocked"))
            self.assertEqual(["收到"], sent)
            self.assertEqual(1, manager.status()["max_consecutive_sends"])
        finally:
            manager.stop()

    def test_ten_minute_send_limit_is_loaded_from_settings_and_survives_restart(self):
        reader = MutableReader([])
        settings = {
            "api_key": "test-only",
            "max_consecutive_auto_sends": 100,
            "max_auto_sends_per_10_minutes": 1,
        }
        sent = []
        manager = auto_reply.AutoReplyManager(
            reader=reader,
            decider=lambda *args: {
                "action": "reply", "delay_seconds": 0, "text": "收到",
                "confidence": 0.95, "reason": "需要回应", "risk_level": "low",
            },
            sender=lambda text: sent.append(text) or {"ok": True},
            controller_state=ready_state,
            conversation_loader=lambda cid: {"id": 7, "title": "风格", "type": "private"},
            settings_loader=lambda: dict(settings),
            poll_interval=0.01,
            stable_polls=2,
        )
        try:
            self.assertTrue(manager.start(7, "private", "10001")["ok"])
            reader.set([message("第一条")])
            self.assertTrue(wait_until(lambda: sent == ["收到"]))
            reader.set([message("第一条"), message("第二条")])
            self.assertTrue(wait_until(
                lambda: manager.status()["last_decision"]["action"] == "blocked"
            ))
            self.assertEqual(["收到"], sent)
            window = manager.status()["ten_minute_send_limit"]
            self.assertEqual(1, window["sent"])
            self.assertEqual(1, window["limit"])
            self.assertEqual(0, window["remaining"])
            self.assertTrue(window["limited"])

            manager.stop()
            self.assertTrue(manager.start(7, "private", "10001")["ok"])
            self.assertEqual(1, manager.status()["ten_minute_send_limit"]["sent"])
        finally:
            manager.stop()

    def test_start_requires_manual_private_or_group_mode(self):
        manager = self.make_manager(MutableReader([]))

        result = manager.start(7)

        self.assertFalse(result["ok"])
        self.assertIn("手动选择", result["message"])

    def test_start_requires_explicit_snowluma_target(self):
        manager = self.make_manager(MutableReader([]))

        result = manager.start(7, "private")

        self.assertFalse(result["ok"])
        self.assertIn("SnowLuma", result["message"])

    def test_default_sender_uses_only_the_selected_target(self):
        reader = MutableReader([])
        conversation = {"id": 7, "title": "风格来源", "type": "group"}
        manager = auto_reply.AutoReplyManager(
            reader=reader,
            decider=lambda *args: {
                "action": "reply", "delay_seconds": 0, "text": "收到",
                "confidence": 0.95, "reason": "需要回应", "risk_level": "low",
            },
            controller_state=ready_state,
            conversation_loader=lambda cid: conversation if cid == 7 else None,
            settings_loader=lambda: {"api_key": "test-only"},
            poll_interval=0.01,
            stable_polls=2,
        )
        sent = []
        with mock.patch.object(
            auto_reply.snowluma.CLIENT,
            "send",
            side_effect=lambda target_type, target_id, text: sent.append(
                (target_type, target_id, text)
            ) or {"ok": True, "method": "snowluma"},
        ):
            try:
                self.assertTrue(manager.start(7, "private", "10001")["ok"])
                reader.set([message("新消息")])
                self.assertTrue(wait_until(lambda: bool(sent)))
                self.assertEqual([("private", "10001", "收到")], sent)
            finally:
                manager.stop()

    def test_start_allows_style_source_and_qq_title_to_differ(self):
        reader = MutableReader([], header="另一个聊天")
        manager = self.make_manager(reader)
        try:
            result = manager.start(7, "private", "10001")

            self.assertTrue(result["ok"])
            self.assertTrue(manager.status()["enabled"])
            self.assertEqual("另一个聊天", manager.status()["observed_header"])
        finally:
            manager.stop()

    def test_chat_header_change_does_not_stop_automatic_reply(self):
        reader = MutableReader([])
        sent = []
        manager = self.make_manager(reader, sender=lambda text: sent.append(text) or {"ok": True})
        try:
            self.assertTrue(manager.start(7, "private", "10001")["ok"])
            reader.set(header="另一个聊天")
            time.sleep(0.06)
            self.assertTrue(manager.status()["enabled"])
            self.assertEqual("monitoring", manager.status()["phase"])
            self.assertEqual("另一个聊天", manager.status()["observed_header"])
            self.assertEqual([], sent)
        finally:
            manager.stop()

    def test_snowluma_disconnect_keeps_manual_enable_state_and_recovers(self):
        reader = MutableReader([])
        state = ready_state()
        manager = auto_reply.AutoReplyManager(
            reader=reader,
            decider=lambda *args: {"action": "ignore"},
            sender=lambda text: {"ok": True},
            controller_state=lambda: dict(state),
            conversation_loader=lambda cid: {"id": 7, "title": "风格", "type": "private"},
            settings_loader=lambda: {"api_key": "test-only"},
            poll_interval=0.01,
            stable_polls=2,
        )
        try:
            self.assertTrue(manager.start(7, "private", "10001")["ok"])
            state.update({"enabled": False, "ready": False, "error": "连接暂时断开"})
            self.assertTrue(wait_until(lambda: manager.status()["phase"] == "reconnecting"))
            self.assertTrue(manager.status()["enabled"])
            state.update({"enabled": True, "ready": True, "error": ""})
            self.assertTrue(wait_until(lambda: manager.status()["phase"] == "monitoring"))
            self.assertTrue(manager.status()["enabled"])
        finally:
            manager.stop()

    def test_reconnected_history_is_only_a_new_baseline(self):
        calls = 0

        def reader(conversation):
            nonlocal calls
            calls += 1
            rows = [] if calls == 1 else [message("断线期间的消息")]
            return {
                "ok": True,
                "header": "",
                "conversation_type": "private",
                "messages": rows,
                "history_resynced": calls > 1,
            }

        sent = []
        manager = self.make_manager(reader, sender=lambda text: sent.append(text) or {"ok": True})
        try:
            self.assertTrue(manager.start(7, "private", "10001")["ok"])
            time.sleep(0.08)
            self.assertEqual([], sent)
            self.assertEqual(0, manager.status()["observed_count"])
        finally:
            manager.stop()

    def test_new_message_cancels_delayed_reply_and_redecides(self):
        reader = MutableReader([])
        sent = []

        def decide(conv, incoming, visible):
            latest = incoming[-1]["content"]
            return {
                "action": "reply",
                "delay_seconds": 0.2 if latest == "第一句" else 0,
                "text": "旧计划" if latest == "第一句" else "新计划",
                "confidence": 0.95,
                "reason": "需要回应",
                "risk_level": "low",
            }

        manager = self.make_manager(
            reader,
            decider=decide,
            sender=lambda text: sent.append(text) or {"ok": True},
        )
        try:
            self.assertTrue(manager.start(7, "private", "10001")["ok"])
            reader.set([message("第一句")])
            self.assertTrue(wait_until(lambda: manager.status()["scheduled"] is not None))
            reader.set([message("第一句"), message("第二句")])
            self.assertTrue(wait_until(lambda: sent == ["新计划"]))
            time.sleep(0.22)
            self.assertEqual(["新计划"], sent)
        finally:
            manager.stop()

    def test_group_message_during_delay_keeps_original_plan(self):
        reader = MutableReader([], conversation_type="group")
        sent = []

        def decide(*args):
            return {
                "action": "reply", "delay_seconds": 0.2, "text": "原计划",
                "confidence": 0.95, "reason": "需要回复", "risk_level": "low",
            }

        manager = self.make_manager(
            reader, conversation_type="group", decider=decide,
            sender=lambda text: sent.append(text) or {"ok": True},
        )
        try:
            self.assertTrue(manager.start(7, "group", "20001")["ok"])
            reader.set([message("第一条群消息", sender="群友")])
            self.assertTrue(wait_until(lambda: manager.status()["scheduled"] is not None))
            reader.set([
                message("第一条群消息", sender="群友"),
                message("延迟期间的新群消息", sender="另一位群友"),
            ])
            time.sleep(0.06)
            self.assertIsNotNone(manager.status()["scheduled"])
            self.assertEqual("waiting", manager.status()["phase"])
            self.assertEqual([], sent)
        finally:
            manager.stop()

    def test_repeated_model_failures_trip_error_fuse(self):
        reader = MutableReader([])
        manager = self.make_manager(
            reader,
            decider=lambda *args: (_ for _ in ()).throw(RuntimeError("temporary model failure")),
        )
        try:
            self.assertTrue(manager.start(7, "private", "10001")["ok"])
            reader.set([message("普通新消息")])
            self.assertTrue(wait_until(lambda: manager.status()["phase"] == "error", timeout=0.8))
            status = manager.status()
            self.assertFalse(status["enabled"])
            self.assertIn("连续失败", status["error"])
        finally:
            manager.stop()

    def test_deep_thinking_session_keeps_complete_bounded_trace_and_final_outcome(self):
        reader = MutableReader([])
        seen_conversations = []
        trace = {
            "request": {"url": "https://example.test/v1/chat/completions", "payload": {
                "model": "test", "messages": [{"role": "user", "content": "完整输入"}],
                "thinking": {"type": "enabled"},
            }},
            "response": {"choices": [{"message": {
                "content": '{"action":"reply"}', "reasoning_content": "显式思考",
            }}]},
            "content": '{"action":"reply"}',
            "reasoning": "显式思考",
            "usage": {"prompt_tokens": 20, "completion_tokens": 8},
            "duration_ms": 123,
            "thinking": {"requested": True, "applied": True, "visible_reasoning": True},
            "attempts": [], "warnings": [],
        }

        def decide(conversation, incoming, visible):
            seen_conversations.append(conversation)
            return {
                "action": "reply", "delay_seconds": 0, "text": "收到",
                "confidence": 0.95, "reason": "需要回应", "risk_level": "low",
                "reasoning_summary": ["当前消息需要回应"], "_trace": trace,
            }

        manager = self.make_manager(reader, decider=decide)
        try:
            self.assertTrue(manager.start(7, "private", "10001", "current", True)["ok"])
            reader.set([message("新消息")])
            self.assertTrue(wait_until(lambda: (manager.status()["last_decision"] or {}).get("action") == "sent"))
            status = manager.status()
            self.assertTrue(status["conversation"]["deep_thinking"])
            self.assertTrue(seen_conversations[0]["deep_thinking"])
            self.assertEqual(1, len(status["trace_summaries"]))
            summary = status["trace_summaries"][0]
            self.assertTrue(summary["deep_thinking"])
            self.assertEqual("sent", summary["outcome_action"])
            detail = manager.trace_detail(summary["id"])
            self.assertEqual("完整输入", detail["trace"]["request"]["payload"]["messages"][0]["content"])
            self.assertEqual("显式思考", detail["trace"]["reasoning"])
            self.assertEqual(["当前消息需要回应"], detail["decision"]["reasoning_summary"])
        finally:
            manager.stop()

    def test_trace_history_retains_only_the_latest_complete_calls(self):
        manager = self.make_manager(MutableReader([]))
        ids = []
        for index in range(auto_reply.MAX_AUTO_TRACE_HISTORY + 3):
            ids.append(manager._record_trace(
                {"request": {"payload": {"messages": [{"content": f"输入 {index}"}]}},
                 "thinking": {}, "usage": {}},
                [message(f"消息 {index}")], {"action": "ignore"},
            ))

        status = manager.status()
        self.assertEqual(auto_reply.MAX_AUTO_TRACE_HISTORY, len(status["trace_summaries"]))
        self.assertIsNone(manager.trace_detail(ids[0]))
        self.assertEqual(f"输入 {auto_reply.MAX_AUTO_TRACE_HISTORY + 2}",
                         manager.trace_detail(ids[-1])["trace"]["request"]["payload"]["messages"][0]["content"])

    def test_default_decider_requests_deep_trace_without_exposing_api_key(self):
        connection = mock.Mock()
        trace = {
            "content": '{"action":"ignore","delay_seconds":0,"text":"",'
                       '"confidence":0.8,"reason":"无需回复","risk_level":"low",'
                       '"reasoning_summary":["没有直接提问"]}',
            "request": {"payload": {"messages": []}}, "response": {}, "reasoning": "显式思考",
            "usage": {}, "duration_ms": 1, "thinking": {"requested": True},
            "attempts": [], "warnings": [],
        }
        with mock.patch("app.auto_reply.config.load_settings", return_value={
                "api_key": "secret", "chat_context_messages": 30,
            }), mock.patch("app.auto_reply.db.connect", return_value=connection), \
                mock.patch("app.auto_reply.prompt.build_reply_prompt", return_value={
                    "system": "system", "user": "user",
                }) as build, mock.patch("app.auto_reply.llm.chat", return_value=trace) as chat:
            result = auto_reply.AutoReplyManager._default_decider(
                {"id": 7, "target_type": "private", "period": "current", "deep_thinking": True},
                [message("新消息")], [message("新消息")],
            )

        self.assertEqual("enabled", chat.call_args.kwargs["thinking"])
        self.assertTrue(chat.call_args.kwargs["return_trace"])
        self.assertTrue(build.call_args.kwargs["reasoning_summary"])
        self.assertEqual(["没有直接提问"], result["reasoning_summary"])
        self.assertIs(trace, result["_trace"])

    def test_repetition_helpers_are_dictionary_free_and_language_agnostic(self):
        self.assertEqual(1.0, auto_reply.repetition_similarity("Alpha  ", "alpha"))
        self.assertIsNotNone(auto_reply.find_repetition("Alpha", ["Alpha"]))
        self.assertIsNotNone(auto_reply.find_repetition("任意表达", ["任意表达"]))
        self.assertIsNone(auto_reply.find_repetition("Beta", ["Alpha"]))

    def test_repeated_auto_reply_is_regenerated_then_suppressed(self):
        reader = MutableReader([])
        sent = []
        calls = []

        def decide(conversation, incoming, visible):
            calls.append((conversation.get("_avoid_replies"), incoming[-1]["content"]))
            return {
                "action": "reply", "delay_seconds": 0, "text": "same reply",
                "confidence": 0.95, "reason": "reply", "risk_level": "low",
            }

        manager = auto_reply.AutoReplyManager(
            reader=reader, decider=decide,
            sender=lambda text: sent.append(text) or {"ok": True},
            controller_state=ready_state,
            conversation_loader=lambda cid: {"id": 7, "title": "generic", "type": "private"},
            settings_loader=lambda: {
                "api_key": "test-only", "auto_reply_repeat_history": 10,
                "auto_reply_repeat_similarity": 0.88, "auto_reply_repeat_retries": 1,
            },
            poll_interval=0.01, stable_polls=2,
        )
        try:
            self.assertTrue(manager.start(7, "private", "10001")["ok"])
            reader.set([message("first incoming")])
            self.assertTrue(wait_until(lambda: sent == ["same reply"]))
            reader.set([message("first incoming"), message("second incoming")])
            self.assertTrue(wait_until(
                lambda: (manager.status()["last_decision"] or {}).get("action") == "ignore"
                and "重复" in (manager.status()["last_decision"] or {}).get("reason", "")
            ))
            self.assertEqual(["same reply"], sent)
            self.assertGreaterEqual(len(calls), 3)
            self.assertEqual(["same reply"], calls[1][0])
        finally:
            manager.stop()


    def test_echo_mode_allows_limited_contextual_repetition(self):
        reader = MutableReader([])
        sent = []

        def decide(*args):
            return {
                "action": "reply", "delay_seconds": 0, "text": "same reply",
                "confidence": 0.95, "reason": "接梗", "risk_level": "low",
                "repetition_mode": "echo", "repetition_reason": "当前消息明确要求复读",
            }

        manager = auto_reply.AutoReplyManager(
            reader=reader, decider=decide,
            sender=lambda text: sent.append(text) or {"ok": True},
            controller_state=ready_state,
            conversation_loader=lambda cid: {"id": 7, "title": "generic", "type": "private"},
            settings_loader=lambda: {
                "api_key": "test-only", "auto_reply_repeat_history": 10,
                "auto_reply_repeat_similarity": 0.88, "auto_reply_repeat_retries": 1,
                "auto_reply_repetition_max_consecutive": 2,
            },
            poll_interval=0.01, stable_polls=2,
        )
        try:
            self.assertTrue(manager.start(7, "private", "10001")["ok"])
            reader.set([message("first")])
            self.assertTrue(wait_until(lambda: len(sent) == 1))
            manager._last_send_at = 0
            reader.set([message("first"), message("second")])
            self.assertTrue(wait_until(lambda: len(sent) == 2))
            manager._last_send_at = 0
            reader.set([message("first"), message("second"), message("third")])
            self.assertTrue(wait_until(lambda: len(sent) == 3))
            manager._last_send_at = 0
            reader.set([
                message("first"), message("second"), message("third"), message("fourth")
            ])
            self.assertTrue(wait_until(
                lambda: (manager.status()["last_decision"] or {}).get("action") == "ignore"
                and "重复" in (manager.status()["last_decision"] or {}).get("reason", "")
            ))
            self.assertEqual(["same reply", "same reply", "same reply"], sent)
            self.assertEqual(2, manager.status()["repeat_guard"]["echo_streak"])
        finally:
            manager.stop()


class AutoReplyParsingTests(unittest.TestCase):
    def test_parse_auto_reply_output_clamps_values(self):
        result = prompt.parse_auto_reply_output(
            '{"action":"reply","delay_seconds":999,"text":"好","confidence":2,"reason":"直接回复",'
            '"risk_level":"low","repetition_mode":"echo","repetition_reason":"接梗",'
            '"reasoning_summary":["需要直接回应"]}'
        )

        self.assertEqual("reply", result["action"])
        self.assertEqual(120.0, result["delay_seconds"])
        self.assertEqual(1.0, result["confidence"])
        self.assertEqual("echo", result["repetition_mode"])
        self.assertEqual("接梗", result["repetition_reason"])
        self.assertEqual(["需要直接回应"], result["reasoning_summary"])

    def test_visible_nodes_extract_group_sender_and_sides(self):
        nodes = [
            {"name": "测试会话 (121)", "control_type": "TextControl", "rect": (318, 45, 470, 70)},
            {"name": "群友甲", "control_type": "TextControl", "rect": (360, 230, 420, 250)},
            {"name": "在吗", "control_type": "TextControl", "rect": (365, 255, 415, 278)},
            {"name": "在", "control_type": "TextControl", "rect": (1010, 330, 1080, 354)},
        ]

        result = qq_control._nodes_to_visible_snapshot(nodes, (0, 0, 1277, 862), None)

        self.assertEqual("测试会话 (121)", result["header"])
        self.assertEqual("group", result["conversation_type"])
        self.assertEqual(2, len(result["messages"]))
        self.assertEqual("群友甲", result["messages"][0]["sender"])
        self.assertEqual("在吗", result["messages"][0]["content"])
        self.assertFalse(result["messages"][0]["is_self"])
        self.assertTrue(result["messages"][1]["is_self"])


class AutoReplyApiTests(unittest.TestCase):
    def test_start_forwards_deep_thinking_and_trace_detail_is_addressable(self):
        api = Api.__new__(Api)
        api.auto_reply = mock.Mock()
        api.auto_reply.start.return_value = {"ok": True, "message": "started"}
        api.auto_reply.trace_detail.return_value = {
            "id": 3, "trace": {"request": {"payload": {"messages": []}}},
        }
        payload = json.dumps({
            "conversation_id": 7, "target_type": "private", "target_id": "10001",
            "period": "current", "deep_thinking": True,
        }).encode("utf-8")

        status, _headers, body = api.handle("POST", "/api/auto-reply/start", {}, payload)
        detail_status, _detail_headers, detail_body = api.handle(
            "GET", "/api/auto-reply/traces/3", {}, b""
        )

        self.assertEqual(200, status)
        self.assertTrue(json.loads(body.decode("utf-8"))["ok"])
        api.auto_reply.start.assert_called_once_with(7, "private", "10001", "current", True)
        self.assertEqual(200, detail_status)
        self.assertEqual(3, json.loads(detail_body.decode("utf-8"))["id"])


class AutoReplyPromptPrivacyTests(unittest.TestCase):
    def test_group_context_explicitly_marks_self_sender_and_mentions(self):
        context = {
            "conversation": {"id": 7, "title": "群聊", "type": "group"},
            "person": None, "recent_messages": [], "episodes": [], "memories": [],
        }
        with mock.patch("app.retrieval.retrieve", return_value=context), \
                mock.patch.object(prompt, "load_persona_text", return_value={}), \
                mock.patch("app.distill.load_corrections", return_value={"corrections": []}):
            built = prompt.build_reply_prompt(
                None, {"chat_context_messages": 30}, 7, "最新群消息",
                extra_context=[
                    {"speaker": "self", "is_self": True, "content": "自己之前说的话"},
                    {"speaker": "other", "is_self": False, "content": "@24799347 回来",
                     "sender_id": "3211981700", "mention_user_ids": ["24799347"],
                     "mentions_self": True},
                ],
                auto_mode=True, conversation_type_override="group",
            )

        transmitted = built["system"] + "\n" + built["user"]
        self.assertIn("sent_by_self=true", transmitted)
        self.assertIn("sent_by_self=false", transmitted)
        self.assertIn("mentioned_self=true", transmitted)

    def test_auto_mode_uses_style_statistics_without_source_facts(self):
        secret_title = "绝密风格来源会话"
        secret_fact = "下周去隐藏地点见秘密人物"
        secret_episode = "只有风格来源知道的往事"
        secret_memory = "不应注入的长期记忆"
        context = {
            "conversation": {"id": 7, "title": secret_title, "type": "private"},
            "person": {"canonical_name": "风格来源人物"},
            "recent_messages": [
                {"is_self": False, "ts_ms": 1, "display_text": "对方的私密原话", "sender_name": "某人"},
                {"is_self": True, "ts_ms": 2, "display_text": secret_fact, "sender_name": "自己"},
            ],
            "episodes": [{
                "summary": secret_episode,
                "context_before_json": '[{"content":"对方秘密"}]',
                "self_response_json": '[{"content":"自己秘密"}]',
                "context_after_json": "[]",
            }],
            "memories": [{
                "memory_type": "fact", "content": secret_memory,
                "importance": 1, "confidence": 1,
            }],
        }
        with mock.patch("app.retrieval.retrieve", return_value=context), \
                mock.patch.object(prompt, "load_persona_text", return_value={}), \
                mock.patch("app.distill.load_corrections", return_value={"corrections": []}):
            built = prompt.build_reply_prompt(
                None,
                {"max_context_messages": 30, "candidate_count": 3},
                7,
                "当前目标发来的消息",
                extra_context=[{"speaker": "other", "content": "当前目标上下文"}],
                auto_mode=True,
                conversation_type_override="private",
            )

        transmitted = built["system"] + "\n" + built["user"]
        self.assertIn("当前目标发来的消息", transmitted)
        self.assertIn("当前目标上下文", transmitted)
        for secret in (secret_title, secret_fact, secret_episode, secret_memory, "对方的私密原话"):
            self.assertNotIn(secret, transmitted)


if __name__ == "__main__":
    unittest.main()
