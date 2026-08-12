"""聊天分层人格：时期范围、状态片段、AI 蒸馏、运行时路由和分层检索。

这个模块对外只暴露少量高层函数；消息窗口选择、模型协议、持久化和检索细节均封装在此处。
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import threading
from concurrent.futures import Executor, ThreadPoolExecutor, as_completed
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path
from typing import Callable

from . import config, db, distill, indexer, llm

MAX_SEGMENTS = 10
MAX_MESSAGES_PER_SEGMENT = 100
MAX_DETAIL_MARKDOWN_CHARS = 200_000
MAX_DETAIL_JSON_CHARS = 1_000_000
_STATE_CACHE: dict[tuple[int, str, str], tuple[int, dict]] = {}
_STATE_CACHE_LOCK = threading.Lock()


def clamp_api_concurrency(value, default: int = 4) -> int:
    """聊天人格蒸馏允许的显式 API 并发范围。"""
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        parsed = int(default)
    return max(1, min(parsed, 1000))


def _safe_period(period: str | None) -> str:
    value = str(period or "current").strip()
    return value if re.fullmatch(r"(?:current|\d{4}(?:-\d{4})?)", value) else "current"


def period_bounds(period: str | None) -> tuple[int | None, int | None]:
    """把时期标识解析为闭区间毫秒时间戳；current 表示不限制历史范围。"""
    value = _safe_period(period)
    if value == "current":
        return None, None
    years = [int(part) for part in value.split("-")]
    start_year, end_year = years[0], years[-1]
    if end_year < start_year:
        start_year, end_year = end_year, start_year
    start = datetime(start_year, 1, 1).timestamp()
    end = datetime(end_year + 1, 1, 1).timestamp() - 0.001
    return int(start * 1000), int(end * 1000)


def available_periods() -> list[str]:
    """返回全局人格中可选择的时期，去重并始终保留 current。"""
    values = ["current"]
    path = config.PERSONA_DIR / "profile.json"
    try:
        profile = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        profile = {}
    for item in profile.get("period_personas") or []:
        period = _safe_period(item.get("period")) if isinstance(item, dict) else "current"
        if period not in values:
            values.append(period)
    return values


def messages_for_period(conn, conversation_id: int, period: str | None) -> list[dict]:
    start_ms, end_ms = period_bounds(period)
    sql = """SELECT m.*, COALESCE(p.canonical_name,'') AS sender_name
             FROM messages m LEFT JOIN people p ON p.id=m.sender_person_id
             WHERE m.conversation_id=? AND m.message_kind!='system_event'
               AND COALESCE(m.display_text, m.plain_text, '')!=''"""
    args: list[object] = [int(conversation_id)]
    if start_ms is not None:
        sql += " AND m.ts_ms>=?"
        args.append(start_ms)
    if end_ms is not None:
        sql += " AND m.ts_ms<=?"
        args.append(end_ms)
    sql += " ORDER BY m.ts_ms, m.id"
    return [dict(row) for row in conn.execute(sql, args).fetchall()]


def plan_state_segments(messages: list[dict]) -> dict:
    """生成 1–10 个窗口，每个窗口最多 100 条，并返回明确的覆盖信息。"""
    rows = list(messages or [])
    count = len(rows)
    if not count:
        return {"segments": [], "source_count": 0, "covered_count": 0, "coverage": 0.0,
                "sampling": "empty"}
    if count <= MAX_SEGMENTS * MAX_MESSAGES_PER_SEGMENT:
        segments = [rows[offset:offset + MAX_MESSAGES_PER_SEGMENT]
                    for offset in range(0, count, MAX_MESSAGES_PER_SEGMENT)]
        sampling = "complete"
    else:
        max_start = count - MAX_MESSAGES_PER_SEGMENT
        starts = [round(index * max_start / (MAX_SEGMENTS - 1)) for index in range(MAX_SEGMENTS)]
        segments = [rows[start:start + MAX_MESSAGES_PER_SEGMENT] for start in starts]
        sampling = "evenly_distributed_windows"
    covered = sum(len(segment) for segment in segments)
    return {
        "segments": segments,
        "source_count": count,
        "covered_count": covered,
        "coverage": round(covered / count, 6),
        "sampling": sampling,
    }


def _json_completion(settings: dict, system: str, user: str, max_tokens: int = 1800) -> dict:
    raw = llm.chat(
        settings,
        [{"role": "system", "content": system}, {"role": "user", "content": user}],
        temperature=0.2,
        max_tokens=max_tokens,
        json_mode=True,
    )
    return distill.parse_json_payload(raw)


def _slug(value: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9\u4e00-\u9fff]+", "-", value or "state").strip("-")
    return cleaned[:32] or "state"


def _scope_dir(conversation_id: int, period: str) -> Path:
    digest = hashlib.sha256(f"conversation:{int(conversation_id)}".encode()).hexdigest()[:16]
    return config.CONVERSATION_PERSONAS_DIR / digest / _safe_period(period)


def _redaction_terms(conn, conversation_id: int) -> tuple[str, ...]:
    terms = list(distill.load_redaction_terms())
    conv = conn.execute("SELECT title FROM conversations WHERE id=?", (conversation_id,)).fetchone()
    if conv and conv["title"]:
        terms.append(str(conv["title"]))
    rows = conn.execute(
        """SELECT p.canonical_name, cm.display_name FROM conversation_members cm
           LEFT JOIN people p ON p.id=cm.person_id WHERE cm.conversation_id=?""",
        (conversation_id,),
    ).fetchall()
    for row in rows:
        terms.extend(str(value) for value in row if value and len(str(value).strip()) >= 2)
    return tuple(dict.fromkeys(term.strip() for term in terms if term and term.strip()))


def _sanitize(value, terms: tuple[str, ...]):
    if isinstance(value, dict):
        return {str(key)[:80]: _sanitize(item, terms) for key, item in value.items()}
    if isinstance(value, list):
        return [_sanitize(item, terms) for item in value[:30]]
    if isinstance(value, str):
        text = distill.redact_text(value, terms)
        text = re.sub(r"(?<!\d)\d{5,}(?!\d)", "[账号已隐去]", text)
        return text[:2000]
    if isinstance(value, (int, float, bool)) or value is None:
        return value
    return str(value)[:500]


def _dialogue_text(segment: list[dict], terms: tuple[str, ...] = ()) -> str:
    lines = []
    for row in segment:
        who = "我" if row.get("is_self") else "对方/群成员"
        text = str(row.get("display_text") or row.get("plain_text") or "").strip()
        text = distill.redact_text(text, terms)
        text = re.sub(r"(?<!\d)\d{5,}(?!\d)", "[账号已隐去]", text)
        if text:
            lines.append(f"{who}：{text[:280]}")
    return "\n".join(lines)


def _render_state_markdown(index: int, profile: dict, segment: list[dict]) -> str:
    def bullets(key: str) -> str:
        values = profile.get(key) or []
        if isinstance(values, str):
            values = [values]
        return "\n".join(f"- {value}" for value in values) or "- 材料不足"
    def expression_guidance() -> str:
        values = profile.get("expression_guidance") or []
        if isinstance(values, dict):
            values = [values]
        lines = []
        for item in values:
            if not isinstance(item, dict):
                if str(item).strip():
                    lines.append(f"- {item}")
                continue
            pattern = str(item.get("pattern") or "表达模式").strip()
            contexts = item.get("contexts") or []
            if isinstance(contexts, str):
                contexts = [contexts]
            detail = []
            if contexts:
                detail.append("场景：" + "、".join(str(value) for value in contexts))
            if item.get("frequency"):
                detail.append("频率：" + str(item["frequency"]))
            if item.get("variation"):
                detail.append("变化规则：" + str(item["variation"]))
            lines.append(f"- {pattern}" + ("（" + "；".join(detail) + "）" if detail else ""))
        return "\n".join(lines) or "- 材料不足"
    start = segment[0].get("local_date") or segment[0].get("ts_ms") if segment else ""
    end = segment[-1].get("local_date") or segment[-1].get("ts_ms") if segment else ""
    return f"""# 状态人格 {index:02d} · {profile.get('label') or '未命名状态'}

