"""全自动回复：在一个小接口后封装识别、决策、延迟、发送和安全状态机。"""
from __future__ import annotations

import copy
import hashlib
import re
import threading
import time
from collections import deque
from difflib import SequenceMatcher
from typing import Callable
import unicodedata

from . import config, db, llm, prompt, snowluma

MAX_AUTO_TRACE_HISTORY = 8
AUTO_SEND_WINDOW_SECONDS = 10 * 60


def _normalize_text(value: str | None) -> str:
    return re.sub(r"\s+", " ", (value or "")).strip()


def _normalize_repetition_text(value: str | None) -> str:
    """Normalize text for generic repetition checks without a language dictionary."""
    normalized = unicodedata.normalize("NFKC", str(value or ""))
    return re.sub(r"\s+", " ", normalized).strip().casefold()


def repetition_similarity(left: str | None, right: str | None) -> float:
    """Return a language-agnostic character similarity in the range 0..1."""
    a = _normalize_repetition_text(left)
    b = _normalize_repetition_text(right)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    return SequenceMatcher(None, a, b, autojunk=False).ratio()


def find_repetition(candidate: str | None, history: list[str] | tuple[str, ...],
                    threshold: float = 0.88) -> dict | None:
    """Find an exact or highly similar prior reply; no phrase list is involved."""
    candidate_norm = _normalize_repetition_text(candidate)
    if not candidate_norm:
        return None
    try:
        threshold = max(0.0, min(float(threshold), 1.0))
    except (TypeError, ValueError):
        threshold = 0.88
    for previous in reversed(list(history or [])):
        previous_norm = _normalize_repetition_text(previous)
        if not previous_norm:
            continue
        score = repetition_similarity(candidate, previous)
        if candidate_norm == previous_norm or score >= threshold:
            return {
                "matched_text": str(previous),
                "score": round(score, 4),
                "kind": "exact" if candidate_norm == previous_norm else "similar",
            }
    return None


def _message_key(message: dict) -> str:
    if message.get("fingerprint"):
        return str(message["fingerprint"])
    raw = "\x1f".join([
        "self" if message.get("is_self") else "other",
        _normalize_text(message.get("sender")),
        _normalize_text(message.get("content")),
    ])
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


def _coerce_messages(messages) -> list[dict]:
    out = []
    for item in messages or []:
        if not isinstance(item, dict):
            continue
        content = str(item.get("content") or "").strip()
        if not content:
            continue
        is_self = bool(item.get("is_self") or item.get("speaker") == "self")
        raw_mentions = item.get("mention_user_ids") or []
        if isinstance(raw_mentions, str):
            raw_mentions = [raw_mentions]
        elif not isinstance(raw_mentions, (list, tuple, set)):
            raw_mentions = []
        message = {
            "speaker": "self" if is_self else "other",
            "is_self": is_self,
            "sender": str(item.get("sender") or "").strip()[:80],
            "content": content[:4000],
            "message_id": str(item.get("message_id") or "").strip()[:80],
            "sender_id": str(item.get("sender_id") or item.get("user_id") or "").strip()[:80],
            "mention_user_ids": [
                str(value).strip()[:80] for value in raw_mentions
                if str(value).strip()
            ][:20],
            "mentions_self": bool(item.get("mentions_self")),
            "mentions_all": bool(item.get("mentions_all")),
        }
        message["fingerprint"] = str(item.get("fingerprint") or _message_key(message))
        out.append(message)
    return out


def _appended_messages(previous: list[dict], current: list[dict]) -> list[dict] | None:
    """返回可见序列尾部新增项；完全失去重叠时返回 None，调用者只重建基线。"""
    prev_keys = [_message_key(m) for m in previous]
    cur_keys = [_message_key(m) for m in current]
    if prev_keys == cur_keys:
        return []
    if not prev_keys:
        return list(current)
    max_overlap = min(len(prev_keys), len(cur_keys))
    for size in range(max_overlap, 0, -1):
        if prev_keys[-size:] == cur_keys[:size]:
            return list(current[size:])
    return None


