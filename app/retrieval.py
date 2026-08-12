"""混合检索：关键词 + 可选向量 + 会话/人物过滤，为提示词组装提供上下文。"""
from __future__ import annotations

import json

from . import db, indexer, llm


def conversation_detail(conn, conversation_id: int) -> dict | None:
    c = conn.execute("SELECT * FROM conversations WHERE id=?", (conversation_id,)).fetchone()
    return dict(c) if c else None


def recent_messages(conn, conversation_id: int, limit: int = 30) -> list[dict]:
    rows = conn.execute(
        """SELECT m.*, COALESCE(p.canonical_name,'') AS sender_name
           FROM messages m LEFT JOIN people p ON p.id=m.sender_person_id
           WHERE m.conversation_id=? ORDER BY m.ts_ms DESC, m.id DESC LIMIT ?""",
        (conversation_id, limit),
    ).fetchall()
    return [dict(r) for r in reversed(rows)]


def person_for_private(conn, conversation_id: int) -> dict | None:
    c = conversation_detail(conn, conversation_id)
    if not c or c["type"] != "private":
        return None
    # 私聊中的对方：非 self 的成员
    row = conn.execute(
        """SELECT p.* FROM conversation_members cm JOIN people p ON p.id=cm.person_id
           WHERE cm.conversation_id=? AND p.kind!='self' ORDER BY cm.message_count DESC LIMIT 1""",
        (conversation_id,),
    ).fetchone()
    return dict(row) if row else None


def retrieve(conn, settings: dict, conversation_id: int, query: str,
             person_id: str | None = None, top_memories: int = 8,
             period: str | None = None) -> dict:
    conv = conversation_detail(conn, conversation_id)
    context_limit = settings.get("chat_context_messages", settings.get("max_context_messages", 30))
    recent = recent_messages(conn, conversation_id, max(1, min(int(context_limit), 200)))
    person = person_for_private(conn, conversation_id)
    if person_id and not person:
        person = dict(conn.execute("SELECT * FROM people WHERE id=?", (person_id,)).fetchone() or {})

    # 关键词记忆（含来源会话信息）
    mem_rows = indexer.keyword_search_memories(conn, query, limit=top_memories * 3)
    memories = []
    for m in mem_rows:
        conv_id = None
        if m.get("source_episode_id"):
            ep = conn.execute("SELECT conversation_id FROM episodes WHERE id=?",
                              (m["source_episode_id"],)).fetchone()
            if ep:
                conv_id = ep["conversation_id"]
        score = m.get("importance", 0.5) * 0.5
        if conv_id == conversation_id:
            score += 0.4
        if person and person.get("id"):
            content = (m.get("content") or "")
            if person.get("canonical_name") and person["canonical_name"] in content:
                score += 0.3
        memories.append({**m, "source_conversation_id": conv_id, "_score": round(score, 3)})
    memories.sort(key=lambda x: -x["_score"])
    memories = memories[:top_memories]

    # 当前会话的相关片段（关键词 + 最近）
    tokens = indexer.split_query(query)
    eps = []
    if tokens:
        like = "%" + tokens[0] + "%"
        rows = conn.execute(
            """SELECT * FROM episodes WHERE conversation_id=? AND (summary LIKE ? OR topic_tags_json LIKE ?)
               ORDER BY importance DESC LIMIT 12""",
            (conversation_id, like, like),
        ).fetchall()
        eps = [dict(r) for r in rows]
    if not eps:
        rows = conn.execute(
            """SELECT * FROM episodes WHERE conversation_id=? AND has_self=1
               ORDER BY start_ts_ms DESC LIMIT 5""",
            (conversation_id,),
        ).fetchall()
        eps = [dict(r) for r in rows]

    # 可选向量检索（episodes + memories）
    if indexer.embedding_ready(settings):
        try:
            vectorizer = indexer.get_vectorizer(settings)
            model = vectorizer.model
            vec = vectorizer.embed_texts([query])[0]
            hits = indexer.vector_search(conn, "episode", vec, model, top_k=8)
            hit_ids = {h["object_id"] for h in hits}
            for ep in eps:
                if ep["id"] in hit_ids:
                    ep["_vector"] = next(h["score"] for h in hits if h["object_id"] == ep["id"])
            for h in hits:
                if h["object_id"] not in {e["id"] for e in eps}:
                    ep = conn.execute("SELECT * FROM episodes WHERE id=?", (h["object_id"],)).fetchone()
                    if ep and ep["conversation_id"] == conversation_id:
                        d = dict(ep)
                        d["_vector"] = h["score"]
                        eps.append(d)
            eps.sort(key=lambda e: -e.get("_vector", 0.0))
            # 记忆向量：与关键词结果合并加权
            mhits = indexer.vector_search(conn, "memory", vec, model, top_k=8)
            existing_ids = {m["id"] for m in memories}
            for h in mhits:
                mid = h["object_id"]
                if mid in existing_ids:
                    for m in memories:
                        if m["id"] == mid:
                            m["_score"] = m.get("_score", 0.0) + h["score"] * 0.8
                            break
                else:
                    m = conn.execute("SELECT * FROM memories WHERE id=?", (mid,)).fetchone()
                    if m:
                        conv_id = None
                        if m["source_episode_id"]:
                            ep0 = conn.execute("SELECT conversation_id FROM episodes WHERE id=?",
                                               (m["source_episode_id"],)).fetchone()
                            if ep0:
                                conv_id = ep0["conversation_id"]
                        dm = dict(m)
                        dm["source_conversation_id"] = conv_id
                        dm["_score"] = h["score"] * 0.8
                        memories.append(dm)
            memories.sort(key=lambda x: -x.get("_score", 0.0))
            memories = memories[:top_memories]
        except Exception:
            pass

    return {
        "conversation": conv,
        "person": person,
        "recent_messages": recent,
        "episodes": eps[:6],
        "memories": memories,
    }
