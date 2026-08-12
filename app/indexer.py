"""索引与检索：关键词（LIKE，支持中文子串）+ 向量（本地哈希 / OpenAI 兼容 API）+ 后台构建任务。"""
from __future__ import annotations

import hashlib
import json
import math
import re
import struct
import threading
import time

from . import config, db, llm

TOKEN_RE = re.compile(r"[\u4e00-\u9fff]{1,}|[A-Za-z0-9_]{2,}|[0-9]+")


def split_query(query: str) -> list[str]:
    q = (query or "").strip()
    if not q:
        return []
    toks = [t for t in TOKEN_RE.findall(q) if len(t) >= 1]
    out = []
    for t in toks:
        if t and t not in out:
            out.append(t)
    return out[:8]


# ------------------------------------------------------------ 关键词检索
def keyword_search_messages(conn, query: str, conversation_id: int | None = None,
                            person_id: str | None = None, limit: int = 50,
                            self_only: bool = False, since_ms: int | None = None) -> list[dict]:
    tokens = split_query(query)
    sql = "SELECT * FROM messages WHERE 1=1"
    args = []
    if conversation_id is not None:
        sql += " AND conversation_id=?"
        args.append(conversation_id)
    if person_id:
        sql += " AND sender_person_id=?"
        args.append(person_id)
    if self_only:
        sql += " AND is_self=1"
    if since_ms:
        sql += " AND ts_ms>=?"
        args.append(since_ms)
    rows = conn.execute(sql, args).fetchall()
    scored = []
    for r in rows:
        text = (r["search_text"] or "") + " " + (r["display_text"] or "")
        score = 0.0
        hit_all = True
        for t in tokens:
            if t.lower() in text.lower():
                score += 1.0
            else:
                hit_all = False
                break
        if not hit_all:
            continue
        for t in tokens:
            if len(t) >= 2 and text.count(t) > 0:
                score += min(2.0, text.count(t) * 0.2) + min(0.5, len(t) * 0.05)
        scored.append((score, r))
    scored.sort(key=lambda x: (-x[0], -(x[1]["ts_ms"] or 0)))
    return [dict(r) for _s, r in scored[:limit]]


def keyword_search_memories(conn, query: str, limit: int = 30) -> list[dict]:
    tokens = split_query(query)
    if not tokens:
        return []
    rows = conn.execute("SELECT * FROM memories").fetchall()
    scored = []
    for r in rows:
        text = (r["content"] or "") + " " + (r["structured_data_json"] or "")
        hit_all = all(t.lower() in text.lower() for t in tokens)
        if not hit_all:
            continue
        score = sum(1.0 + min(2.0, text.count(t) * 0.2) for t in tokens)
        scored.append((score, r))
    scored.sort(key=lambda x: (-x[0], -(x[1]["importance"] or 0)))
    return [dict(r) for _s, r in scored[:limit]]


# ------------------------------------------------------------ 向量器
CJK_RE = re.compile(r"[\u4e00-\u9fff]+")
WORD_RE = re.compile(r"[A-Za-z0-9_]{2,}")


class LocalVectorizer:
    """本地哈希向量：CJK 2/3-gram + 拉丁词，MD5 哈希到 512 维并 L2 归一化。

    零依赖、离线可用；语义质量不如 API embedding，但足够做「同话题召回」。
    """
    dim = 512
    model = "local-hash-v1"

    def __init__(self, dim: int = 512):
        self.dim = dim

    def _features(self, text: str):
        feats = []
        for run in CJK_RE.findall(text):
            for n in (2, 3):
                feats.extend(run[i:i + n] for i in range(max(0, len(run) - n + 1)))
        for word in WORD_RE.findall(text):
            feats.append(word.lower())
        return feats

    def embed_text(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        for feat in self._features(text or ""):
            h = int(hashlib.md5(feat.encode("utf-8")).hexdigest()[:8], 16)
            vec[h % self.dim] += 1.0
        norm = math.sqrt(sum(v * v for v in vec))
        if norm > 0:
            vec = [v / norm for v in vec]
        return vec

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_text(t) for t in texts]