> 本文件为 AI 从脱敏行为证据中蒸馏的说话与互动规则，不保存联系人事实或原句。

- 来源范围：{start} — {end}
- 来源消息：{len(segment)} 条
- 置信度：{profile.get('confidence', '')}

## 状态摘要

{profile.get('summary') or '材料不足'}

## 进入信号

{bullets('activation_signals')}

## 说话方式

{bullets('voice_rules')}

## 表达使用条件

{expression_guidance()}

## 互动规则

{bullets('interaction_rules')}

## 避免

{bullets('avoid')}
"""


def _render_conversation_markdown(profile: dict, coverage: dict) -> str:
    def bullets(key: str) -> str:
        values = profile.get(key) or []
        if isinstance(values, str):
            values = [values]
        return "\n".join(f"- {value}" for value in values) or "- 材料不足"
    expression_rules = profile.get("expression_guidance") or []
    if isinstance(expression_rules, dict):
        expression_rules = [expression_rules]
    expression_lines = []
    for item in expression_rules:
        if isinstance(item, dict):
            contexts = item.get("contexts") or []
            if isinstance(contexts, str):
                contexts = [contexts]
            detail = []
            if contexts:
                detail.append("场景：" + "、".join(str(value) for value in contexts))
            if item.get("frequency"):
                detail.append("频率：" + str(item["frequency"]))
            if item.get("variation"):
                detail.append("变化规则：" + str(item["variation"]))
            expression_lines.append(
                "- " + str(item.get("pattern") or "表达模式")
                + ("（" + "；".join(detail) + "）" if detail else "")
            )
        elif str(item).strip():
            expression_lines.append(f"- {item}")
    return f"""# 聊天子人格

> 本文件描述某一时期在这个聊天里的关系姿态与表达方式。内容已经脱敏，不应被当作当前聊天对象的事实。

- 原始消息：{coverage['source_count']} 条
- 覆盖消息：{coverage['covered_count']} 条
- 状态片段：{len(coverage['segments'])} 个
- 覆盖率：{coverage['coverage']:.2%}
- 取样方式：{coverage['sampling']}
- 置信度：{profile.get('confidence', '')}

## 总体特点

{profile.get('summary') or '材料不足'}

## 关系姿态

{bullets('relationship_posture')}

## 表达规则

{bullets('voice_rules')}

## 表达使用条件

{"\n".join(expression_lines) or "- 材料不足"}

## 状态切换规律

{bullets('state_routing_rules')}

## 边界

