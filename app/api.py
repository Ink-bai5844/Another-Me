"""HTTP API 路由：导入、会话、记忆、人格、回复生成、设置。"""
from __future__ import annotations

import json
import re
import threading
from urllib.parse import parse_qs, unquote

from . import auto_reply, config, conversation_persona, db, distill, importer, indexer, memory, persona, prompt, qq_control, retrieval, segmenter, snowluma
from .llm import LLMError


class Api:
    def __init__(self, data_dir: str | None = None):
        self.manager = importer.ImportManager(data_dir)
        self.distill_manager = distill.DistillManager()
        self.conversation_persona_manager = conversation_persona.ConversationPersonaManager()
        self.embed_manager = indexer.EmbedManager()
        self.auto_reply = auto_reply.MANAGER
        self._persona_lock = threading.Lock()

    # ------------------------------------------------------------ helpers
    def _conn(self):
        return db.connect()

    def _json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        return status, {"Content-Type": "application/json; charset=utf-8"}, body

    def _error(self, msg, status=400, code=None):
        return self._json({"error": msg, "code": code}, status)

    # ------------------------------------------------------------ dispatch
    def handle(self, method: str, path: str, query: dict, body: bytes):
        try:
            if method == "GET" and path == "/api/health":
                return self._json({"ok": True, "version": "0.1.0"})
            if method == "GET" and path == "/api/stats":
                return self.get_stats()
            if method == "GET" and path == "/api/settings":
                return self.get_settings()
            if method == "POST" and path == "/api/settings":
                return self.post_settings(self._load_json(body))
            if method == "POST" and path == "/api/settings/test":
                return self.test_settings(self._load_json(body))
            if method == "GET" and path == "/api/scan":
                return self.scan()
            if method == "POST" and path == "/api/import/start":
                return self.import_start(self._load_json(body))
            if method == "POST" and path == "/api/import/cancel":
                self.manager.cancel()
                return self._json({"ok": True})
            if method == "GET" and path == "/api/import/status":
                return self._json(self.manager.state)
            if method == "GET" and path == "/api/import/archives":
                return self.import_archives(query)
            if method == "GET" and path == "/api/conversations":
                return self.list_conversations(query)
            if method == "POST" and re.fullmatch(r"/api/conversations/\d+/segment", path):
                cid = int(path.rsplit("/", 2)[1])
                return self.segment_conversation(cid)
            if method == "GET" and re.fullmatch(r"/api/conversations/\d+/messages", path):
                cid = int(path.rsplit("/", 2)[1])
                return self.conversation_messages(cid, query)
            if method == "GET" and re.fullmatch(r"/api/conversations/\d+", path):
                cid = int(path.split("/")[-1])
                return self.conversation_detail(cid)
            if method == "POST" and path == "/api/reply/generate":
                return self.reply_generate(self._load_json(body))
            if method == "GET" and path == "/api/people":
                return self.list_people(query)
            if method == "GET" and re.fullmatch(r"/api/people/[^/]+", path):
                pid = unquote(path.split("/")[-1])
                return self.person_detail(pid)
            if method == "GET" and path == "/api/memories":
                return self.list_memories(query)
            if method == "GET" and re.fullmatch(r"/api/memories/\d+", path):
                mid = int(path.split("/")[-1])
                return self.memory_detail(mid)
            if method == "PUT" and re.fullmatch(r"/api/memories/\d+", path):
                mid = int(path.split("/")[-1])
                return self.update_memory(mid, self._load_json(body))
            if method == "DELETE" and re.fullmatch(r"/api/memories/\d+", path):
                mid = int(path.split("/")[-1])
                return self.delete_memory(mid)
            if method == "POST" and re.fullmatch(r"/api/memories/\d+/review", path):
                mid = int(path.split("/")[-1])
                return self.review_memory(mid, self._load_json(body))
            if method == "POST" and path == "/api/memories/extract":
                return self.extract_memories(self._load_json(body))
            if method == "POST" and path == "/api/memories/distill":
                return self.distill_memories(self._load_json(body))
            if method == "GET" and path == "/api/episodes":
                return self.list_episodes(query)
            if method == "GET" and re.fullmatch(r"/api/episodes/\d+", path):
                eid = int(path.split("/")[-1])
                return self.episode_detail(eid)
            if method == "GET" and path == "/api/distill/status":
                return self._json(self.distill_manager.state)
            if method == "POST" and path == "/api/distill/persona":
                return self.distill_persona(self._load_json(body))
            if method == "POST" and path == "/api/distill/cancel":
                self.distill_manager.cancel()
                return self._json({"ok": True})
            if method == "GET" and path == "/api/conversation-personas/status":
                return self._json(self.conversation_persona_manager.state)
            if method == "GET" and path == "/api/conversation-personas":
                return self.conversation_personas(query)
            if method == "GET" and re.fullmatch(r"/api/conversation-personas/\d+", path):
                persona_id = int(path.split("/")[-1])
                return self.conversation_persona_detail(persona_id)
            if method == "POST" and path == "/api/retrieval/hierarchical":
                return self.hierarchical_retrieval(self._load_json(body))
            if method == "POST" and path == "/api/conversation-personas/distill":
                return self.distill_conversation_personas(self._load_json(body))
            if method == "POST" and path == "/api/conversation-personas/cancel":
                self.conversation_persona_manager.cancel()
                return self._json({"ok": True})
            if method == "GET" and path == "/api/snowluma/status":
                return self._json(snowluma.CLIENT.status())
            if method == "GET" and path == "/api/snowluma/targets":
                return self.snowluma_targets(query)
            if method == "GET" and path == "/api/snowluma/snapshot":
                return self.snowluma_snapshot(query)
            if method == "POST" and path == "/api/snowluma/send":
                return self.snowluma_send(self._load_json(body))
            if method == "GET" and path == "/api/qq/status":
                return self._json(qq_control.CONTROLLER.status())
            if method == "GET" and path == "/api/qq/snapshot":
                return self.qq_snapshot(query)
            if method == "POST" and path == "/api/qq/start":
                payload = self._load_json(body) or {}
                return self._json(qq_control.CONTROLLER.start(payload.get("wait_seconds", 8)))
            if method == "POST" and path == "/api/qq/stop":
                self.auto_reply.stop()
                return self._json(qq_control.CONTROLLER.stop())
            if method == "POST" and path == "/api/qq/relock":
                self.auto_reply.stop()
                payload = self._load_json(body) or {}
                return self._json(qq_control.CONTROLLER.relock(payload.get("wait_seconds", 8)))
            if method == "POST" and path == "/api/qq/click_input":
                return self._json(qq_control.CONTROLLER.click_input())
            if method == "POST" and path == "/api/qq/send":
                return self._json(qq_control.CONTROLLER.send((self._load_json(body) or {}).get("text", "")))
            if method == "GET" and path == "/api/qq/environment":
                return self._json(qq_control.CONTROLLER.environment())
            if method == "GET" and path == "/api/auto-reply/status":
                return self._json(self.auto_reply.status())
            if method == "GET" and re.fullmatch(r"/api/auto-reply/traces/\d+", path):
                trace_id = int(path.split("/")[-1])
                detail = self.auto_reply.trace_detail(trace_id)
                if detail is None:
                    return self._error("未找到这次自动回复模型调用", 404, code="NOT_FOUND")
                return self._json(detail)
            if method == "POST" and path == "/api/auto-reply/start":
                payload = self._load_json(body) or {}
                result = self.auto_reply.start(
                    payload.get("conversation_id"),
                    payload.get("target_type"),
                    payload.get("target_id"),
                    payload.get("period"),
                    payload.get("deep_thinking") is True,
                )
                return self._json(result, 200 if result.get("ok") else 400)
            if method == "POST" and path == "/api/auto-reply/stop":
                return self._json(self.auto_reply.stop())
            if method == "GET" and path == "/api/embed/status":
                return self._json(self.embed_manager.state)
            if method == "GET" and path == "/api/embed/stats":
                conn = self._conn()
                try:
                    return self._json(indexer.embed_stats(conn))
                finally:
                    conn.close()
            if method == "POST" and path == "/api/embed/build":
                return self.embed_build(self._load_json(body))
            if method == "POST" and path == "/api/embed/cancel":
                self.embed_manager.cancel()
                return self._json({"ok": True})
            if method == "POST" and path == "/api/embed/test":
                return self.embed_test(self._load_json(body))
            if method == "GET" and path == "/api/persona/corrections":
                return self._json(distill.load_corrections())
            if method == "POST" and path == "/api/persona/corrections":
                return self._json(distill.save_corrections(self._load_json(body).get("corrections") or []))
            if method == "GET" and path == "/api/persona/files":
                return self.persona_files()
            if method == "POST" and path == "/api/persona/rebuild":
                return self.persona_rebuild(self._load_json(body))
            return self._error(f"未找到接口: {method} {path}", 404)
        except Exception as e:
            import traceback
            traceback.print_exc()
            return self._error(f"服务器错误: {e}", 500)

    def _load_json(self, body: bytes) -> dict:
        if not body:
            return {}
        try:
            return json.loads(body.decode("utf-8"))
        except Exception:
            return {}

    def qq_snapshot(self, query):
        target_type = query.get("type")
        if target_type not in {"private", "group"}:
            return self._error("请手动选择当前 QQ 是私聊还是群聊")
        result = qq_control.CONTROLLER.snapshot(target_type)
        return self._json(result, 200 if result.get("ok") else 400)

    def snowluma_targets(self, query):
        target_type = query.get("type")
        if target_type not in {"private", "group"}:
            return self._error("SnowLuma 目标类型必须是 private 或 group")
        try:
            targets = snowluma.CLIENT.list_targets(target_type)
        except Exception as exc:
            return self._error(f"读取 SnowLuma 目标失败：{exc}", 503)
        return self._json({"ok": True, "type": target_type, "targets": targets})

    def snowluma_snapshot(self, query):
        target_type = query.get("type")
        target_id = str(query.get("target_id") or "").strip()
        result = snowluma.CLIENT.snapshot({"target_type": target_type, "target_id": target_id})
        return self._json(result, 200 if result.get("ok") else 503)

    def snowluma_send(self, data):
        result = snowluma.CLIENT.send(
            str(data.get("target_type") or ""),
            str(data.get("target_id") or ""),
            str(data.get("text") or ""),
        )
        return self._json(result, 200 if result.get("ok") else 400)

    # ------------------------------------------------------------ settings
    def get_settings(self):
        s = config.load_settings()
        out = dict(s)
        out["api_key"] = config.mask_key(s.get("api_key", ""))
        out["embedding_api_key"] = config.mask_key(s.get("embedding_api_key", ""))
        out["_has_api_key"] = bool(s.get("api_key"))
        return self._json(out)

    def post_settings(self, data):
        cur = config.load_settings()
        for k in ("provider", "base_url", "chat_model", "embedding_model",
                  "embedding_base_url", "embedding_enabled", "embedding_mode",
                  "max_context_messages", "chat_context_messages", "candidate_count",
                  "max_consecutive_auto_sends", "max_auto_sends_per_10_minutes",
                  "hierarchical_state_results",
                  "hierarchical_period_results", "conversation_persona_api_concurrency",
                  "auto_reply_repeat_history", "auto_reply_repeat_similarity",
                  "auto_reply_repeat_retries", "auto_reply_repetition_max_consecutive",
                  "auto_reply_frequency_penalty",
                  "auto_reply_presence_penalty"):
            if k in data:
                cur[k] = data[k]
        for key, minimum, maximum in (
            ("max_context_messages", 1, 200), ("chat_context_messages", 1, 200),
            ("candidate_count", 1, 5), ("max_consecutive_auto_sends", 1, 100),
            ("max_auto_sends_per_10_minutes", 1, 1000),
            ("auto_reply_repeat_history", 1, 50), ("auto_reply_repeat_retries", 0, 3),
            ("auto_reply_repetition_max_consecutive", 0, 10),
            ("hierarchical_state_results", 1, 20), ("hierarchical_period_results", 1, 20),
            ("conversation_persona_api_concurrency", 1, 1000),
        ):
            try:
                cur[key] = max(minimum, min(int(cur.get(key, minimum)), maximum))
            except (TypeError, ValueError):
                cur[key] = config.DEFAULT_SETTINGS[key]
        for key, minimum, maximum in (
            ("auto_reply_repeat_similarity", 0.5, 1.0),
            ("auto_reply_frequency_penalty", 0.0, 2.0),
            ("auto_reply_presence_penalty", 0.0, 2.0),
        ):
            try:
                cur[key] = max(minimum, min(float(cur.get(key, minimum)), maximum))
            except (TypeError, ValueError):
                cur[key] = config.DEFAULT_SETTINGS[key]
        # 只接受非掩码的新 key（掩码值不会写入）
        if data.get("api_key") and "*" not in data["api_key"]:
            cur["api_key"] = data["api_key"].strip()
        if data.get("embedding_api_key") and "*" not in data["embedding_api_key"]:
            cur["embedding_api_key"] = data["embedding_api_key"].strip()
        saved = config.save_settings(cur)
        out = dict(saved)
        out["api_key"] = config.mask_key(saved.get("api_key", ""))
        out["embedding_api_key"] = config.mask_key(saved.get("embedding_api_key", ""))
        return self._json({"ok": True, "settings": out})

    def test_settings(self, data):
        cur = config.load_settings()
        for k in ("base_url", "chat_model"):
            if k in data:
                cur[k] = data[k]
        if data.get("api_key") and "*" not in data["api_key"]:
            cur["api_key"] = data["api_key"].strip()
        from . import llm
        res = llm.test_connection(cur)
        return self._json(res, 200 if res["ok"] else 400)

    # ------------------------------------------------------------ stats / scan / import
    def get_stats(self):
        conn = self._conn()
        try:
            return self._json({"db": db.db_stats(conn), "import": self.manager.state})
        finally:
            conn.close()

    def scan(self):
        results = self.manager.scan()
        conn = self._conn()
        try:
            done = db.db_stats(conn)
        finally:
            conn.close()
        return self._json({"archives": len(results),
                           "nonempty": sum(1 for r in results if not r.get("_skip_empty")),
                           "total_messages": sum(r.get("total_messages") or 0 for r in results),
                           "db": done})

    def import_start(self, data):
        started = self.manager.start(limit=data.get("limit"), paths=data.get("paths"),
                                     finalize=bool(data.get("finalize", True)))
        return self._json({"started": started, "state": self.manager.state})

    def import_archives(self, query):
        conn = self._conn()
        try:
            rows = conn.execute("SELECT * FROM archives ORDER BY status, filename LIMIT 3000").fetchall()
            return self._json([dict(r) for r in rows])
        finally:
            conn.close()

    # ------------------------------------------------------------ conversations
    def list_conversations(self, query):
        conn = self._conn()
        try:
            try:
                limit = max(1, min(int(query.get("limit") or 500), 5000))
            except (TypeError, ValueError):
                limit = 500
            rows = db.list_conversations(conn, query.get("type") or None, query.get("q") or None, limit=limit)
            out = [dict(r) for r in rows]
            return self._json(out)
        finally:
            conn.close()

    def conversation_detail(self, cid):
        conn = self._conn()
        try:
            conv = conn.execute("SELECT * FROM conversations WHERE id=?", (cid,)).fetchone()
            if not conv:
                return self._error("会话不存在", 404)
            d = dict(conv)
            d["self_messages"] = conn.execute(
                "SELECT COUNT(*) FROM messages WHERE conversation_id=? AND is_self=1", (cid,)).fetchone()[0]
            d["episode_count"] = conn.execute("SELECT COUNT(*) FROM episodes WHERE conversation_id=?", (cid,)).fetchone()[0]
            d["recent"] = retrieval.recent_messages(conn, cid, 50)
            if d["type"] == "private":
                d["person"] = retrieval.person_for_private(conn, cid)
            members = conn.execute(
                """SELECT cm.*, p.kind FROM conversation_members cm JOIN people p ON p.id=cm.person_id
                   WHERE cm.conversation_id=? ORDER BY cm.message_count DESC LIMIT 50""",
                (cid,),
            ).fetchall()
            d["members"] = [dict(r) for r in members]
            return self._json(d)
        finally:
            conn.close()

    def conversation_messages(self, cid, query):
        conn = self._conn()
        try:
            limit = min(int(query.get("limit", 100)), 500)
            offset = int(query.get("offset", 0))
            self_only = query.get("self_only") == "1"
            sql = """SELECT m.*, COALESCE(p.canonical_name,'') AS sender_name
                     FROM messages m LEFT JOIN people p ON p.id=m.sender_person_id
                     WHERE m.conversation_id=?"""
            args = [cid]
            if self_only:
                sql += " AND m.is_self=1"
            sql += " ORDER BY m.ts_ms DESC, m.id DESC LIMIT ? OFFSET ?"
            args += [limit, offset]
            rows = conn.execute(sql, args).fetchall()
            out = [dict(r) for r in reversed(rows)]
            for m in out:
                m["segments"] = [dict(s) for s in conn.execute(
                    "SELECT * FROM message_segments WHERE message_id=? ORDER BY segment_index", (m["id"],)).fetchall()]
            return self._json(out)
        finally:
            conn.close()

    def segment_conversation(self, cid):
        conn = self._conn()
        try:
            conv = conn.execute("SELECT type FROM conversations WHERE id=?", (cid,)).fetchone()
            if not conv:
                return self._error("会话不存在", 404)
            n = segmenter.segment_conversation(conn, cid, conv["type"] or "private")
            return self._json({"ok": True, "episodes": n})
        finally:
            conn.close()

    # ------------------------------------------------------------ reply generation
    def reply_generate(self, data):
        cid = data.get("conversation_id")
        incoming = (data.get("incoming") or "").strip()
        if not cid or not incoming:
            return self._error("缺少 conversation_id 或 incoming")
        settings = config.load_settings()
        if not settings.get("api_key"):
            return self._error("尚未配置 API Key，请在「设置」中填写", 400, code="NO_API_KEY")
        deep_thinking = data.get("deep_thinking") is True
        conn = self._conn()
        try:
            built = prompt.build_reply_prompt(conn, settings, int(cid), incoming,
                                              data.get("reply_to_message_id"), period=data.get("period"),
                                              extra_context=data.get("context_messages"),
                                              reasoning_summary=deep_thinking)
            from . import llm
            messages = [
                {"role": "system", "content": built["system"]},
                {"role": "user", "content": built["user"]},
            ]
            llm_result = llm.chat(settings, messages,
                temperature=0.7, max_tokens=6000 if deep_thinking else 1500,
                timeout=300 if deep_thinking else 180,
                thinking="enabled" if deep_thinking else "disabled",
                return_trace=True)
            trace = llm_result if isinstance(llm_result, dict) and "content" in llm_result else {
                "request": {"payload": {"messages": messages}}, "response": None,
                "content": str(llm_result or ""), "reasoning": None, "usage": None,
                "duration_ms": None, "attempts": [], "warnings": [],
                "thinking": {"requested": deep_thinking, "applied": False,
                              "visible_reasoning": False},
            }
            raw = trace["content"]
            parsed = prompt.parse_reply_output(raw)
            if "error" in parsed:
                return self._json({"error": parsed["error"], "code": "PARSE_ERROR",
                                   "trace": trace}, 500)
            for c in parsed["candidates"]:
                if not c.get("risk_level") or c["risk_level"] == "low":
                    r = prompt.risk_check(c["text"])
                    if r == "high":
                        c["risk_level"] = r
            return self._json({"ok": True, "raw": raw, **parsed, "trace": trace, "meta": {
                "peer_name": built["meta"]["peer_name"],
                "memories": [{"id": m["id"], "type": m["memory_type"], "content": m["content"]}
                             for m in built["meta"]["memories"]],
                "episodes": [{"id": e["id"], "summary": e["summary"]} for e in built["meta"]["episodes"]],
            }})
        except LLMError as e:
            return self._json({"error": str(e), "code": "LLM_ERROR",
                               "trace": getattr(e, "trace", None)}, 400)
        finally:
            conn.close()

    # ------------------------------------------------------------ people
    def list_people(self, query):
        conn = self._conn()
        try:
            q = query.get("q")
            limit = min(int(query.get("limit", 200)), 500)
            sql = "SELECT * FROM people WHERE 1=1"
            args = []
            if q:
                sql += " AND (canonical_name LIKE ? OR id LIKE ?)"
                args += [f"%{q}%", f"%{q}%"]
            sql += " ORDER BY message_count DESC LIMIT ?"
            args.append(limit)
            return self._json([dict(r) for r in conn.execute(sql, args).fetchall()])
        finally:
            conn.close()

    def person_detail(self, pid):
        conn = self._conn()
        try:
            p = conn.execute("SELECT * FROM people WHERE id=?", (pid,)).fetchone()
            if not p:
                return self._error("人物不存在", 404)
            d = dict(p)
            profile = config.PEOPLE_DIR / f"{persona._safe_name(pid)}.md"
            d["profile_md"] = profile.read_text(encoding="utf-8") if profile.exists() else ""
            d["conversations"] = [dict(r) for r in conn.execute(
                """SELECT c.id, c.title, c.type, cm.message_count FROM conversation_members cm
                   JOIN conversations c ON c.id=cm.conversation_id
                   WHERE cm.person_id=? ORDER BY cm.message_count DESC LIMIT 20""", (pid,)).fetchall()]
            return self._json(d)
        finally:
            conn.close()

    # ------------------------------------------------------------ memories
    def list_memories(self, query):
        conn = self._conn()
        try:
            rows = memory.list_memories(conn, query.get("type"), query.get("status"),
                                        query.get("q"), int(query.get("limit", 200)), int(query.get("offset", 0)))
            for r in rows:
                if r.get("source_episode_id"):
                    ep = conn.execute("SELECT conversation_id, summary FROM episodes WHERE id=?",
                                      (r["source_episode_id"],)).fetchone()
                    if ep:
                        r["source_conversation_id"] = ep["conversation_id"]
                        r["source_summary"] = ep["summary"]
            return self._json(rows)
        finally:
            conn.close()

    def memory_detail(self, mid):
        conn = self._conn()
        try:
            m = memory.get_memory(conn, mid)
            if not m:
                return self._error("记忆不存在", 404)
            if m.get("source_episode_id"):
                ep = conn.execute("SELECT * FROM episodes WHERE id=?", (m["source_episode_id"],)).fetchone()
                if ep:
                    m["episode"] = dict(ep)
                    conv = conn.execute("SELECT id, title, type FROM conversations WHERE id=?",
                                        (ep["conversation_id"],)).fetchone()
                    if conv:
                        m["conversation"] = dict(conv)
            return self._json(m)
        finally:
            conn.close()

    def update_memory(self, mid, data):
        conn = self._conn()
        try:
            m = memory.update_memory(conn, mid, data)
            return self._json(m or {"ok": False})
        finally:
            conn.close()

    def delete_memory(self, mid):
        conn = self._conn()
        try:
            memory.delete_memory(conn, mid)
            return self._json({"ok": True})
        finally:
            conn.close()

    def review_memory(self, mid, data):
        conn = self._conn()
        try:
            memory.review_memory(conn, mid, data.get("status", "approved"))
            return self._json({"ok": True})
        finally:
            conn.close()

    def extract_memories(self, data):
        conn = self._conn()
        try:
            conv_id = data.get("conversation_id")
            limit = int(data.get("limit", 200))
            if conv_id:
                eps = conn.execute(
                    "SELECT id FROM episodes WHERE conversation_id=? AND has_self=1 ORDER BY start_ts_ms DESC LIMIT ?",
                    (conv_id, limit)).fetchall()
            else:
                eps = conn.execute(
                    "SELECT id FROM episodes WHERE has_self=1 ORDER BY importance DESC LIMIT ?", (limit,)).fetchall()
            total = 0
            for ep in eps:
                total += len(memory.extract_episode_memories(conn, ep["id"]))
            return self._json({"ok": True, "episodes": len(eps), "memories": total})
        finally:
            conn.close()

    def distill_memories(self, data):
        settings = config.load_settings()
        if not settings.get("api_key"):
            return self._error("尚未配置 API Key", 400, code="NO_API_KEY")
        conv_id = data.get("conversation_id")
        limit = int(data.get("limit", 20))
        conn = self._conn()
        try:
            if conv_id:
                res = memory.distill_conversation_with_llm(conn, int(conv_id), settings, limit)
            else:
                convs = conn.execute(
                    "SELECT id FROM conversations ORDER BY message_count DESC LIMIT 10").fetchall()
                res = {"episodes": 0, "memories": 0, "errors": 0}
                for c in convs:
                    r = memory.distill_conversation_with_llm(conn, c["id"], settings, limit=5)
                    for k in res:
                        res[k] += r[k]
            return self._json({"ok": True, **res})
        finally:
            conn.close()

    # ------------------------------------------------------------ episodes
    def list_episodes(self, query):
        conn = self._conn()
        try:
            conv_id = query.get("conversation_id")
            limit = min(int(query.get("limit", 100)), 300)
            if conv_id:
                rows = conn.execute(
                    "SELECT * FROM episodes WHERE conversation_id=? ORDER BY start_ts_ms DESC LIMIT ?",
                    (int(conv_id), limit)).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM episodes ORDER BY importance DESC LIMIT ?", (limit,)).fetchall()
            return self._json([dict(r) for r in rows])
        finally:
            conn.close()

    def episode_detail(self, eid):
        conn = self._conn()
        try:
            ep = conn.execute("SELECT * FROM episodes WHERE id=?", (eid,)).fetchone()
            if not ep:
                return self._error("片段不存在", 404)
            d = dict(ep)
            conv = conn.execute("SELECT id, title, type FROM conversations WHERE id=?",
                                (ep["conversation_id"],)).fetchone()
            d["conversation"] = dict(conv) if conv else None
            ids = json.loads(ep["message_ids_json"] or "[]")
            msgs = []
            for ext_id in ids[:200]:
                m = conn.execute(
                    """SELECT m.*, COALESCE(p.canonical_name,'') AS sender_name FROM messages m
                       LEFT JOIN people p ON p.id=m.sender_person_id
                       WHERE m.external_message_id=?""", (ext_id,)).fetchone()
                if m:
                    msgs.append(dict(m))
            d["messages"] = msgs
            d["memories"] = [dict(r) for r in conn.execute(
                "SELECT * FROM memories WHERE source_episode_id=?", (eid,)).fetchall()]
            return self._json(d)
        finally:
            conn.close()

    # ------------------------------------------------------------ conversation personas
    def conversation_personas(self, query):
        conn = self._conn()
        try:
            conversation_id = query.get("conversation_id")
            rows = conversation_persona.list_personas(
                conn,
                int(conversation_id) if conversation_id else None,
                query.get("period") or None,
            )
            # 列表只返回导航和进度需要的元数据；完整 JSON/Markdown 由详情接口按需读取。
            for row in rows:
                row["has_profile"] = bool(row.get("profile_json"))
                row.pop("profile_json", None)
                row.pop("markdown_path", None)
            return self._json(rows)
        finally:
            conn.close()

    def conversation_persona_detail(self, persona_id: int):
        conn = self._conn()
        try:
            detail = conversation_persona.persona_detail(conn, persona_id)
            if detail is None:
                return self._error("未找到这条聊天分层人格结果", 404, code="NOT_FOUND")
            return self._json(detail)
        finally:
            conn.close()

    def hierarchical_retrieval(self, data):
        conversation_id = data.get("conversation_id")
        query = str(data.get("query") or "").strip()
        if not conversation_id or not query:
            return self._error("缺少 conversation_id 或 query")
        live_context = data.get("live_context")
        if live_context is not None and not isinstance(live_context, list):
            return self._error("live_context 必须是消息数组")
        settings = config.load_settings()
        conn = self._conn()
        try:
            runtime = conversation_persona.runtime_personas(
                conn,
                settings,
                int(conversation_id),
                str(data.get("period") or "current"),
                live_context or [],
            )
            references = conversation_persona.hierarchical_retrieve(
                conn,
                settings,
                int(conversation_id),
                str(data.get("period") or "current"),
                runtime.get("state"),
                query,
            )
            references = conversation_persona.sanitize_references(
                conn, int(conversation_id), references
            )
            conversation = runtime.get("conversation") or {}
            state = runtime.get("state") or {}
            return self._json({
                "ok": True,
                "conversation": {
                    key: conversation.get(key) for key in (
                        "id", "period", "summary", "relationship_posture",
                        "voice_rules", "markdown"
                    )
                } if conversation else None,
                "state": {
                    key: state.get(key) for key in (
                        "id", "label", "segment_index", "start_ts_ms", "end_ts_ms",
                        "summary", "markdown"
                    )
                } if state else None,
                "references": references,
            })
        finally:
            conn.close()

    def distill_conversation_personas(self, data):
        settings = config.load_settings()
        if not settings.get("api_key"):
            return self._error("尚未配置 API Key", 400, code="NO_API_KEY")
        all_conversations = bool(data.get("all_conversations"))
        conversation_id = data.get("conversation_id")
        if not all_conversations and not conversation_id:
            return self._error("请选择一个聊天，或选择全部聊天")
        ok = self.conversation_persona_manager.start(
            settings,
            conversation_id=int(conversation_id) if conversation_id else None,
            period=str(data.get("period") or "current"),
            all_conversations=all_conversations,
            all_periods=bool(data.get("all_periods")),
            api_concurrency=conversation_persona.clamp_api_concurrency(
                data.get("api_concurrency"),
                settings.get("conversation_persona_api_concurrency", 4),
            ),
        )
        return self._json({"started": ok, "state": self.conversation_persona_manager.state})

    # ------------------------------------------------------------ persona
    def persona_files(self):
        out = []
        for p in sorted(config.PERSONA_DIR.glob("*.md")):
            out.append({"name": p.name, "path": str(p),
                        "content": p.read_text(encoding="utf-8", errors="replace")[:20000]})
        stats_path = config.PERSONA_DIR / "persona_stats.json"
        stats = None
        if stats_path.exists():
            try:
                stats = json.loads(stats_path.read_text(encoding="utf-8"))
            except Exception:
                pass
        profile = None
        profile_path = config.PERSONA_DIR / "profile.json"
        if profile_path.exists():
            try:
                profile = json.loads(profile_path.read_text(encoding="utf-8"))
            except Exception:
                pass
        style_stats = None
        style_path = config.PERSONA_DIR / "style_stats.json"
        if style_path.exists():
            try:
                style_stats = json.loads(style_path.read_text(encoding="utf-8"))
            except Exception:
                pass
        return self._json({"files": out, "stats": stats, "profile": profile,
                           "style_stats": style_stats, "corrections": distill.load_corrections()})

    def embed_build(self, data):
        settings = config.load_settings()
        if indexer.embedding_mode(settings) == "off":
            return self._error("请先在「设置」选择向量模式（本地哈希 或 API embedding）", 400)
        types = data.get("object_types") or ["episode", "memory"]
        ok = self.embed_manager.start(settings, object_types=tuple(types),
                                      force=bool(data.get("force", False)))
        return self._json({"started": ok, "state": self.embed_manager.state})

    def embed_test(self, data):
        settings = config.load_settings()
        for k in ("embedding_model", "embedding_base_url"):
            if k in data:
                settings[k] = data[k]
        if data.get("embedding_api_key") and "*" not in data["embedding_api_key"]:
            settings["embedding_api_key"] = data["embedding_api_key"].strip()
        if indexer.embedding_mode(settings) == "local":
            return self._json({"ok": True, "dim": 512,
                               "message": "本地哈希向量可用（维度 512，离线运行）"})
        res = indexer.test_embedding(settings)
        return self._json(res, 200 if res["ok"] else 400)

    def distill_persona(self, data):
        settings = config.load_settings()
        if not settings.get("api_key"):
            return self._error("尚未配置 API Key", 400, code="NO_API_KEY")
        ok = self.distill_manager.start(
            settings,
            max_messages=int(data.get("max_messages", 3000)),
            max_chars=int(data.get("max_chars", 240000)),
            batch_chars=int(data.get("batch_chars", 24000)),
        )
        return self._json({"started": ok, "state": self.distill_manager.state})

    def persona_rebuild(self, data):
        settings = config.load_settings()
        conn = self._conn()
        try:
            with self._persona_lock:
                if data.get("llm"):
                    if not settings.get("api_key"):
                        return self._error("尚未配置 API Key", 400, code="NO_API_KEY")
                    res = persona.refine_with_llm(conn, settings)
                    if not res.get("ok"):
                        return self._error(res["message"], 400, code="LLM_ERROR")
                    written = persona.build_markdown(conn)
                    return self._json({"ok": True, "llm": res, "files": list(written.keys())})
                written = persona.build_markdown(conn)
                return self._json({"ok": True, "files": list(written.keys())})
        finally:
            conn.close()