class ApiVectorizer:
    """OpenAI 兼容 embedding API（text-embedding-3-small 等）。"""

    def __init__(self, settings: dict):
        self.settings = settings

    @property
    def model(self) -> str:
        return self.settings.get("embedding_model") or "text-embedding-3-small"

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return llm.embed(self.settings, texts)


def embedding_mode(settings: dict) -> str:
    mode = settings.get("embedding_mode")
    if mode in ("local", "api"):
        return mode
    # 兼容旧设置：embedding_enabled=True 且配置了 key -> api
    if settings.get("embedding_enabled") and (settings.get("embedding_api_key") or settings.get("api_key")):
        return "api"
    return "off"


def get_vectorizer(settings: dict):
    mode = embedding_mode(settings)
    if mode == "local":
        return LocalVectorizer()
    if mode == "api":
        return ApiVectorizer(settings)
    return None


def embedding_ready(settings: dict) -> bool:
    return get_vectorizer(settings) is not None


def test_embedding(settings: dict) -> dict:
    try:
        vec = llm.embed(settings, ["测试向量接口"])
        dim = len(vec[0]) if vec and vec[0] else 0
        return {"ok": True, "dim": dim,
                "message": f"连接成功，向量维度 {dim}（模型 {settings.get('embedding_model') or 'text-embedding-3-small'}）"}
    except Exception as e:
        return {"ok": False, "message": str(e)}


# ------------------------------------------------------------ 向量存取
def _pack(vector: list[float]) -> bytes:
    return struct.pack(f"<{len(vector)}f", *vector)


def _unpack(blob: bytes) -> list[float]:
    n = len(blob) // 4
    return list(struct.unpack(f"<{n}f", blob))


def store_embeddings(conn, object_type: str, object_id: int, vector: list[float], model: str):
    conn.execute(
        """INSERT INTO embeddings (object_type, object_id, model, vector, created_at)
           VALUES (?,?,?,?,?) ON CONFLICT(object_type, object_id, model)
           DO UPDATE SET vector=excluded.vector, created_at=excluded.created_at""",
        (object_type, object_id, model, _pack(vector), db.now_str()),
    )


def _try_numpy():
    try:
        import numpy
        return numpy
    except Exception:
        return None


def vector_search(conn, object_type: str, query_vec: list[float], model: str,
                  top_k: int = 10) -> list[dict]:
    rows = conn.execute(
        "SELECT object_id, vector FROM embeddings WHERE object_type=? AND model=?",
        (object_type, model),
    ).fetchall()
    if not rows:
        return []
    np = _try_numpy()
    if np is not None and len(query_vec) <= 2048:
        mat = np.frombuffer(b"".join(bytes(r["vector"]) for r in rows), dtype="<f4")
        mat = mat.reshape(len(rows), len(query_vec))
        q = np.asarray(query_vec, dtype="<f4")
        norms = np.linalg.norm(mat, axis=1)
        qn = np.linalg.norm(q)
        if qn == 0:
            return []
        scores = (mat @ q) / (norms * qn)
        order = np.argsort(-scores)[:top_k]
        return [{"object_id": rows[int(i)]["object_id"], "score": round(float(scores[int(i)]), 4)}
                for i in order]
    scored = []
    for r in rows:
        s = llm.cosine(query_vec, _unpack(r["vector"]))
        scored.append((s, r["object_id"]))
    scored.sort(key=lambda x: -x[0])
    return [{"object_id": oid, "score": round(s, 4)} for s, oid in scored[:top_k]]


def embed_stats(conn) -> dict:
    rows = conn.execute(
        "SELECT object_type, model, COUNT(*) c FROM embeddings GROUP BY object_type, model"
    ).fetchall()
    return [{"object_type": r["object_type"], "model": r["model"], "count": r["c"]} for r in rows]