{bullets('boundaries')}
"""


class ConversationPersonaService:
    """蒸馏和读取聊天分层人格的单一高层接口。"""

    def __init__(self, conn, settings: dict, *, completer: Callable | None = None,
                 root: Path | None = None, request_executor: Executor | None = None):
        self.conn = conn
        self.settings = settings
        self.completer = completer
        self.root = root
        self.request_executor = request_executor

    def _complete(self, system: str, user: str, max_tokens: int = 1800) -> dict:
        if self.completer:
            try:
                return self.completer(system, user, max_tokens)
            except TypeError:
                return self.completer(system, user)
        return _json_completion(self.settings, system, user, max_tokens)

    def _analyze_state(self, conv_type: str, period: str, index: int,
                       segment: list[dict], terms: tuple[str, ...]) -> dict:
        payload = self._complete(
            """你是聊天行为分析器。只总结“我”的行为、语气、关系姿态和状态触发条件。
不得输出姓名、账号、地点、链接、具体事件、私密事实或来源原句；不得把对方事实写进人格。
状态标签应从真实互动中归纳，例如项目开发、正经讨论、日常闲聊、亲密、调情等，不受示例限制。
表达模式只能作为带触发场景的可选素材；请记录需要变化、避免连续复用的规则，不要把某个词或短句写成每轮必须输出的口头禅。
只输出 JSON：{"label":"短标签","summary":"行为摘要","activation_signals":["..."],
"voice_rules":["..."],"interaction_rules":["..."],"expression_guidance":[{"pattern":"...","contexts":["..."],"frequency":"低/中/高","variation":"..."}],"avoid":["..."],"search_terms":["..."],"confidence":0.0}""",
            f"时期：{period}\n聊天类型：{conv_type}\n连续消息窗口：\n{_dialogue_text(segment, terms)}",
        )
        profile = _sanitize(payload, terms)
        return {"index": index, "segment": segment, "profile": profile}

    def distill(self, conversation_id: int, period: str | None = None,
                *, cancelled: Callable[[], bool] | None = None,
                progress: Callable[[dict], None] | None = None) -> dict:
        period = _safe_period(period)
        conv = self.conn.execute(
            "SELECT id, title, type FROM conversations WHERE id=?", (int(conversation_id),)
        ).fetchone()
        if not conv:
            raise ValueError("聊天不存在")
        messages = messages_for_period(self.conn, int(conversation_id), period)
        plan = plan_state_segments(messages)
        if not plan["segments"]:
            raise ValueError("这个聊天在所选时期没有可蒸馏消息")
        terms = _redaction_terms(self.conn, int(conversation_id))
        out_dir = self.root or _scope_dir(int(conversation_id), period)
        states_dir = out_dir / "states"
        states_dir.mkdir(parents=True, exist_ok=True)
        analyses = []
        segments = list(enumerate(plan["segments"], 1))
        if progress:
            progress({"phase": "distilling_state", "segment": 0, "segments": len(segments),
                      "message": f"已提交 {len(segments)} 个状态片段请求"})
        if self.request_executor:
            futures = {
                self.request_executor.submit(
                    self._analyze_state, str(conv["type"]), period, index, segment, terms
                ): index
                for index, segment in segments
            }
            for completed, future in enumerate(as_completed(futures), 1):
                if cancelled and cancelled():
                    for pending in futures:
                        pending.cancel()
                    raise InterruptedError("已取消聊天人格蒸馏")
                analyses.append(future.result())
                if progress:
                    progress({"phase": "distilling_state", "segment": completed,
                              "segments": len(segments),
                              "message": f"已完成状态片段 {completed}/{len(segments)}"})
        else:
            for index, segment in segments:
                if cancelled and cancelled():
                    raise InterruptedError("已取消聊天人格蒸馏")
                analyses.append(self._analyze_state(str(conv["type"]), period, index, segment, terms))
                if progress:
                    progress({"phase": "distilling_state", "segment": index,
                              "segments": len(segments),
                              "message": f"已完成状态片段 {index}/{len(segments)}"})

        state_records = []
        for analysis in sorted(analyses, key=lambda item: item["index"]):
            index = analysis["index"]
            segment = analysis["segment"]
            profile = analysis["profile"]
            label = str(profile.get("label") or f"状态{index}")[:40]
            markdown = _render_state_markdown(index, profile, segment)
            path = states_dir / f"{index:02d}-{_slug(label)}.md"
            path.write_text(markdown, encoding="utf-8")
            state_records.append({
                "segment_index": index,
                "label": label,
                "start_ts_ms": segment[0].get("ts_ms"),
                "end_ts_ms": segment[-1].get("ts_ms"),
                "source_message_ids": [int(row["id"]) for row in segment],
                "profile": profile,
                "markdown_path": str(path),
                "search_text": " ".join(str(value) for value in (
                    [label, profile.get("summary", "")] + list(profile.get("search_terms") or [])
                    + list(profile.get("activation_signals") or [])
                )),
            })
        if cancelled and cancelled():
            raise InterruptedError("已取消聊天人格蒸馏")
        if progress:
            progress({"phase": "synthesizing_conversation", "segment": len(state_records),
                      "segments": len(state_records), "message": "正在综合聊天子人格"})
        state_summaries = [{
            "label": state["label"],
            "summary": state["profile"].get("summary"),
            "activation_signals": state["profile"].get("activation_signals"),
            "voice_rules": state["profile"].get("voice_rules"),
            "expression_guidance": state["profile"].get("expression_guidance"),
        } for state in state_records]
        synthesis_system = """你是聊天子人格综合器。根据多个已脱敏状态画像，总结这个时期、这个聊天中稳定的互动方式。
