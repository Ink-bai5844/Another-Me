"""记忆层：规则蒸馏 + 可选 LLM 蒸馏，以及记忆 CRUD。"""
from __future__ import annotations

import json
import re

from . import db

COMMIT_PATTERNS = [
    r"(明天|周末|下周|下个|待会|晚点|回头|到时候|改天|一会儿|稍后|之后|下次)",
    r"(约|请客|请你|我请|一起|去不去|记得|别忘了|放心|包在我身上|一定|答应)",
    r"(提交|发你|发给你|给你|转你|转给你|帮你|带给你|带来|拿给你)",
]


def extract_episode_memories(conn, episode_id: int) -> list[int]:
    """规则蒸馏：为单个 episode 生成候选记忆（默认 auto，等待审核/LLM 精炼）。"""
    ep = conn.execute("SELECT * FROM episodes WHERE id=?", (episode_id,)).fetchone()
    if not ep:
        return []
    created = []
    before = json.loads(ep["context_before_json"] or "[]")
    self_resp = json.loads(ep["self_response_json"] or "[]")
    after = json.loads(ep["context_after_json"] or "[]")
    conv = conn.execute("SELECT type, title FROM conversations WHERE id=?", (ep["conversation_id"],)).fetchone()
    ctype = conv["type"] if conv else "private"

    content = (f"[{ctype}] {ep['summary']}。"
               f"对方语境：{'；'.join(x['content'][:60] for x in before[:2]) or '无'}。"
               f"自己回复：{'；'.join(x['content'][:60] for x in self_resp[:3]) or '无'}。"
               f"后续：{'；'.join(x['content'][:60] for x in after[:2]) or '无'}。")
    mid = _insert_memory(conn, "episodic", content, importance=ep["importance"] or 0.5,
                         confidence=0.5, review_status="auto", source_episode_id=episode_id)
    created.append(mid)

    # 承诺/待办检测
    self_text = " ".join(x.get("content", "") for x in self_resp)
    if len(self_text) >= 4:
        matched = [p for p in COMMIT_PATTERNS if re.search(p, self_text)]
        if matched and ep["importance"] >= 0.4:
            cid = _insert_memory(conn, "fact",
                                 f"未完成事项/承诺线索：{self_text[:120]}（来自 {ep['summary']}）",
                                 importance=0.6, confidence=0.35, review_status="pending",
                                 source_episode_id=episode_id)
            created.append(cid)
    return created