# ------------------------------------------------------------ 向量文本与构建
def episode_vector_text(ep) -> str:
    before = json.loads(ep["context_before_json"] or "[]")
    self_resp = json.loads(ep["self_response_json"] or "[]")
    after = json.loads(ep["context_after_json"] or "[]")

    def join(items, n):
        return "；".join(x.get("content", "")[:80] for x in items[:n])

    tags = "、".join(json.loads(ep["topic_tags_json"] or "[]")[:6])
    parts = [
        f"场景：{ep['summary']}",
        f"话题：{tags}" if tags else "",
        f"对方语境：{join(before, 3)}" if before else "",
        f"自己回复：{join(self_resp, 3)}" if self_resp else "",
        f"结果：{join(after, 3)}" if after else "",
    ]
    return "\n".join(x for x in parts if x)


def build_embeddings(conn, settings: dict, object_types=("episode", "memory"),
                     force: bool = False, progress=None, cancel=None) -> dict:
    vectorizer = get_vectorizer(settings)
    if vectorizer is None:
        raise ValueError("未启用向量化：请在「设置」选择 本地哈希 或 API embedding")
    model = vectorizer.model
    # 已存在记录
    existing = set()
    if not force:
        rows = conn.execute(
            "SELECT object_type, object_id FROM embeddings WHERE model=?", (model,)
        ).fetchall()
        existing = {(r["object_type"], r["object_id"]) for r in rows}

    counts = {}
    for otype in object_types:
        if cancel and cancel():
            break
        if otype == "episode":
            rows = conn.execute(
                """SELECT e.id, e.conversation_id, e.summary, e.topic_tags_json,
                          e.context_before_json, e.self_response_json, e.context_after_json
                   FROM episodes e WHERE e.has_self=1"""
            ).fetchall()
            items = [(r["id"], episode_vector_text(r)) for r in rows]
        elif otype == "memory":
            rows = conn.execute("SELECT id, memory_type, content FROM memories").fetchall()
            items = [(r["id"], f"记忆类型：{r['memory_type']}\n{r['content']}") for r in rows]
        else:
            continue
        todo = [(oid, txt) for oid, txt in items if force or (otype, oid) not in existing]
        counts[otype] = {"total": len(items), "new": len(todo)}
        batch_size = 64 if model.startswith("local") else 16
        done = 0
        for i in range(0, len(todo), batch_size):
            if cancel and cancel():
                return counts
            chunk = todo[i:i + batch_size]
            texts = [t for _o, t in chunk]
            try:
                vectors = vectorizer.embed_texts(texts)
            except Exception:
                raise
            for (oid, _t), vec in zip(chunk, vectors):
                store_embeddings(conn, otype, oid, vec, model)
            conn.commit()
            done += len(chunk)
            if progress:
                progress(otype, done, len(todo))
    return counts


# ------------------------------------------------------------ 后台任务
class EmbedManager:
    def __init__(self):
        self._thread = None
        self._cancel = False
        self.state = {"phase": "idle", "object_type": "", "current": 0, "total": 0,
                      "message": "", "started_at": None, "finished_at": None, "error": None}

    @property
    def busy(self):
        return self.state["phase"] in ("building",)

    def start(self, settings: dict, object_types=("episode", "memory"), force: bool = False):
        if self.busy:
            return False
        self._cancel = False
        self.state.update({"phase": "building", "object_type": "+".join(object_types),
                           "current": 0, "total": 0, "message": "准备构建向量索引…",
                           "started_at": db.now_str(), "finished_at": None, "error": None})
        self._thread = threading.Thread(target=self._run, args=(settings, object_types, force), daemon=True)
        self._thread.start()
        return True

    def cancel(self):
        self._cancel = True

    def _progress(self, otype, done, total):
        self.state["object_type"] = otype
        self.state["current"] = done
        self.state["total"] = total
        self.state["message"] = f"向量化 {otype}：{done}/{total}"

    def _run(self, settings, object_types, force):
        conn = db.connect()
        try:
            counts = build_embeddings(conn, settings, object_types=object_types,
                                      force=force, progress=self._progress,
                                      cancel=lambda: self._cancel)
            parts = []
            for otype, c in counts.items():
                parts.append(f"{otype} {c['new']} 条")
            self.state.update(phase="done", finished_at=db.now_str(),
                              message="完成：" + "，".join(parts))
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.state.update(phase="error", error=str(e), message=str(e))
        finally:
            conn.close()
