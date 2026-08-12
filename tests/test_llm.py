from __future__ import annotations

import json
import unittest
from unittest import mock

from app.api import Api
from app import llm, prompt


def response(content="ok", *, reasoning=None):
    message = {"role": "assistant", "content": content}
    if reasoning is not None:
        message["reasoning_content"] = reasoning
    return {
        "id": "chatcmpl-test",
        "model": "test-model",
        "choices": [{"index": 0, "message": message, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 12, "completion_tokens": 5, "total_tokens": 17},
    }


class LLMTraceTests(unittest.TestCase):
    def settings(self, provider="deepseek"):
        return {
            "api_key": "secret-key-never-in-trace",
            "provider": provider,
            "base_url": "https://example.test/v1",
            "chat_model": "test-model",
        }

    def test_enabled_thinking_returns_full_safe_trace_and_visible_reasoning(self):
        with mock.patch("app.llm._post_json", return_value=response("answer", reasoning="可见理由")) as post:
            trace = llm.chat(
                self.settings(), [{"role": "user", "content": "hello"}],
                thinking="enabled", return_trace=True,
            )

        payload = post.call_args.args[1]
        self.assertEqual({"type": "enabled"}, payload["thinking"])
        self.assertEqual("answer", trace["content"])
        self.assertEqual("可见理由", trace["reasoning"])
        self.assertTrue(trace["thinking"]["requested"])
        self.assertTrue(trace["thinking"]["applied"])
        self.assertTrue(trace["thinking"]["visible_reasoning"])
        self.assertEqual("hello", trace["request"]["payload"]["messages"][0]["content"])
        self.assertNotIn("secret-key-never-in-trace", repr(trace))
        with mock.patch("app.llm._post_json", return_value=response("plain")):
            self.assertEqual("plain", llm.chat(self.settings(), [], return_trace=False))

    def test_openai_provider_uses_reasoning_effort(self):
        with mock.patch("app.llm._post_json", return_value=response("answer")) as post:
            trace = llm.chat(self.settings("openai"), [], thinking="enabled", return_trace=True)

        payload = post.call_args.args[1]
        self.assertEqual("high", payload["reasoning_effort"])
        self.assertNotIn("thinking", payload)
        self.assertTrue(trace["thinking"]["applied"])

    def test_optional_sampling_penalties_are_sent_and_can_be_downgraded(self):
        with mock.patch("app.llm._post_json", return_value=response("answer")) as post:
            llm.chat(self.settings(), [], frequency_penalty=0.5, presence_penalty=0.2)
        payload = post.call_args.args[1]
        self.assertEqual(0.5, payload["frequency_penalty"])
        self.assertEqual(0.2, payload["presence_penalty"])

        with mock.patch("app.llm._post_json", side_effect=[
            llm.LLMError("HTTP 400: unknown field frequency_penalty"), response("answer")
        ]) as post:
            trace = llm.chat(self.settings(), [], frequency_penalty=0.5, return_trace=True)
        self.assertEqual(2, post.call_count)
        self.assertNotIn("frequency_penalty", post.call_args.args[1])
        self.assertTrue(any("frequency_penalty" in warning for warning in trace["warnings"]))

    def test_unsupported_thinking_parameter_is_removed_and_recorded(self):
        with mock.patch("app.llm._post_json", side_effect=[
            llm.LLMError("HTTP 400: unknown field thinking"), response("answer")
        ]) as post:
            trace = llm.chat(self.settings(), [], thinking="enabled", return_trace=True)

        self.assertEqual(2, post.call_count)
        self.assertTrue(trace["warnings"])
        self.assertIn("thinking", trace["warnings"][0])
        self.assertFalse(trace["thinking"]["applied"])

    def test_malformed_response_preserves_trace_on_error(self):
        with mock.patch("app.llm._post_json", return_value={"unexpected": True}):
            with self.assertRaises(llm.LLMError) as caught:
                llm.chat(self.settings(), [], return_trace=True)

        self.assertIsNotNone(caught.exception.trace)
        self.assertEqual({"unexpected": True}, caught.exception.trace["response"])

    def test_reply_parser_keeps_a_bounded_auditable_summary(self):
        parsed = prompt.parse_reply_output(
            '{"reasoning_summary":["依据当前消息","选择简洁语气"],'
            '"candidates":[{"text":"好","explanation":"直接回应"}]}'
        )
        self.assertEqual(["依据当前消息", "选择简洁语气"], parsed["reasoning_summary"])
        self.assertEqual("好", parsed["candidates"][0]["text"])

    def test_reply_api_passes_thinking_switch_and_returns_trace(self):
        api = Api.__new__(Api)
        connection = mock.Mock()
        api._conn = lambda: connection
        trace = {
            "content": '{"candidates":[{"text":"好","risk_level":"low"}]}',
            "response": response("unused"),
            "request": {"payload": {"messages": []}},
            "thinking": {"requested": True, "applied": True},
            "duration_ms": 12,
        }
        with mock.patch("app.api.config.load_settings", return_value={"api_key": "key"}), \
                mock.patch("app.api.prompt.build_reply_prompt", return_value={
                    "system": "system", "user": "user",
                    "meta": {"peer_name": "对方", "memories": [], "episodes": []},
                }) as build, \
                mock.patch("app.llm.chat", return_value=trace) as chat:
            status, _headers, body = api.reply_generate({
                "conversation_id": 1, "incoming": "你好", "deep_thinking": True,
            })

        payload = json.loads(body.decode("utf-8"))
        self.assertEqual(200, status)
        self.assertTrue(payload["trace"]["thinking"]["requested"])
        self.assertTrue(build.call_args.kwargs["reasoning_summary"])
        self.assertEqual("enabled", chat.call_args.kwargs["thinking"])
        self.assertTrue(chat.call_args.kwargs["return_trace"])


if __name__ == "__main__":
    unittest.main()
