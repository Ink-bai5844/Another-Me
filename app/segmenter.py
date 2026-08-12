"""对话分段：把消息切成事件片段，保存「对方语境—己方回复—后续结果」。"""
from __future__ import annotations

import json
import re
import time

from . import db

GAP_PRIVATE_MS = 30 * 60 * 1000
GAP_GROUP_MS = 10 * 60 * 1000
CONTEXT_BEFORE_MAX = 8
CONTEXT_AFTER_MAX = 8

STOPWORDS = set("""的 了 吗 呢 吧 啊 呀 哦 嗯 哈 嘛 我 你 他 她 它 我们 你们 他们 她们 咱们 自己 这个 那个 这些 那些
是 在 就 都 也 有 没 不 很 太 真 好 什么 怎么 怎样 为什么 一个 一下 一样 然后 但是 可是 因为 所以 如果 还是 就是 真的 觉得 知道 现在 今天 明天 昨天 可以 不能 没有 时候 时间 东西 事情 大家 你们 咱们 一下 一直 已经 还有 或者 而且 只是 这样 那样 这么 那么 出来 过去 回来 进去 上去 下来 起来 开始 结束 继续 以后 之前 之后 早上 中午 晚上 下午 上午""".split())


def _topic_tags(texts: list[str], top_n: int = 5) -> list[str]:
    counter: dict[str, int] = {}
    for t in texts:
        if not t:
            continue
        for tok in re.findall(r"[\u4e00-\u9fff]{2,4}|[A-Za-z][A-Za-z0-9_]{1,}|[0-9]{2,}", t):
            if tok.lower() in STOPWORDS:
                continue
            counter[tok] = counter.get(tok, 0) + 1
    ranked = sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))
    return [w for w, _ in ranked[:top_n]]


def _fmt_ts(ts_ms: int) -> str:
    try:
        return time.strftime("%Y-%m-%d %H:%M", time.localtime(ts_ms / 1000))
    except Exception:
        return ""


def segment_conversation(conn, conv_id: int, ctype: str = "private") -> int:
    """重建某会话的 episodes，返回新增数量。"""
    conn.execute("DELETE FROM episodes WHERE conversation_id=?", (conv_id,))
    rows = conn.execute(
        """SELECT m.id, m.external_message_id, m.ts_ms, m.is_self, m.sender_person_id, m.display_text,
                  m.message_kind, COALESCE(p.canonical_name, '') AS sender_name
           FROM messages m LEFT JOIN people p ON p.id = m.sender_person_id
           WHERE m.conversation_id=? ORDER BY m.ts_ms, m.id""",
        (conv_id,),
    ).fetchall()
    if not rows:
        conn.commit()
        return 0
    gap_ms = GAP_PRIVATE_MS if ctype == "private" else GAP_GROUP_MS
    episodes = []
    cur = [rows[0]]
    for r in rows[1:]:
        if r["ts_ms"] - cur[-1]["ts_ms"] > gap_ms:
            episodes.append(cur)
            cur = [r]
        else:
            cur.append(r)
    if cur:
        episodes.append(cur)

    created = 0
    now = db.now_str()
    for ep in episodes:
        self_idx = [i for i, r in enumerate(ep) if r["is_self"]]
        if not self_idx:
            continue
        first_self = self_idx[0]
        last_self = self_idx[-1]
        before = ep[max(0, first_self - CONTEXT_BEFORE_MAX):first_self]
        after = ep[last_self + 1:last_self + 1 + CONTEXT_AFTER_MAX]
        self_msgs = [r for r in ep if r["is_self"]]

        def to_ctx(rs):
            return [{"speaker": r["sender_name"] or ("我" if r["is_self"] else "对方"),
                     "is_self": bool(r["is_self"]), "content": r["display_text"],
                     "ts_ms": r["ts_ms"]} for r in rs]

        texts = [r["display_text"] for r in ep]
        tags = _topic_tags(texts)
        n = len(ep)
        n_self = len(self_msgs)
        self_ratio = n_self / n if n else 0
        duration = ep[-1]["ts_ms"] - ep[0]["ts_ms"]
        importance = round(min(0.95, 0.25 + 0.45 * self_ratio + 0.15 * min(1.0, n / 30) + 0.05 * min(1.0, duration / 3600000)), 3)
        summary = (f"{_fmt_ts(ep[0]['ts_ms'])} · {n}条消息（自己{n_self}条）"
                   + (f" · 话题：{'、'.join(tags[:4])}" if tags else ""))
        cur = conn.execute(
            """INSERT INTO episodes (conversation_id, start_ts_ms, end_ts_ms, summary, topic_tags_json,
               emotion_tags_json, importance, confidence, has_self, self_message_ids_json,
               context_before_json, self_response_json, context_after_json, message_ids_json, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (conv_id, ep[0]["ts_ms"], ep[-1]["ts_ms"], summary, db.jdump(tags), db.jdump([]),
             importance, 0.6, 1, db.jdump([r["external_message_id"] for r in self_msgs]),
             db.jdump(to_ctx(before)), db.jdump(to_ctx(self_msgs)), db.jdump(to_ctx(after)),
             db.jdump([r["external_message_id"] for r in ep]), now),
        )
        created += 1
    conn.commit()
    return created


def segment_all(conn, progress=None) -> int:
    convs = conn.execute("SELECT id, type FROM conversations").fetchall()
    total = len(convs)
    created = 0
    for i, c in enumerate(convs):
        if progress and i % 10 == 0:
            progress(i, total)
        created += segment_conversation(conn, c["id"], c["type"] or "private")
    return created