不输出联系人身份、具体事实、来源原句或可识别细节。表达模式必须保留触发场景与变化规则，不得将某个短语定义为每轮必用。只输出 JSON：
{"summary":"...","relationship_posture":["..."],"voice_rules":["..."],"expression_guidance":[{"pattern":"...","contexts":["..."],"frequency":"低/中/高","variation":"..."}],
"state_routing_rules":["..."],"boundaries":["..."],"confidence":0.0}"""
        synthesis_user = json.dumps(
            {"period": period, "chat_type": conv["type"], "states": state_summaries},
            ensure_ascii=False,
        )
        if self.request_executor:
            synthesis_payload = self.request_executor.submit(
                self._complete, synthesis_system, synthesis_user
            ).result()
        else:
            synthesis_payload = self._complete(synthesis_system, synthesis_user)
        conversation_profile = _sanitize(synthesis_payload, terms)
        out_dir.mkdir(parents=True, exist_ok=True)
        conversation_path = out_dir / "conversation.md"
        conversation_path.write_text(_render_conversation_markdown(conversation_profile, plan), encoding="utf-8")
        start_ms, end_ms = period_bounds(period)
        now = db.now_str()
        self.conn.execute(
            """INSERT INTO conversation_personas
               (conversation_id, period, period_start_ms, period_end_ms, profile_json, markdown_path,
                source_message_count, covered_message_count, segment_count, model, created_at, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(conversation_id, period) DO UPDATE SET
                 period_start_ms=excluded.period_start_ms, period_end_ms=excluded.period_end_ms,
                 profile_json=excluded.profile_json, markdown_path=excluded.markdown_path,
                 source_message_count=excluded.source_message_count,
                 covered_message_count=excluded.covered_message_count,
                 segment_count=excluded.segment_count, model=excluded.model, updated_at=excluded.updated_at""",
            (int(conversation_id), period, start_ms, end_ms,
             json.dumps(conversation_profile, ensure_ascii=False), str(conversation_path),
             plan["source_count"], plan["covered_count"], len(state_records),
             self.settings.get("chat_model", ""), now, now),
        )
        parent = self.conn.execute(
            "SELECT id FROM conversation_personas WHERE conversation_id=? AND period=?",
            (int(conversation_id), period),
        ).fetchone()["id"]
        self.conn.execute("DELETE FROM state_personas WHERE conversation_persona_id=?", (parent,))
        for state in state_records:
            self.conn.execute(
                """INSERT INTO state_personas
                   (conversation_persona_id, segment_index, label, start_ts_ms, end_ts_ms,
                    source_message_ids_json, profile_json, markdown_path, search_text, created_at, updated_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (parent, state["segment_index"], state["label"], state["start_ts_ms"], state["end_ts_ms"],
                 json.dumps(state["source_message_ids"], ensure_ascii=False),
                 json.dumps(state["profile"], ensure_ascii=False), state["markdown_path"],
                 state["search_text"], now, now),
            )
        manifest = {
            "conversation_id": int(conversation_id), "period": period,
            "source_message_count": plan["source_count"],
            "covered_message_count": plan["covered_count"], "coverage": plan["coverage"],
            "sampling": plan["sampling"], "segment_count": len(state_records),
            "segments": [{key: state[key] for key in (
                "segment_index", "label", "start_ts_ms", "end_ts_ms", "source_message_ids", "markdown_path"
            )} for state in state_records],
            "updated_at": now,
        }
        (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        self.conn.commit()
        return {"ok": True, **manifest, "conversation_markdown": str(conversation_path)}


def load_bundle(conn, conversation_id: int, period: str | None) -> dict | None:
    row = conn.execute(
        "SELECT * FROM conversation_personas WHERE conversation_id=? AND period=?",
        (int(conversation_id), _safe_period(period)),
    ).fetchone()
    if not row:
        return None
    conversation = dict(row)
    try:
        conversation["profile"] = json.loads(conversation.get("profile_json") or "{}")
    except Exception:
        conversation["profile"] = {}
    states = []
    for state_row in conn.execute(
        "SELECT * FROM state_personas WHERE conversation_persona_id=? ORDER BY segment_index", (row["id"],)
    ).fetchall():
        state = dict(state_row)
        try:
            state["profile"] = json.loads(state.get("profile_json") or "{}")
            state["source_message_ids"] = json.loads(state.get("source_message_ids_json") or "[]")
        except Exception:
            state["profile"], state["source_message_ids"] = {}, []
        states.append(state)
    return {"conversation": conversation, "states": states}


def _context_text(live_context: list[dict] | None) -> str:
    return "\n".join(
        f"{'我' if row.get('speaker') == 'self' or row.get('is_self') else '对方/群成员'}："
        f"{str(row.get('content') or row.get('display_text') or '')[:300]}"
        for row in (live_context or []) if isinstance(row, dict)
    )


def select_state(conn, settings: dict, conversation_id: int, period: str | None,
                 live_context: list[dict] | None, *, completer: Callable | None = None) -> dict | None:
    bundle = load_bundle(conn, conversation_id, period)
    states = bundle["states"] if bundle else []
    if not states:
        return None
    if len(states) == 1:
        return states[0]
    context = _context_text(live_context)
    signature = hashlib.sha256(context.encode("utf-8")).hexdigest()[:20]
    key = (int(conversation_id), _safe_period(period), signature)
    with _STATE_CACHE_LOCK:
        cached = _STATE_CACHE.get(key)
    if cached:
        state_id = cached[1].get("id")
        return next((state for state in states if state["id"] == state_id), None)
    selected = None
    if context and (completer or settings.get("api_key")):
        candidates = [{"id": state["id"], "label": state.get("label"),
                       "summary": state.get("profile", {}).get("summary"),
                       "signals": state.get("profile", {}).get("activation_signals")}
                      for state in states]
        try:
            if completer:
                result = completer(
                    "根据最新聊天语境，从候选状态中选择最匹配的一项。只输出 JSON：{\"state_id\":1,\"reason\":\"...\"}",
                    json.dumps({"context": context, "candidates": candidates}, ensure_ascii=False),
                )
            else:
                result = _json_completion(
                    settings,
                    "根据最新聊天语境，从候选状态中选择最匹配的一项。只输出 JSON：{\"state_id\":1,\"reason\":\"...\"}",
                    json.dumps({"context": context, "candidates": candidates}, ensure_ascii=False),
                    220,
                )
            wanted = int(result.get("state_id"))
            selected = next((state for state in states if state["id"] == wanted), None)
        except Exception:
            selected = None
    if selected is None:
        tokens = indexer.split_query(context)
        scored = []
        for state in states:
            haystack = str(state.get("search_text") or "").lower()
            score = sum(1 for token in tokens if token.lower() in haystack)
            scored.append((score, state.get("end_ts_ms") or 0, state))
        selected = max(scored, key=lambda item: (item[0], item[1]))[2]
    with _STATE_CACHE_LOCK:
        _STATE_CACHE[key] = (int(datetime.now().timestamp()), {"id": selected["id"]})
        if len(_STATE_CACHE) > 300:
            for old_key in list(_STATE_CACHE)[:100]:
                _STATE_CACHE.pop(old_key, None)
    return selected


def runtime_personas(conn, settings: dict, conversation_id: int, period: str | None,
                     live_context: list[dict] | None) -> dict:
    bundle = load_bundle(conn, conversation_id, period)
    if not bundle:
        return {"conversation": None, "state": None}
    state = select_state(conn, settings, conversation_id, period, live_context)
    conversation = bundle["conversation"]
    for item in (conversation, state):
        if not item:
            continue
        path = Path(str(item.get("markdown_path") or ""))
        try:
            item["markdown"] = path.read_text(encoding="utf-8")[:7000]
        except Exception:
            item["markdown"] = ""
    return {"conversation": conversation, "state": state}


def _keyword_score(text: str, query: str) -> float:
    tokens = indexer.split_query(query)
    if not tokens:
        return 0.05
    lower = (text or "").lower()
    hits = [token for token in tokens if token.lower() in lower]
    if not hits:
        return 0.0
    return sum(1.0 + min(1.5, lower.count(token.lower()) * 0.2) for token in hits) / len(tokens)


def _scope_candidates(conn, conversation_id: int, start_ms: int | None, end_ms: int | None,
                      query: str, *, message_ids: list[int] | None = None) -> list[dict]:
    candidates = []
    args: list[object] = [int(conversation_id)]
    sql = """SELECT id, ts_ms, display_text, semantic_text, is_self FROM messages
             WHERE conversation_id=? AND message_kind!='system_event'"""
    if message_ids is not None:
        if not message_ids:
            return []
        placeholders = ",".join("?" for _ in message_ids)
        sql += f" AND id IN ({placeholders})"
        args.extend(int(value) for value in message_ids)
    if start_ms is not None:
        sql += " AND ts_ms>=?"
        args.append(start_ms)
    if end_ms is not None:
        sql += " AND ts_ms<=?"
        args.append(end_ms)
    for row in conn.execute(sql, args).fetchall():
        text = str(row["semantic_text"] or row["display_text"] or "")
        score = _keyword_score(text, query)
        if score > 0:
            candidates.append({"kind": "message", "id": row["id"], "text": text,
                               "ts_ms": row["ts_ms"], "is_self": bool(row["is_self"]),
                               "keyword_score": score, "vector_score": 0.0})
    ep_args: list[object] = [int(conversation_id)]
    ep_sql = "SELECT * FROM episodes WHERE conversation_id=?"
    if start_ms is not None:
        ep_sql += " AND end_ts_ms>=?"
        ep_args.append(start_ms)
    if end_ms is not None:
        ep_sql += " AND start_ts_ms<=?"
        ep_args.append(end_ms)
    episodes = [dict(row) for row in conn.execute(ep_sql, ep_args).fetchall()]
    # episodes 保存的是导出侧消息 ID，而 State Persona 保存 SQLite 消息 ID；
    # 两种 ID 空间不能直接相交，状态范围用已记录的起止时间约束。
    for episode in episodes:
        text = str(episode.get("summary") or "")
        score = _keyword_score(text + " " + str(episode.get("topic_tags_json") or ""), query)
        if score > 0:
            candidates.append({"kind": "episode", "id": episode["id"], "text": text,
                               "ts_ms": episode.get("end_ts_ms"), "keyword_score": score,
                               "vector_score": 0.0})
        memories = conn.execute("SELECT * FROM memories WHERE source_episode_id=?", (episode["id"],)).fetchall()
        for memory in memories:
            text = str(memory["content"] or "")
            score = _keyword_score(text, query) + float(memory["importance"] or 0) * 0.15
            if score > 0:
                candidates.append({"kind": "memory", "id": memory["id"], "text": text,
                                   "ts_ms": episode.get("end_ts_ms"), "keyword_score": score,
                                   "vector_score": 0.0})
    return candidates


def _add_vector_scores(conn, settings: dict, query: str, candidates: list[dict]) -> None:
    if not candidates or not indexer.embedding_ready(settings):
        return
    try:
        vectorizer = indexer.get_vectorizer(settings)
        query_vector = vectorizer.embed_texts([query])[0]
        for kind in ("episode", "memory"):
            wanted = {item["id"] for item in candidates if item["kind"] == kind}
            if not wanted:
                continue
            hits = indexer.vector_search(conn, kind, query_vector, vectorizer.model, top_k=100)
            scores = {hit["object_id"]: hit["score"] for hit in hits if hit["object_id"] in wanted}
            for item in candidates:
                if item["kind"] == kind:
                    item["vector_score"] = scores.get(item["id"], 0.0)
    except Exception:
        return


def _rank_scope(candidates: list[dict], weight: float, limit: int) -> list[dict]:
    if not candidates:
        return []
    maximum = max((item["keyword_score"] + item["vector_score"] for item in candidates), default=1) or 1
    for item in candidates:
        combined = item["keyword_score"] + item["vector_score"]
        item["score"] = round(weight * combined / maximum, 4)
    candidates.sort(key=lambda item: (-item["score"], -(item.get("ts_ms") or 0)))
    seen = set()
    selected_texts = []
    out = []
    for item in candidates:
        text = re.sub(r"\s+", " ", str(item["text"] or "")).strip().casefold()
        fingerprint = re.sub(r"\s+", "", text)[:120]
        if not fingerprint or fingerprint in seen:
            continue
        if any(SequenceMatcher(None, text, previous, autojunk=False).ratio() >= 0.92
               for previous in selected_texts):
            continue
        seen.add(fingerprint)
        selected_texts.append(text)
        out.append(item)
        if len(out) >= limit:
            break
    return out


def hierarchical_retrieve(conn, settings: dict, conversation_id: int, period: str | None,
                          state: dict | None, query: str) -> dict:
    """按状态 70% + 聊天时期 30% 分别召回，默认每层约 5 条。"""
    bundle = load_bundle(conn, conversation_id, period)
    conversation = bundle["conversation"] if bundle else {}
    start_ms = conversation.get("period_start_ms")
    end_ms = conversation.get("period_end_ms")
    state_candidates = _scope_candidates(
        conn, conversation_id,
        state.get("start_ts_ms") if state else start_ms,
        state.get("end_ts_ms") if state else end_ms,
        query,
        message_ids=state.get("source_message_ids") if state else [],
    ) if state else []
    period_candidates = _scope_candidates(conn, conversation_id, start_ms, end_ms, query)
    state_keys = {(item["kind"], item["id"]) for item in state_candidates}
    period_candidates = [item for item in period_candidates if (item["kind"], item["id"]) not in state_keys]
    _add_vector_scores(conn, settings, query, state_candidates)
    _add_vector_scores(conn, settings, query, period_candidates)
    state_limit = max(1, min(int(settings.get("hierarchical_state_results", 5)), 20))
    period_limit = max(1, min(int(settings.get("hierarchical_period_results", 5)), 20))
    state_results = _rank_scope(state_candidates, 0.7, state_limit)
    period_results = _rank_scope(period_candidates, 0.3, period_limit)
    for item in state_results:
        item["scope"] = "state"
    for item in period_results:
        item["scope"] = "conversation_period"
    return {"state": state_results, "conversation_period": period_results,
            "combined": sorted(state_results + period_results, key=lambda item: -item["score"])}


def sanitize_references(conn, conversation_id: int, references: dict) -> dict:
    terms = _redaction_terms(conn, conversation_id)
    out = {"state": [], "conversation_period": [], "combined": []}
    mapping = {}
    for scope in ("state", "conversation_period"):
        for item in references.get(scope) or []:
            clean = {**item, "text": _sanitize(str(item.get("text") or ""), terms)[:500]}
            out[scope].append(clean)
            mapping[(item.get("kind"), item.get("id"), scope)] = clean
    out["combined"] = sorted(out["state"] + out["conversation_period"], key=lambda item: -item["score"])
    return out


def _read_scoped_text(path_value: str | Path | None, root: Path, limit: int) -> str:
    """Read a generated artifact only when it resolves below the expected root."""
    if not path_value:
        return ""
    try:
        expected_root = Path(root).resolve()
        path = Path(path_value).resolve()
        path.relative_to(expected_root)
        if not path.is_file():
            return ""
        return path.read_text(encoding="utf-8", errors="replace")[:limit]
    except (OSError, RuntimeError, ValueError):
        return ""


def _parse_json(value, default):
    if isinstance(value, (dict, list)):
        return value
    try:
        parsed = json.loads(str(value or ""))
        return parsed if isinstance(parsed, type(default)) else default
    except (TypeError, ValueError, json.JSONDecodeError):
        return default


def _profile_markdown(title: str, profile: dict) -> str:
    """Render an arbitrary distilled profile as readable Markdown without losing fields."""
    lines = [f"# {title}", ""]

    def append_value(label: str, value, level: int = 2):
        heading = str(label or "详情").replace("_", " ")
        if isinstance(value, dict):
            lines.extend([f"{'#' * min(level, 4)} {heading}", ""])
            for key, item in value.items():
                append_value(str(key), item, level + 1)
            return
        if isinstance(value, list):
            lines.extend([f"{'#' * min(level, 4)} {heading}", ""])
            if not value:
                lines.extend(["- 暂无", ""])
                return
            for index, item in enumerate(value, 1):
                if isinstance(item, dict):
                    item_title = item.get("label") or item.get("name") or item.get("period") or f"条目 {index}"
                    lines.extend([f"{'#' * min(level + 1, 4)} {item_title}", ""])
                    for key, child in item.items():
                        append_value(str(key), child, level + 2)
                elif isinstance(item, list):
                    append_value(f"条目 {index}", item, level + 1)
                else:
                    lines.append(f"- {item}")
            lines.append("")
            return
        text = "暂无" if value is None or value == "" else str(value)
        lines.extend([f"- **{heading}**：{text}", ""])

    if profile:
        for key, value in profile.items():
            append_value(str(key), value)
    else:
        lines.append("暂无可用的结构化人格数据。")
    return "\n".join(lines).strip() + "\n"


def _period_persona_detail(period: str, persona_root: Path | None = None) -> dict:
    root = Path(persona_root or config.PERSONA_DIR)
    profile_text = _read_scoped_text(root / "profile.json", root, MAX_DETAIL_JSON_CHARS)
    profile = _parse_json(profile_text, {})
    safe_period = _safe_period(period)
    if safe_period == "current":
        markdown = ""
        source = ""
        for name in ("llm_persona.md", "core_persona.llm.md", "core_persona.md"):
            markdown = _read_scoped_text(root / name, root, MAX_DETAIL_MARKDOWN_CHARS)
            if markdown:
                source = name
                break
        if not markdown:
            markdown = _profile_markdown("当前总人格", profile)
            source = "profile.json"
        return {"title": "当前总人格", "period": safe_period, "source": source,
                "markdown": markdown, "profile": profile}

    selected = next(
        (item for item in profile.get("period_personas") or []
         if isinstance(item, dict) and str(item.get("period") or "").strip() == safe_period),
        {},
    )
    label = str(selected.get("label") or "").strip()
    title = f"时期总人格 · {safe_period}" + (f" · {label}" if label else "")
    return {"title": title, "period": safe_period, "source": "profile.json / period_personas",
            "markdown": _profile_markdown(title, selected), "profile": selected}


def persona_detail(conn, persona_id: int, *, root: Path | None = None,
                   persona_root: Path | None = None) -> dict | None:
    """Return every persisted result for one conversation-period persona hierarchy."""
    row = conn.execute(
        """SELECT cp.*, c.type AS conversation_type, c.title AS conversation_title
             FROM conversation_personas cp
             JOIN conversations c ON c.id=cp.conversation_id
             WHERE cp.id=?""",
        (int(persona_id),),
    ).fetchone()
    if not row:
        return None

    record = dict(row)
    artifact_root = Path(root or config.CONVERSATION_PERSONAS_DIR)
    conversation_markdown = _read_scoped_text(
        record.get("markdown_path"), artifact_root, MAX_DETAIL_MARKDOWN_CHARS
    )
    conversation_profile = _parse_json(record.get("profile_json"), {})
    conversation_path = Path(str(record.get("markdown_path") or ""))
    manifest_text = _read_scoped_text(
        conversation_path.parent / "manifest.json" if record.get("markdown_path") else None,
        artifact_root,
        MAX_DETAIL_JSON_CHARS,
    )
    manifest = _parse_json(manifest_text, {})

    states = []
    for state_row in conn.execute(
        "SELECT * FROM state_personas WHERE conversation_persona_id=? ORDER BY segment_index",
        (record["id"],),
    ).fetchall():
        state = dict(state_row)
        source_message_ids = _parse_json(state.get("source_message_ids_json"), [])
        states.append({
            "id": state["id"],
            "segment_index": state.get("segment_index"),
            "label": state.get("label") or "未命名状态",
            "start_ts_ms": state.get("start_ts_ms"),
            "end_ts_ms": state.get("end_ts_ms"),
            "source_message_count": len(source_message_ids),
            "source_message_ids": source_message_ids,
            "markdown": _read_scoped_text(
                state.get("markdown_path"), artifact_root, MAX_DETAIL_MARKDOWN_CHARS
            ),
            "profile": _parse_json(state.get("profile_json"), {}),
            "created_at": state.get("created_at"),
            "updated_at": state.get("updated_at"),
        })

    period_persona = _period_persona_detail(record.get("period") or "current", persona_root)
    return {
        "id": record["id"],
        "conversation": {
            "id": record["conversation_id"],
            "title": record.get("conversation_title") or f"聊天 {record['conversation_id']}",
            "type": record.get("conversation_type") or "private",
        },
        "period": record.get("period") or "current",
        "source_message_count": record.get("source_message_count") or 0,
        "covered_message_count": record.get("covered_message_count") or 0,
        "segment_count": record.get("segment_count") or len(states),
        "model": record.get("model") or "",
        "created_at": record.get("created_at") or "",
        "updated_at": record.get("updated_at") or "",
        "period_persona": period_persona,
        "conversation_persona": {
            "markdown": conversation_markdown,
            "profile": conversation_profile,
        },
        "states": states,
        "manifest": manifest,
    }


def list_personas(conn, conversation_id: int | None = None, period: str | None = None) -> list[dict]:
    sql = """SELECT cp.*, c.type AS conversation_type, c.title AS conversation_title
             FROM conversation_personas cp JOIN conversations c ON c.id=cp.conversation_id WHERE 1=1"""
    args: list[object] = []
    if conversation_id is not None:
        sql += " AND cp.conversation_id=?"
        args.append(int(conversation_id))
    if period:
        sql += " AND cp.period=?"
        args.append(_safe_period(period))
    sql += " ORDER BY cp.updated_at DESC, cp.conversation_id"
    return [dict(row) for row in conn.execute(sql, args).fetchall()]


class ConversationPersonaManager:
    """用共享请求池并发蒸馏聊天人格，并提供明确的进度与取消。"""

    def __init__(self):
        self._lock = threading.Lock()
        self._cancel = threading.Event()
        self._thread: threading.Thread | None = None
        self.state = {"phase": "idle", "current": 0, "total": 0, "message": "尚未开始",
                      "results": [], "errors": []}

    def _set(self, **values):
        with self._lock:
            self.state = {**self.state, **values}

    def start(self, settings: dict, *, conversation_id: int | None = None,
              period: str = "current", all_conversations: bool = False,
              all_periods: bool = False, api_concurrency: int | None = None) -> bool:
        concurrency = clamp_api_concurrency(
            api_concurrency if api_concurrency is not None
            else settings.get("conversation_persona_api_concurrency", 4)
        )
        with self._lock:
            if self._thread and self._thread.is_alive():
                return False
            self._cancel.clear()
            self.state = {"phase": "preparing", "current": 0, "total": 0,
                          "message": "正在计算蒸馏任务", "results": [], "errors": [],
                          "api_concurrency": concurrency}
            self._thread = threading.Thread(
                target=self._run,
                kwargs={"settings": dict(settings), "conversation_id": conversation_id,
                        "period": period, "all_conversations": all_conversations,
                        "all_periods": all_periods, "api_concurrency": concurrency},
                name="conversation-persona-distill", daemon=True,
            )
            self._thread.start()
            return True

    def cancel(self):
        self._cancel.set()
        self._set(message="正在取消聊天人格蒸馏…")

    def _run(self, *, settings: dict, conversation_id: int | None, period: str,
             all_conversations: bool, all_periods: bool, api_concurrency: int):
        conn = db.connect()
        try:
            if all_conversations:
                conv_ids = [row["id"] for row in conn.execute(
                    "SELECT id FROM conversations WHERE message_count>0 ORDER BY id"
                ).fetchall()]
            elif conversation_id is not None:
                conv_ids = [int(conversation_id)]
            else:
                raise ValueError("请选择一个聊天或选择全部聊天")
            periods = available_periods() if all_periods else [_safe_period(period)]
            tasks = []
            for conv_id in conv_ids:
                title_row = conn.execute("SELECT title FROM conversations WHERE id=?", (conv_id,)).fetchone()
                title = title_row["title"] if title_row else str(conv_id)
                for item_period in periods:
                    start_ms, end_ms = period_bounds(item_period)
                    sql = "SELECT COUNT(*) c FROM messages WHERE conversation_id=?"
                    args: list[object] = [conv_id]
                    if start_ms is not None:
                        sql += " AND ts_ms>=?"
                        args.append(start_ms)
                    if end_ms is not None:
                        sql += " AND ts_ms<=?"
                        args.append(end_ms)
                    if conn.execute(sql, args).fetchone()["c"]:
                        tasks.append((conv_id, item_period, title))
        except Exception as exc:
            self._set(phase="error", error=str(exc), message=f"聊天人格蒸馏失败：{exc}")
            return
        finally:
            conn.close()

        total = len(tasks)
        self._set(phase="running", total=total, current=0,
                  message=f"共 {total} 个聊天时期任务 · API 并发 {api_concurrency}",
                  api_concurrency=api_concurrency)
        if not tasks:
            self._set(phase="done", message="所选范围没有可蒸馏消息")
            return

        results, errors = [], []
        completed_lock = threading.Lock()
        completed = 0

        with ThreadPoolExecutor(max_workers=api_concurrency,
                                thread_name_prefix="persona-api") as request_executor:
            task_workers = min(total, api_concurrency, 100)

            def run_task(task_index: int, conv_id: int, item_period: str, title: str):
                if self._cancel.is_set():
                    raise InterruptedError("已取消聊天人格蒸馏")
                worker_conn = db.connect()
                try:
                    service = ConversationPersonaService(
                        worker_conn, settings, request_executor=request_executor
                    )

                    def progress(info):
                        with completed_lock:
                            finished = completed
                        self._set(current=finished, conversation_id=conv_id,
                                  conversation_title=title, period=item_period,
                                  segment=info.get("segment"), segments=info.get("segments"),
                                  step_phase=info.get("phase"),
                                  message=(f"{finished}/{total} 完成 · API 并发 {api_concurrency} · "
                                           f"{title} · {item_period} · {info.get('message', '')}"))

                    return service.distill(
                        conv_id, item_period, cancelled=self._cancel.is_set, progress=progress
                    )
                finally:
                    worker_conn.close()

            with ThreadPoolExecutor(max_workers=task_workers,
                                    thread_name_prefix="persona-task") as task_executor:
                future_tasks = {
                    task_executor.submit(run_task, index, conv_id, item_period, title):
                    (conv_id, item_period)
                    for index, (conv_id, item_period, title) in enumerate(tasks, 1)
                }
                for future in as_completed(future_tasks):
                    conv_id, item_period = future_tasks[future]
                    try:
                        results.append(future.result())
                    except InterruptedError:
                        pass
                    except Exception as exc:
                        errors.append({"conversation_id": conv_id, "period": item_period,
                                       "error": str(exc)[:300]})
                    with completed_lock:
                        completed += 1
                        finished = completed
                    self._set(current=finished, results=list(results), errors=list(errors))

        if self._cancel.is_set():
            self._set(phase="cancelled", current=len(results) + len(errors),
                      message=f"聊天人格蒸馏已取消；完成 {len(results)} 个，失败 {len(errors)} 个",
                      results=results, errors=errors)
            return
        phase = "done" if not errors else ("partial" if results else "error")
        self._set(phase=phase, current=total, total=total, results=results, errors=errors,
                  message=(f"完成 {len(results)}/{total} 个聊天时期人格，失败 {len(errors)} 个 · "
                           f"API 并发 {api_concurrency}"))