class AutoReplyManager:
    """外部接口只有 start、stop、status；生产和测试 adapter 均从构造函数注入。"""

    def __init__(
        self,
        *,
        reader: Callable[[dict], dict] | None = None,
        decider: Callable[[dict, list[dict], list[dict]], dict] | None = None,
        sender: Callable[..., dict] | None = None,
        controller_state: Callable[[], dict] | None = None,
        conversation_loader: Callable[[int], dict | None] | None = None,
        settings_loader: Callable[[], dict] | None = None,
        poll_interval: float = 1.25,
        stable_polls: int = 2,
        max_consecutive_sends: int = 4,
        max_sends_per_10_minutes: int = 8,
    ):
        self._reader = reader or self._default_reader
        self._decider = decider or self._default_decider
        self._sender = sender or self._default_sender
        self._controller_state = controller_state or snowluma.CLIENT.automation_state
        self._conversation_loader = conversation_loader or self._load_conversation
        self._settings_loader = settings_loader or config.load_settings
        self._poll_interval = max(0.01, float(poll_interval))
        self._stable_polls = max(1, int(stable_polls))
        self._max_consecutive_sends = max(1, int(max_consecutive_sends))
        self._max_sends_per_10_minutes = max(1, int(max_sends_per_10_minutes))

        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._conversation: dict | None = None
        self._baseline: list[dict] = []
        self._observed_header = ""
        self._pending_signature: tuple | None = None
        self._pending_hits = 0
        self._scheduled: dict | None = None
        self._last_auto_text = ""
        self._auto_reply_history: deque[str] = deque()
        self._repetition_streak = 0
        self._last_send_at = 0.0
        self._send_times: deque[float] = deque()
        self._consecutive_sends = 0
        self._failure_count = 0
        self._failure_where = ""

        self.enabled = False
        self.phase = "idle"
        self.error: str | None = None
        self.started_at: float | None = None
        self.observed_count = 0
        self.last_decision: dict | None = None
        self.last_send: dict | None = None
        self.logs: list[dict] = []
        self._trace_seq = 0
        self._traces: list[dict] = []

    @staticmethod
    def _load_conversation(conversation_id: int) -> dict | None:
        conn = db.connect()
        try:
            row = conn.execute(
                "SELECT id, title, type FROM conversations WHERE id=?", (conversation_id,)
            ).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()

    @staticmethod
    def _default_reader(conversation: dict) -> dict:
        return snowluma.CLIENT.snapshot(conversation)

    def _default_sender(self, text: str, *, reply_to: str | None = None,
                        mention: str | None = None) -> dict:
        with self._lock:
            conversation = dict(self._conversation or {})
        args = (str(conversation.get("target_type") or ""),
                str(conversation.get("target_id") or ""), text)
        if reply_to or mention:
            return snowluma.CLIENT.send(*args, reply_to=reply_to, mention=mention)
        return snowluma.CLIENT.send(*args)

    @staticmethod
    def _default_decider(conversation: dict, incoming: list[dict], visible: list[dict]) -> dict:
        settings = config.load_settings()
        deep_thinking = bool(conversation.get("deep_thinking"))
        target_type = conversation.get("target_type") or "private"
        context_limit = max(1, min(int(settings.get(
            "chat_context_messages", settings.get("max_context_messages", 30)
        )), 200))
        incoming_lines = []
        for item in incoming:
            if target_type == "group":
                mention_note = (
                    " [明确@我]" if item.get("mentions_self") else
                    (" [@全体]" if item.get("mentions_all") else
                     (" [@了其他成员]" if item.get("mention_user_ids") else ""))
                )
                incoming_lines.append(
                    f"{(item.get('sender') or '对方')}{mention_note}：{item['content']}"
                )
            else:
                incoming_lines.append(item["content"])
        incoming_text = "\n".join(incoming_lines)
        live_context = []
        for item in visible[-context_limit:]:
            content = item["content"]
            if target_type == "group" and not item.get("is_self") and item.get("sender"):
                content = f"{item['sender']}：{content}"
            live_context.append({
                "speaker": "self" if item.get("is_self") else "other",
                "is_self": bool(item.get("is_self")),
                "content": content,
                "message_id": item.get("message_id") or "",
                "sender_id": item.get("sender_id") or "",
                "mention_user_ids": list(item.get("mention_user_ids") or []),
                "mentions_self": bool(item.get("mentions_self")),
                "mentions_all": bool(item.get("mentions_all")),
            })
        conn = db.connect()
        try:
            built = prompt.build_reply_prompt(
                conn,
                settings,
                int(conversation["id"]),
                incoming_text,
                period=str(conversation.get("period") or "current"),
                extra_context=live_context,
                auto_mode=True,
                conversation_type_override=target_type,
                reasoning_summary=deep_thinking,
                avoid_replies=conversation.get("_avoid_replies") or [],
            )
        finally:
            conn.close()
        messages = [
            {"role": "system", "content": built["system"]},
            {"role": "user", "content": built["user"]},
        ]
        repeat_settings = AutoReplyManager._repeat_settings_from(settings)
        trace = llm.chat(
            settings, messages,
            temperature=0.35,
            max_tokens=6000 if deep_thinking else 900,
            timeout=300 if deep_thinking else 180,
            json_mode=True,
            thinking="enabled" if deep_thinking else "disabled",
            return_trace=True,
            frequency_penalty=repeat_settings["frequency_penalty"],
            presence_penalty=repeat_settings["presence_penalty"],
        )
        if not isinstance(trace, dict) or "content" not in trace:
            trace = {
                "request": {"payload": {"messages": messages}}, "response": None,
                "content": str(trace or ""), "reasoning": None, "usage": None,
                "duration_ms": None, "attempts": [], "warnings": [],
                "thinking": {"requested": deep_thinking, "applied": False,
                              "visible_reasoning": False},
            }
        try:
            parsed = prompt.parse_auto_reply_output(trace["content"])
        except Exception as exc:
            setattr(exc, "trace", trace)
            raise
        return {**parsed, "_trace": trace}

    def _log(self, kind: str, message: str) -> None:
        with self._lock:
            self.logs.append({"kind": kind, "message": message, "time": time.strftime("%H:%M:%S")})
            if len(self.logs) > 120:
                self.logs = self.logs[-120:]

    def _record_trace(self, trace: dict | None, incoming: list[dict],
                      decision: dict | None = None, error: str = "") -> int | None:
        if not isinstance(trace, dict):
            return None
        with self._lock:
            self._trace_seq += 1
            trace_id = self._trace_seq
            record = {
                "id": trace_id,
                "time": time.strftime("%H:%M:%S"),
                "incoming": copy.deepcopy(incoming),
                "trace": copy.deepcopy(trace),
                "decision": copy.deepcopy(decision or {}),
                "outcome": {"action": "error" if error else "evaluating",
                            "reason": str(error or "")[:500]},
            }
            self._traces.append(record)
            if len(self._traces) > MAX_AUTO_TRACE_HISTORY:
                self._traces = self._traces[-MAX_AUTO_TRACE_HISTORY:]
            return trace_id

    def _finish_trace(self, trace_id: int | None, action: str, reason: str = "", **extra) -> None:
        if trace_id is None:
            return
        with self._lock:
            for record in reversed(self._traces):
                if record["id"] == trace_id:
                    record["outcome"] = {
                        "action": str(action or "unknown"),
                        "reason": str(reason or "")[:500],
                        "time": time.strftime("%H:%M:%S"),
                        **copy.deepcopy(extra),
                    }
                    return

    @staticmethod
    def _trace_summary(record: dict) -> dict:
        trace = record.get("trace") or {}
        decision = record.get("decision") or {}
        outcome = record.get("outcome") or {}
        usage = trace.get("usage") or {}
        incoming = record.get("incoming") or []
        preview = " / ".join(str(item.get("content") or "") for item in incoming)[:120]
        return {
            "id": record.get("id"),
            "time": record.get("time"),
            "incoming_preview": preview,
            "model_action": decision.get("action") or "",
            "repetition_mode": decision.get("repetition_mode") or "normal",
            "repetition_reason": decision.get("repetition_reason") or "",
            "outcome_action": outcome.get("action") or "",
            "outcome_reason": outcome.get("reason") or "",
            "deep_thinking": bool((trace.get("thinking") or {}).get("requested")),
            "visible_reasoning": bool((trace.get("thinking") or {}).get("visible_reasoning")),
            "duration_ms": trace.get("duration_ms"),
            "prompt_tokens": usage.get("prompt_tokens", usage.get("input_tokens")),
            "completion_tokens": usage.get("completion_tokens", usage.get("output_tokens")),
        }

    def trace_detail(self, trace_id: int) -> dict | None:
        try:
            wanted = int(trace_id)
        except (TypeError, ValueError):
            return None
        with self._lock:
            record = next((item for item in self._traces if item["id"] == wanted), None)
            return copy.deepcopy(record) if record else None

    @staticmethod
    def _readiness_error(state: dict) -> str | None:
        if not state.get("enabled"):
            return state.get("error") or "SnowLuma 事件连接未就绪"
        if state.get("arming"):
            return "SnowLuma 正在连接"
        if state.get("ready") is False:
            return state.get("error") or "SnowLuma 当前不可用于自动回复"
        return None

    def _read_snapshot(self, conversation: dict) -> dict:
        snap = self._reader(conversation)
        if not isinstance(snap, dict) or not snap.get("ok"):
            raise RuntimeError((snap or {}).get("message") if isinstance(snap, dict) else "SnowLuma 消息快照格式错误")
        return {
            **snap,
            "header": str(snap.get("header") or "").strip(),
            "conversation_type": snap.get("conversation_type") if snap.get("conversation_type") in {"private", "group"} else "private",
            "messages": _coerce_messages(snap.get("messages")),
        }

    def start(self, conversation_id: int, target_type: str | None = None,
              target_id: str | int | None = None, period: str | None = None,
              deep_thinking: bool = False) -> dict:
        try:
            conversation_id = int(conversation_id)
        except (TypeError, ValueError):
            return {"ok": False, "message": "请选择要自动回复的会话"}
        if target_type not in {"private", "group"}:
            return {"ok": False, "message": "请手动选择自动回复目标是私聊还是群聊"}
        target_id = str(target_id or "").strip()
        if not target_id:
            return {"ok": False, "message": "请选择 SnowLuma 自动回复目标"}
        with self._lock:
            if self.enabled:
                return {"ok": False, "message": "全自动回复已开启"}
            if self._thread and self._thread.is_alive():
                return {"ok": False, "message": "上一次自动回复任务仍在结束，请稍后重试"}

        conversation = self._conversation_loader(conversation_id)
        if not conversation:
            return {"ok": False, "message": "所选会话不存在"}
        if conversation.get("type") not in {"private", "group"}:
            return {"ok": False, "message": "无法判断所选会话是私聊还是群聊"}
        period = str(period or "current").strip()
        if not re.fullmatch(r"(?:current|\d{4}(?:-\d{4})?)", period):
            period = "current"
        conversation = {**conversation, "target_type": target_type, "target_id": target_id,
                        "period": period, "deep_thinking": bool(deep_thinking)}
        settings = self._settings_loader()
        if not settings.get("api_key"):
            return {"ok": False, "message": "尚未配置 API Key，请先在设置页填写"}
        readiness_error = self._readiness_error(self._controller_state())
        if readiness_error:
            return {"ok": False, "message": f"无法开启全自动回复：{readiness_error}"}
        try:
            initial = self._read_snapshot(conversation)
        except Exception as exc:
            return {"ok": False, "message": f"无法读取 SnowLuma 消息：{exc}"}
        with self._lock:
            self._conversation = dict(conversation)
            self._baseline = initial["messages"]
            self._observed_header = initial["header"]
            self._pending_signature = None
            self._pending_hits = 0
            self._scheduled = None
            self._last_auto_text = ""
            self._auto_reply_history.clear()
            self._repetition_streak = 0
            self._last_send_at = 0.0
            self._consecutive_sends = 0
            self._failure_count = 0
            self._failure_where = ""
            self.observed_count = 0
            self.last_decision = None
            self.last_send = None
            self.logs = []
            self._trace_seq = 0
            self._traces = []
            self.error = None
            self.started_at = time.time()
            self.phase = "monitoring"
            self.enabled = True
            self._stop_event.clear()
            self._thread = threading.Thread(target=self._run, name="auto-reply", daemon=True)
            self._thread.start()
        target_label = "私聊" if target_type == "private" else "群聊"
        style_type = "私聊" if conversation["type"] == "private" else "群聊"
        self._log("start", f"已开启所选 {target_label} 目标的自动回复，参考 {style_type} 风格；已将 {len(initial['messages'])} 条历史消息设为基线")
        if deep_thinking:
            self._log("start", "自动回复深度思考已开启；模型调用会更慢并消耗更多 token")
        return {
            "ok": True,
            "message": f"全自动回复已开启（所选 {target_label} 目标，参考所选会话风格），已有消息不会触发回复",
            "conversation": {"id": conversation["id"], "title": conversation.get("title"),
                             "type": conversation["type"], "target_type": target_type,
                             "target_id": target_id, "period": period,
                             "deep_thinking": bool(deep_thinking)},
            "baseline_messages": len(initial["messages"]),
        }

    def stop(self) -> dict:
        with self._lock:
            was_active = self.enabled or bool(self._thread and self._thread.is_alive())
            scheduled_trace_id = (self._scheduled or {}).get("trace_id")
            self.enabled = False
            self.phase = "idle"
            self._scheduled = None
            self._pending_signature = None
            self.error = None
            self._stop_event.set()
            thread = self._thread
        self._finish_trace(scheduled_trace_id, "cancelled", "用户手动关闭自动回复")
        if thread and thread is not threading.current_thread():
            thread.join(timeout=2.0)
        if was_active:
            self._log("stop", "已关闭全自动回复")
        return {"ok": True, "message": "全自动回复已关闭"}

    def status(self) -> dict:
        with self._lock:
            conversation = None
            if self._conversation:
                conversation = {k: self._conversation.get(k) for k in (
                    "id", "title", "type", "target_type", "target_id", "period", "deep_thinking"
                )}
            scheduled = None
            if self._scheduled:
                scheduled = {
                    "due_in_seconds": max(0.0, round(self._scheduled["due"] - time.monotonic(), 1)),
                    "char_count": len(self._scheduled["text"]),
                    "text_preview": self._scheduled["text"][:100],
                    "repetition_mode": self._scheduled.get("repetition_mode", "normal"),
                }
            trace_summaries = [self._trace_summary(item) for item in self._traces]
            repeat_guard = self._repeat_guard_settings()
            ten_minute_send_limit = self._ten_minute_send_status()
            return {
                "enabled": self.enabled,
                "phase": self.phase,
                "error": self.error,
                "conversation": conversation,
                "observed_header": self._observed_header,
                "observed_count": self.observed_count,
                "pending_stability": self._pending_hits,
                "stable_polls_required": self._stable_polls,
                "scheduled": scheduled,
                "consecutive_sends": self._consecutive_sends,
                "max_consecutive_sends": self._current_send_limit(),
                "ten_minute_send_limit": ten_minute_send_limit,
                "repeat_guard": {
                    "history_size": len(self._auto_reply_history),
                    "history_limit": repeat_guard["history"],
                    "similarity_threshold": repeat_guard["similarity"],
                    "regeneration_retries": repeat_guard["retries"],
                    "echo_max_consecutive": repeat_guard["echo_max_consecutive"],
                    "echo_streak": self._repetition_streak,
                },
                "last_decision": dict(self.last_decision) if self.last_decision else None,
                "last_send": dict(self.last_send) if self.last_send else None,
                "trace_summaries": trace_summaries,
                "latest_trace_id": trace_summaries[-1]["id"] if trace_summaries else None,
                "logs": list(self.logs[-50:]),
            }

    def _set_decision(self, action: str, reason: str, **extra) -> None:
        with self._lock:
            self.last_decision = {
                "action": action,
                "reason": _normalize_text(reason)[:160],
                "time": time.strftime("%H:%M:%S"),
                **extra,
            }

    def _current_send_limit(self) -> int:
        try:
            value = int(self._settings_loader().get(
                "max_consecutive_auto_sends", self._max_consecutive_sends
            ))
        except (TypeError, ValueError, AttributeError):
            value = self._max_consecutive_sends
        return max(1, min(value, 100))

    def _current_ten_minute_send_limit(self) -> int:
        try:
            value = int(self._settings_loader().get(
                "max_auto_sends_per_10_minutes", self._max_sends_per_10_minutes
            ))
        except (TypeError, ValueError, AttributeError):
            value = self._max_sends_per_10_minutes
        return max(1, min(value, 1000))

    def _ten_minute_send_status(self, now: float | None = None) -> dict:
        now = time.monotonic() if now is None else float(now)
        limit = self._current_ten_minute_send_limit()
        with self._lock:
            while self._send_times and now - self._send_times[0] >= AUTO_SEND_WINDOW_SECONDS:
                self._send_times.popleft()
            sent = len(self._send_times)
            retry_after = (
                max(0.0, AUTO_SEND_WINDOW_SECONDS - (now - self._send_times[0]))
                if sent >= limit and self._send_times else 0.0
            )
        return {
            "window_seconds": AUTO_SEND_WINDOW_SECONDS,
            "sent": sent,
            "limit": limit,
            "remaining": max(0, limit - sent),
            "limited": sent >= limit,
            "retry_after_seconds": round(retry_after, 1),
        }

    @staticmethod
    def _repeat_settings_from(settings: dict | None) -> dict:
        settings = settings or {}
        try:
            history = max(1, min(int(settings.get("auto_reply_repeat_history", 10)), 50))
        except (TypeError, ValueError):
            history = 10
        try:
            similarity = max(0.5, min(float(settings.get("auto_reply_repeat_similarity", 0.88)), 1.0))
        except (TypeError, ValueError):
            similarity = 0.88
        try:
            retries = max(0, min(int(settings.get("auto_reply_repeat_retries", 1)), 3))
        except (TypeError, ValueError):
            retries = 1
        try:
            echo_max_consecutive = max(0, min(int(
                settings.get("auto_reply_repetition_max_consecutive", 2)
            ), 10))
        except (TypeError, ValueError):
            echo_max_consecutive = 2
        try:
            frequency_penalty = max(0.0, min(float(settings.get("auto_reply_frequency_penalty", 0.5)), 2.0))
        except (TypeError, ValueError):
            frequency_penalty = 0.5
        try:
            presence_penalty = max(0.0, min(float(settings.get("auto_reply_presence_penalty", 0.2)), 2.0))
        except (TypeError, ValueError):
            presence_penalty = 0.2
        return {
            "history": history,
            "similarity": similarity,
            "retries": retries,
            "echo_max_consecutive": echo_max_consecutive,
            "frequency_penalty": frequency_penalty,
            "presence_penalty": presence_penalty,
        }

    def _repeat_guard_settings(self) -> dict:
        try:
            settings = self._settings_loader() or {}
        except Exception:
            settings = {}
        return self._repeat_settings_from(settings)

    def _recent_auto_replies(self) -> list[str]:
        guard = self._repeat_guard_settings()
        with self._lock:
            return list(self._auto_reply_history)[-guard["history"]:]

    def _remember_auto_reply(self, text: str) -> None:
        guard = self._repeat_guard_settings()
        with self._lock:
            self._auto_reply_history.append(str(text))
            while len(self._auto_reply_history) > guard["history"]:
                self._auto_reply_history.popleft()

    def _repeat_match(self, text: str, history: list[str] | None = None) -> dict | None:
        guard = self._repeat_guard_settings()
        return find_repetition(text, history if history is not None else self._recent_auto_replies(),
                               guard["similarity"])

    def _register_failure(self, where: str, exc: Exception) -> None:
        with self._lock:
            if self._failure_where == where:
                self._failure_count += 1
            else:
                self._failure_where = where
                self._failure_count = 1
            count = self._failure_count
        self._log("error", f"{where}失败（{count}/3）：{str(exc)[:140]}")
        if count >= 3:
            self._halt_error(f"{where}连续失败，已自动停止")

    def _clear_failures(self, where: str | None = None) -> None:
        with self._lock:
            if where and self._failure_where != where:
                return
            self._failure_count = 0
            self._failure_where = ""

    def _halt_error(self, message: str) -> None:
        with self._lock:
            self.enabled = False
            self.phase = "error"
            self.error = message
            self._scheduled = None
            self._stop_event.set()
        self._log("error", message)

    def _run(self) -> None:
        while not self._stop_event.wait(self._poll_interval):
            with self._lock:
                if not self.enabled or not self._conversation:
                    return
                conversation = dict(self._conversation)
                baseline = list(self._baseline)
            readiness_error = self._readiness_error(self._controller_state())
            if readiness_error:
                with self._lock:
                    entering_reconnect = self.phase != "reconnecting"
                    self.phase = "reconnecting"
                    self.error = readiness_error
                if entering_reconnect:
                    self._log("wait", f"{readiness_error}；保持启用并等待自动重连")
                continue
            with self._lock:
                recovered = self.phase == "reconnecting"
                if recovered:
                    self.phase = "monitoring"
                    self.error = None
            if recovered:
                self._log("connect", "SnowLuma 已恢复连接，继续监听所选目标")
            try:
                snapshot = self._read_snapshot(conversation)
            except Exception as exc:
                self._register_failure("读取 SnowLuma 消息", exc)
                continue
            self._clear_failures("读取 SnowLuma 消息")

            if snapshot["header"]:
                with self._lock:
                    self._observed_header = snapshot["header"]
            current = snapshot["messages"]
            if snapshot.get("history_resynced"):
                with self._lock:
                    self._baseline = current
                    self._pending_signature = None
                    self._pending_hits = 0
                    self._scheduled = None
                self._log("sync", "重连后已用最新历史消息安全重建基线，补拉内容不会触发回复")
                continue
            appended = _appended_messages(baseline, current)
            if appended is None:
                with self._lock:
                    self._baseline = current
                    self._pending_signature = None
                    self._pending_hits = 0
                    self._scheduled = None
                self._log("sync", "消息序列发生整体变化，已安全重建基线且未回复")
                continue

            with self._lock:
                scheduled = dict(self._scheduled) if self._scheduled else None
            if scheduled and appended and conversation.get("target_type") == "private":
                with self._lock:
                    self._scheduled = None
                    self.phase = "monitoring"
                self._finish_trace(scheduled.get("trace_id"), "cancelled",
                                   "私聊延迟期间收到新消息，已重新判断")
                self._log("wait", "私聊延迟期间收到新消息，已取消原计划并重新判断")
            elif scheduled and time.monotonic() >= scheduled["due"]:
                self._send_scheduled()
                continue
            elif scheduled:
                continue

            if not appended:
                with self._lock:
                    self._pending_signature = None
                    self._pending_hits = 0
                continue
            signature = tuple(_message_key(m) for m in appended)
            with self._lock:
                if signature == self._pending_signature:
                    self._pending_hits += 1
                else:
                    self._pending_signature = signature
                    self._pending_hits = 1
                hits = self._pending_hits
            if hits < self._stable_polls:
                continue
            with self._lock:
                self._baseline = current
                self._pending_signature = None
                self._pending_hits = 0
                self.observed_count += len(appended)
            self._process_stable_messages(conversation, appended, current, baseline)

    def _process_stable_messages(self, conversation: dict, appended: list[dict], visible: list[dict],
                                 retry_baseline: list[dict]) -> None:
        last_self_index = max((i for i, m in enumerate(appended) if m.get("is_self")), default=-1)
        if last_self_index >= 0:
            self_messages = [m for m in appended[:last_self_index + 1] if m.get("is_self")]
            manual = any(_normalize_text(m["content"]) != _normalize_text(self._last_auto_text) for m in self_messages)
            if manual:
                with self._lock:
                    self._consecutive_sends = 0
                    self._repetition_streak = 0
                self._log("observe", "识别到手动发送，连续自动回复计数已重置")
        incoming = [m for m in appended[last_self_index + 1:] if not m.get("is_self")]
        if not incoming:
            self._set_decision("ignore", "最新可见内容来自自己")
            return
        incoming_text = "\n".join(m["content"] for m in incoming)
        if prompt.risk_check(incoming_text) == "high":
            self._set_decision("blocked", "消息涉及高风险事项，禁止自动代答", risk_level="high")
            self._log("blocked", "高风险消息已拦截，未调用模型且未发送")
            return
        with self._lock:
            send_limit = self._current_send_limit()
            if self._consecutive_sends >= send_limit:
                self._set_decision("blocked", "达到连续自动发送上限，等待用户手动参与")
                self._log("blocked", "已达到连续自动发送上限，未发送")
                return
        send_window = self._ten_minute_send_status()
        if send_window["limited"]:
            reason = (
                f"十分钟内自动发送次数达到上限（{send_window['sent']}/{send_window['limit']}），"
                f"约 {send_window['retry_after_seconds']} 秒后解除"
            )
            self._set_decision("blocked", reason)
            self._log("blocked", reason + "，本轮未调用模型")
            return
        with self._lock:
            self.phase = "deciding"
        repeat_guard = self._repeat_guard_settings()
        avoid_replies = self._recent_auto_replies()
        trace_id = None
        decision = None
        echo_repeat_match = None
        for attempt in range(repeat_guard["retries"] + 1):
            try:
                decider_conversation = dict(conversation)
                decider_conversation["_avoid_replies"] = list(avoid_replies)
                raw_decision = self._decider(decider_conversation, incoming, visible)
                if not isinstance(raw_decision, dict):
                    raise ValueError("模型决策格式错误")
                decision = dict(raw_decision)
                trace = decision.pop("_trace", None)
                trace_id = self._record_trace(trace, incoming, decision)
            except Exception as exc:
                failed_trace_id = self._record_trace(getattr(exc, "trace", None), incoming,
                                                     error=str(exc))
                self._finish_trace(failed_trace_id, "error", str(exc))
                with self._lock:
                    self.phase = "monitoring"
                    self._baseline = retry_baseline
                    self.observed_count = max(0, self.observed_count - len(appended))
                self._register_failure("模型决策", exc)
                return

            proposed_action = str(decision.get("action") or "ignore").lower()
            proposed_text = str(decision.get("text") or "").strip()
            repeat_match = (
                self._repeat_match(proposed_text, avoid_replies)
                if proposed_action == "reply" and proposed_text else None
            )
            if not repeat_match:
                break
            repetition_mode = str(decision.get("repetition_mode") or "normal").strip().lower()
            repetition_reason = str(decision.get("repetition_reason") or "").strip()
            if repetition_mode == "echo" and repetition_reason:
                with self._lock:
                    echo_streak = self._repetition_streak
                if echo_streak < repeat_guard["echo_max_consecutive"]:
                    echo_repeat_match = repeat_match
                    self._log(
                        "echo",
                        f"模型判定为接梗复读，允许本次重复（连续 {echo_streak + 1}/"
                        f"{repeat_guard['echo_max_consecutive']}）",
                    )
                    break
            if attempt < repeat_guard["retries"]:
                self._finish_trace(
                    trace_id, "retry",
                    "候选回复与最近自动回复重复，要求模型换一种表达",
                    repeat_match=repeat_match,
                    retry_index=attempt + 1,
                )
                avoid_replies = [*avoid_replies, proposed_text]
                self._log(
                    "repeat",
                    f"检测到{repeat_match['kind']}重复，正在重新生成（第{attempt + 1}次）",
                )
                continue
            with self._lock:
                self.phase = "monitoring"
            reason = "候选回复与最近自动回复重复，已抑制发送"
            self._set_decision("ignore", reason, repeat_match=repeat_match)
            self._finish_trace(trace_id, "ignore", reason, repeat_match=repeat_match)
            self._log("repeat", "重复抑制仍未得到新的表达，本轮等待")
            return

        if decision is None:
            return
        if self._stop_event.is_set():
            self._finish_trace(trace_id, "cancelled", "模型返回时自动回复已关闭")
            return
        self._clear_failures()
        action = str(decision.get("action") or "ignore").lower()
        try:
            confidence = max(0.0, min(float(decision.get("confidence") or 0), 1.0))
        except (TypeError, ValueError):
            confidence = 0.0
        reason = str(decision.get("reason") or "模型未提供理由")
        risk_level = str(decision.get("risk_level") or "low").lower()
        if action != "reply":
            with self._lock:
                self.phase = "monitoring"
            self._set_decision(action if action in {"ignore", "wait"} else "ignore", reason,
                               confidence=confidence, risk_level=risk_level)
            self._finish_trace(trace_id, action if action in {"ignore", "wait"} else "ignore",
                               reason, confidence=confidence, risk_level=risk_level)
            self._log("decision", f"模型决定{('等待' if action == 'wait' else '不回复')}，未发送")
            return
        text = str(decision.get("text") or "").strip()
        if not text or len(text) > 500:
            self._set_decision("blocked", "回复为空或过长，禁止自动发送", risk_level="medium")
            self._finish_trace(trace_id, "blocked", "回复为空或过长，禁止自动发送",
                               risk_level="medium")
            self._log("blocked", "模型回复为空或过长，未发送")
            with self._lock:
                self.phase = "monitoring"
            return
        if risk_level == "high" or prompt.risk_check(text) == "high":
            self._set_decision("blocked", "拟发送内容涉及高风险事项，禁止自动发送", risk_level="high")
            self._finish_trace(trace_id, "blocked", "拟发送内容涉及高风险事项，禁止自动发送",
                               risk_level="high")
            self._log("blocked", "拟发送内容触发高风险规则，未发送")
            with self._lock:
                self.phase = "monitoring"
            return
        threshold = 0.74 if conversation.get("target_type") == "group" else 0.52
        if confidence < threshold:
            self._set_decision("ignore", "回复必要性置信度不足", confidence=confidence, risk_level=risk_level)
            self._finish_trace(trace_id, "ignore", "回复必要性置信度不足",
                               confidence=confidence, risk_level=risk_level)
            self._log("decision", "回复必要性置信度不足，未发送")
            with self._lock:
                self.phase = "monitoring"
            return

        now = time.monotonic()
        try:
            requested_delay = max(0.0, min(float(decision.get("delay_seconds") or 0), 120.0))
        except (TypeError, ValueError):
            requested_delay = 0.0
        minimum_interval = 25.0 if conversation.get("target_type") == "group" else 12.0
        rate_delay = max(0.0, minimum_interval - (now - self._last_send_at)) if self._last_send_at else 0.0
        delay = max(requested_delay, rate_delay)
        quote_message_id = ""
        mention_user_id = ""
        if conversation.get("target_type") == "group":
            known_message_ids = {str(item.get("message_id") or "") for item in visible
                                 if item.get("message_id")}
            known_sender_ids = {str(item.get("sender_id") or "") for item in visible
                                if not item.get("is_self") and item.get("sender_id")}
            proposed_quote = str(decision.get("quote_message_id") or "").strip()
            proposed_mention = str(decision.get("mention_user_id") or "").strip()
            if proposed_quote in known_message_ids:
                quote_message_id = proposed_quote
            if proposed_mention in known_sender_ids:
                mention_user_id = proposed_mention
        scheduled_repetition_reason = str(decision.get("repetition_reason") or "").strip()[:160]
        requested_repetition_mode = str(decision.get("repetition_mode") or "normal").lower()
        scheduled_mode = (
            "echo" if requested_repetition_mode == "echo" and scheduled_repetition_reason else "normal"
        )
        with self._lock:
            self._scheduled = {"text": text, "due": now + delay, "confidence": confidence,
                               "risk_level": risk_level, "reason": reason,
                               "repetition_mode": scheduled_mode,
                               "repetition_reason": scheduled_repetition_reason,
                               "repeat_match": echo_repeat_match,
                               "quote_message_id": quote_message_id,
                               "mention_user_id": mention_user_id,
                               "trace_id": trace_id}
            self.phase = "waiting"
        self._set_decision("scheduled", reason, confidence=confidence, risk_level=risk_level,
                           delay_seconds=round(delay, 1), text_preview=text[:100],
                           repetition_mode=scheduled_mode,
                           repetition_reason=scheduled_repetition_reason,
                           repeat_match=echo_repeat_match)
        self._finish_trace(trace_id, "scheduled", reason, confidence=confidence,
                           risk_level=risk_level, delay_seconds=round(delay, 1),
                           text_preview=text[:100], quote_message_id=quote_message_id,
                           mention_user_id=mention_user_id,
                           repetition_mode=scheduled_mode,
                           repetition_reason=scheduled_repetition_reason,
                           repeat_match=echo_repeat_match)
        self._log("decision", f"模型决定回复，计划等待 {round(delay, 1)} 秒（{len(text)} 字）")

    def _send_scheduled(self) -> None:
        with self._lock:
            if not self.enabled or not self._scheduled or self._stop_event.is_set():
                return
            scheduled = dict(self._scheduled)
        send_window = self._ten_minute_send_status()
        if send_window["limited"]:
            reason = (
                f"十分钟内自动发送次数达到上限（{send_window['sent']}/{send_window['limit']}），"
                f"约 {send_window['retry_after_seconds']} 秒后解除"
            )
            with self._lock:
                self._scheduled = None
                self.phase = "monitoring"
            self._set_decision("blocked", reason)
            self._finish_trace(scheduled.get("trace_id"), "blocked", reason)
            self._log("blocked", reason + "，已取消待发送内容")
            return
        readiness_error = self._readiness_error(self._controller_state())
        if readiness_error:
            with self._lock:
                self.phase = "reconnecting"
                self.error = readiness_error
            self._log("wait", f"发送前连接不可用：{readiness_error}；未发送并等待重连")
            return
        repeat_match = self._repeat_match(scheduled["text"])
        repeat_guard = self._repeat_guard_settings()
        repetition_mode = str(scheduled.get("repetition_mode") or "normal").lower()
        with self._lock:
            echo_streak = self._repetition_streak
        echo_allowed = bool(
            repeat_match
            and repetition_mode == "echo"
            and echo_streak < repeat_guard["echo_max_consecutive"]
        )
        if repeat_match and not echo_allowed:
            with self._lock:
                self._scheduled = None
                self.phase = "monitoring"
            reason = "发送前检测到回复重复，已抑制发送"
            self._set_decision("ignore", reason, repeat_match=repeat_match)
            self._finish_trace(scheduled.get("trace_id"), "ignore", reason,
                               repeat_match=repeat_match)
            self._log("repeat", "发送前重复复核未通过，本轮等待")
            return
        if prompt.risk_check(scheduled["text"]) == "high":
            self._finish_trace(scheduled.get("trace_id"), "blocked", "发送前风险复核未通过")
            self._halt_error("发送前风险复核未通过，全自动回复已停止")
            return
        try:
            if scheduled.get("quote_message_id") or scheduled.get("mention_user_id"):
                try:
                    result = self._sender(
                        scheduled["text"], reply_to=scheduled.get("quote_message_id") or None,
                        mention=scheduled.get("mention_user_id") or None,
                    )
                except TypeError:
                    result = self._sender(scheduled["text"])
            else:
                result = self._sender(scheduled["text"])
        except Exception as exc:
            self._finish_trace(scheduled.get("trace_id"), "error", f"自动发送失败：{exc}")
            self._halt_error(f"自动发送失败，已停止：{str(exc)[:120]}")
            return
        if not isinstance(result, dict) or not result.get("ok"):
            message = result.get("message", "未知错误") if isinstance(result, dict) else "返回格式错误"
            self._finish_trace(scheduled.get("trace_id"), "error", f"自动发送失败：{message}")
            self._halt_error(f"自动发送失败，已停止：{message}")
            return
        now = time.monotonic()
        with self._lock:
            self._scheduled = None
            self.phase = "monitoring"
            self._last_auto_text = scheduled["text"]
            self._last_send_at = now
            self._send_times.append(now)
            self._consecutive_sends += 1
            self._repetition_streak = self._repetition_streak + 1 if echo_allowed else 0
            self.last_send = {
                "time": time.strftime("%H:%M:%S"),
                "char_count": len(scheduled["text"]),
                "text_preview": scheduled["text"][:100],
                "method": result.get("method"),
                "repetition_mode": repetition_mode,
                "repetition_reason": scheduled.get("repetition_reason") or "",
                "quote_message_id": scheduled.get("quote_message_id") or "",
                "mention_user_id": scheduled.get("mention_user_id") or "",
            }
        self._remember_auto_reply(scheduled["text"])
        self._set_decision("sent", scheduled.get("reason") or "模型决定回复",
                           confidence=scheduled.get("confidence"), risk_level=scheduled.get("risk_level"),
                           text_preview=scheduled["text"][:100],
                           repetition_mode=repetition_mode,
                           repetition_reason=scheduled.get("repetition_reason") or "")
        self._finish_trace(scheduled.get("trace_id"), "sent",
                           scheduled.get("reason") or "模型决定回复",
                           confidence=scheduled.get("confidence"),
                           risk_level=scheduled.get("risk_level"),
                           text_preview=scheduled["text"][:100],
                           repetition_mode=repetition_mode,
                           repetition_reason=scheduled.get("repetition_reason") or "",
                           repeat_match=scheduled.get("repeat_match"),
                           quote_message_id=scheduled.get("quote_message_id") or "",
                           mention_user_id=scheduled.get("mention_user_id") or "")
        self._log("send", f"已完成自动发送（{len(scheduled['text'])} 字）")


MANAGER = AutoReplyManager()