def _insert_memory(conn, mtype: str, content: str, importance: float, confidence: float,
                   review_status: str, source_episode_id: int | None) -> int:
    now = db.now_str()
    cur = conn.execute(
        """INSERT INTO memories (memory_type, content, structured_data_json, importance, confidence,
           privacy_level, review_status, source_episode_id, created_at, updated_at)
           VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (mtype, content, "{}", importance, confidence, "private", review_status,
         source_episode_id, now, now),
    )
    conn.commit()
    return cur.lastrowid


# ------------------------------------------------------------ LLM 蒸馏
def distill_episode_with_llm(conn, episode_id: int, settings: dict) -> list[dict]:
    from . import llm
    ep = conn.execute("SELECT * FROM episodes WHERE id=?", (episode_id,)).fetchone()
    if not ep:
        return []
    before = json.loads(ep["context_before_json"] or "[]")
    self_resp = json.loads(ep["self_response_json"] or "[]")
    after = json.loads(ep["context_after_json"] or "[]")

    def fmt(items):
        return "\n".join(f"- {'我' if x.get('is_self') else x.get('speaker','对方')}: {x.get('content','')[:200]}"
                         for x in items[:8])

    prompt = f"""你是记忆蒸馏助手。根据下面的一段聊天记录，提取值得长期记住的记忆。

对方语境：
{fmt(before)}

自己的回复：
{fmt(self_resp)}

后续结果：
{fmt(after)}

要求：
1. 只输出 JSON 数组，不要其他文字。
2. 每个元素格式：{{"memory_type": "episodic|person|group|self|strategy|fact", "content": "一句话", "importance": 0~1, "confidence": 0~1, "privacy_level": "private|public"}}
3. 排除：一次性闲聊、无意义表情、未经确认的猜测。
4. content 用简体中文，具体、可追溯。"""
    try:
        out = llm.chat(settings, [{"role": "user", "content": prompt}], temperature=0.2, max_tokens=1200)
    except Exception as e:
        return [{"error": str(e)}]
    out = out.strip()
    if out.startswith("```"):
        out = re.sub(r"^```(?:json)?\s*", "", out)
        out = re.sub(r"\s*```$", "", out)
    try:
        items = json.loads(out)
        if not isinstance(items, list):
            return [{"error": "LLM 返回不是数组"}]
    except Exception:
        m = re.search(r"\[.*\]", out, re.S)
        if not m:
            return [{"error": f"LLM 返回无法解析: {out[:200]}"}]
        try:
            items = json.loads(m.group(0))
        except Exception:
            return [{"error": f"LLM 返回无法解析: {out[:200]}"}]
    results = []
    for it in items:
        if not isinstance(it, dict) or not it.get("content"):
            continue
        mid = _insert_memory(
            conn, it.get("memory_type", "episodic"), str(it["content"])[:1000],
            importance=float(it.get("importance", 0.5) or 0.5),
            confidence=float(it.get("confidence", 0.5) or 0.5),
            review_status="pending", source_episode_id=episode_id,
        )
        results.append({"id": mid, **it})
    return results


def distill_conversation_with_llm(conn, conversation_id: int, settings: dict,
                                  limit: int = 20, progress=None) -> dict:
    eps = conn.execute(
        """SELECT id FROM episodes WHERE conversation_id=? AND has_self=1
           ORDER BY start_ts_ms DESC LIMIT ?""",
        (conversation_id, limit),
    ).fetchall()
    total = 0
    errors = 0
    for i, ep in enumerate(eps):
        if progress:
            progress(i, len(eps))
        res = distill_episode_with_llm(conn, ep["id"], settings)
        errs = [r for r in res if "error" in r]
        total += len(res) - len(errs)
        errors += len(errs)
    return {"episodes": len(eps), "memories": total, "errors": errors}


# ------------------------------------------------------------ CRUD
def list_memories(conn, mtype: str | None = None, status: str | None = None,
                  q: str | None = None, limit: int = 200, offset: int = 0) -> list[dict]:
    sql = "SELECT * FROM memories WHERE 1=1"
    args = []
    if mtype:
        sql += " AND memory_type=?"
        args.append(mtype)
    if status:
        sql += " AND review_status=?"
        args.append(status)
    if q:
        rows = _like_rows(conn, q)
        ids = [r["id"] for r in rows]
        if not ids:
            return []
        sql += f" AND id IN ({','.join('?' * len(ids))})"
        args.extend(ids)
    sql += " ORDER BY importance DESC, id DESC LIMIT ? OFFSET ?"
    args += [limit, offset]
    return [dict(r) for r in conn.execute(sql, args).fetchall()]


def _like_rows(conn, q):
    return conn.execute("SELECT id FROM memories WHERE content LIKE ?", (f"%{q}%",)).fetchall()


def get_memory(conn, memory_id: int) -> dict | None:
    r = conn.execute("SELECT * FROM memories WHERE id=?", (memory_id,)).fetchone()
    return dict(r) if r else None


def update_memory(conn, memory_id: int, fields: dict) -> dict | None:
    allowed = ["memory_type", "content", "importance", "confidence", "privacy_level",
               "review_status", "valid_until_ms", "structured_data_json"]
    sets = []
    args = []
    for k in allowed:
        if k in fields:
            sets.append(f"{k}=?")
            args.append(fields[k])
    if not sets:
        return get_memory(conn, memory_id)
    sets.append("updated_at=?")
    args.append(db.now_str())
    args.append(memory_id)
    conn.execute(f"UPDATE memories SET {', '.join(sets)} WHERE id=?", args)
    conn.commit()
    return get_memory(conn, memory_id)


def delete_memory(conn, memory_id: int):
    conn.execute("DELETE FROM memory_sources WHERE memory_id=?", (memory_id,))
    conn.execute("DELETE FROM memories WHERE id=?", (memory_id,))
    conn.commit()


def review_memory(conn, memory_id: int, status: str):
    conn.execute("UPDATE memories SET review_status=?, updated_at=? WHERE id=?",
                 (status, db.now_str(), memory_id))
    conn.commit()
