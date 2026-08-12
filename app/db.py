"""SQLite 数据层：schema + 常用读写函数（零第三方依赖，使用 FTS5 trigram）。"""
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS archives (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  file_path TEXT UNIQUE,
  filename TEXT,
  format TEXT, version INTEGER, exporter_name TEXT, exporter_version TEXT,
  chat_type TEXT, chat_name TEXT,
  self_uid TEXT, self_uin TEXT, peer_uid TEXT, peer_uin TEXT, group_uin TEXT,
  total_messages INTEGER, imported_messages INTEGER DEFAULT 0,
  status TEXT DEFAULT 'scanned',
  error TEXT,
  file_size INTEGER, file_mtime REAL,
  scanned_at TEXT, imported_at TEXT
);

CREATE TABLE IF NOT EXISTS conversations (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  external_key TEXT UNIQUE,
  platform TEXT DEFAULT 'qq',
  type TEXT,
  title TEXT,
  self_uid TEXT, self_uin TEXT,
  peer_uid TEXT, peer_uin TEXT, group_uin TEXT,
  message_count INTEGER DEFAULT 0,
  first_ts_ms INTEGER, last_ts_ms INTEGER,
  archive_count INTEGER DEFAULT 0,
  created_at TEXT, updated_at TEXT
);

CREATE TABLE IF NOT EXISTS people (
  id TEXT PRIMARY KEY,
  kind TEXT,
  canonical_name TEXT,
  aliases_json TEXT,
  platform TEXT DEFAULT 'qq',
  avatar_url TEXT,
  first_seen_ms INTEGER, last_seen_ms INTEGER,
  message_count INTEGER DEFAULT 0,
  metadata_json TEXT
);

CREATE TABLE IF NOT EXISTS conversation_members (
  conversation_id INTEGER NOT NULL,
  person_id TEXT NOT NULL,
  display_name TEXT,
  aliases_json TEXT,
  message_count INTEGER DEFAULT 0,
  first_seen_ms INTEGER, last_seen_ms INTEGER,
  avatar_url TEXT,
  PRIMARY KEY (conversation_id, person_id)
);

CREATE TABLE IF NOT EXISTS alias_observations (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  person_id TEXT,
  conversation_id INTEGER,
  alias TEXT,
  alias_source TEXT,
  message_id INTEGER,
  observed_at_ms INTEGER,
  confidence REAL
);

CREATE TABLE IF NOT EXISTS raw_messages (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  archive_id INTEGER,
  chunk_id TEXT,
  external_message_id TEXT UNIQUE,
  raw_uid TEXT, raw_name TEXT,
  raw_text TEXT, raw_html TEXT,
  raw_ts_ms INTEGER, raw_date TEXT,
  text_truncated INTEGER,
  parser_version TEXT
);

CREATE TABLE IF NOT EXISTS messages (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  external_message_id TEXT UNIQUE,
  conversation_id INTEGER NOT NULL,
  sender_person_id TEXT,
  sender_platform_uid TEXT,
  is_self INTEGER DEFAULT 0,
  message_kind TEXT DEFAULT 'user_message',
  ts_ms INTEGER,
  local_date TEXT,
  plain_text TEXT,
  display_text TEXT,
  semantic_text TEXT,
  search_text TEXT,
  reply_to_message_id TEXT,
  parse_confidence REAL DEFAULT 1.0,
  raw_message_id INTEGER,
  archive_id INTEGER
);
CREATE INDEX IF NOT EXISTS idx_messages_conv_ts ON messages(conversation_id, ts_ms);
CREATE INDEX IF NOT EXISTS idx_messages_conv_self ON messages(conversation_id, is_self);
CREATE INDEX IF NOT EXISTS idx_messages_sender ON messages(sender_person_id);
CREATE INDEX IF NOT EXISTS idx_messages_self ON messages(is_self);

CREATE TABLE IF NOT EXISTS message_segments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  message_id INTEGER NOT NULL,
  segment_index INTEGER,
  segment_type TEXT,
  text_content TEXT,
  metadata_json TEXT
);
CREATE INDEX IF NOT EXISTS idx_segments_msg ON message_segments(message_id);

CREATE TABLE IF NOT EXISTS message_mentions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  message_id INTEGER NOT NULL,
  segment_id INTEGER,
  raw_display_name TEXT,
  resolved_person_id TEXT,
  resolution_status TEXT DEFAULT 'unresolved',
  confidence REAL DEFAULT 0.0
);

CREATE TABLE IF NOT EXISTS message_relations (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  source_message_id INTEGER NOT NULL,
  target_message_id TEXT,
  relation_type TEXT,
  confidence REAL
);
CREATE INDEX IF NOT EXISTS idx_relations_src ON message_relations(source_message_id);

CREATE TABLE IF NOT EXISTS message_attachments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  message_id INTEGER NOT NULL,
  segment_id INTEGER,
  attachment_type TEXT,
  filename TEXT,
  resource_path TEXT,
  remote_url TEXT,
  width INTEGER, height INTEGER,
  size_text TEXT,
  resource_available INTEGER DEFAULT 0,
  metadata_json TEXT
);

CREATE TABLE IF NOT EXISTS system_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  message_id INTEGER NOT NULL,
  event_type TEXT,
  actor_person_id TEXT,
  target_person_id TEXT,
  actor_display_name TEXT,
  target_display_name TEXT,
  action_id TEXT,
  raw_text TEXT,
  metadata_json TEXT
);

CREATE TABLE IF NOT EXISTS episodes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  conversation_id INTEGER NOT NULL,
  start_ts_ms INTEGER, end_ts_ms INTEGER,
  summary TEXT,
  topic_tags_json TEXT,
  emotion_tags_json TEXT,
  importance REAL DEFAULT 0.5,
  confidence REAL DEFAULT 0.6,
  has_self INTEGER DEFAULT 0,
  self_message_ids_json TEXT,
  context_before_json TEXT,
  self_response_json TEXT,
  context_after_json TEXT,
  message_ids_json TEXT,
  created_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_episodes_conv ON episodes(conversation_id);

CREATE TABLE IF NOT EXISTS memories (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  memory_type TEXT,
  content TEXT,
  structured_data_json TEXT,
  importance REAL DEFAULT 0.5,
  confidence REAL DEFAULT 0.5,
  privacy_level TEXT DEFAULT 'private',
  review_status TEXT DEFAULT 'auto',
  valid_until_ms INTEGER,
  source_episode_id INTEGER,
  created_at TEXT, updated_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_memories_status ON memories(review_status);

CREATE TABLE IF NOT EXISTS memory_sources (
  memory_id INTEGER NOT NULL,
  message_id INTEGER NOT NULL,
  source_role TEXT,
  PRIMARY KEY (memory_id, message_id, source_role)
);

CREATE TABLE IF NOT EXISTS embeddings (
  object_type TEXT NOT NULL,
  object_id INTEGER NOT NULL,
  model TEXT NOT NULL,
  vector BLOB,
  created_at TEXT,
  PRIMARY KEY (object_type, object_id, model)
);

CREATE TABLE IF NOT EXISTS relationships (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  self_person_id TEXT,
  person_id TEXT,
  conversation_id INTEGER,
  relationship_type TEXT DEFAULT 'acquaintance',
  closeness REAL DEFAULT 0.3,
  trust_level REAL DEFAULT 0.3,
  status TEXT DEFAULT 'active',
  valid_from_ms INTEGER,
  valid_until_ms INTEGER,
  updated_at TEXT
);

CREATE TABLE IF NOT EXISTS conversation_personas (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  conversation_id INTEGER NOT NULL,
  period TEXT NOT NULL,
  period_start_ms INTEGER,
  period_end_ms INTEGER,
  profile_json TEXT,
  markdown_path TEXT,
  source_message_count INTEGER DEFAULT 0,
  covered_message_count INTEGER DEFAULT 0,
  segment_count INTEGER DEFAULT 0,
  model TEXT,
  created_at TEXT,
  updated_at TEXT,
  UNIQUE(conversation_id, period)
);
CREATE INDEX IF NOT EXISTS idx_conversation_personas_scope
  ON conversation_personas(conversation_id, period);

CREATE TABLE IF NOT EXISTS state_personas (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  conversation_persona_id INTEGER NOT NULL,
  segment_index INTEGER NOT NULL,
  label TEXT,
  start_ts_ms INTEGER,
  end_ts_ms INTEGER,
  source_message_ids_json TEXT,
  profile_json TEXT,
  markdown_path TEXT,
  search_text TEXT,
  created_at TEXT,
  updated_at TEXT,
  UNIQUE(conversation_persona_id, segment_index),
  FOREIGN KEY(conversation_persona_id) REFERENCES conversation_personas(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_state_personas_parent
  ON state_personas(conversation_persona_id, segment_index);

CREATE TABLE IF NOT EXISTS kv (
  key TEXT PRIMARY KEY,
  value TEXT
);

CREATE VIRTUAL TABLE IF NOT EXISTS fts_messages USING fts5(
  search_text, display_text,
  content='',
  tokenize='trigram'
);

CREATE VIRTUAL TABLE IF NOT EXISTS fts_memories USING fts5(
  content, topic_tags,
  content='',
  tokenize='trigram'
);
"""

PARSER_VERSION = "qce_parser_v1"


def now_str() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def connect(path: str | Path | None = None) -> sqlite3.Connection:
    db = path or config.DB_PATH
    conn = sqlite3.connect(str(db), timeout=60, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA busy_timeout=60000")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db(path: str | Path | None = None) -> sqlite3.Connection:
    conn = connect(path)
    conn.executescript(SCHEMA)
    conn.commit()
    return conn


def jdump(obj) -> str:
    return json.dumps(obj, ensure_ascii=False)


# ---------------------------------------------------------------- archives
def upsert_archive(conn, info: dict) -> int:
    cur = conn.execute(
        """INSERT INTO archives (file_path, filename, format, version, exporter_name, exporter_version,
           chat_type, chat_name, self_uid, self_uin, peer_uid, peer_uin, group_uin,
           total_messages, file_size, file_mtime, status, scanned_at)
           VALUES (:file_path,:filename,:format,:version,:exporter_name,:exporter_version,
           :chat_type,:chat_name,:self_uid,:self_uin,:peer_uid,:peer_uin,:group_uin,
           :total_messages,:file_size,:file_mtime,:status,:scanned_at)
           ON CONFLICT(file_path) DO UPDATE SET
             filename=excluded.filename, format=excluded.format, version=excluded.version,
             exporter_name=excluded.exporter_name, exporter_version=excluded.exporter_version,
             chat_type=excluded.chat_type, chat_name=excluded.chat_name,
             self_uid=excluded.self_uid, self_uin=excluded.self_uin,
             peer_uid=excluded.peer_uid, peer_uin=excluded.peer_uin, group_uin=excluded.group_uin,
             total_messages=excluded.total_messages, file_size=excluded.file_size,
             file_mtime=excluded.file_mtime, status=excluded.status, scanned_at=excluded.scanned_at""",
        info,
    )
    conn.commit()
    return cur.lastrowid


def archive_exists(conn, file_path: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM archives WHERE file_path=?", (file_path,)).fetchone()


def mark_archive_status(conn, file_path: str, status: str, imported=0, error=None):
    conn.execute(
        """UPDATE archives SET status=?, imported_messages=?, error=?, imported_at=?
           WHERE file_path=?""",
        (status, imported, error, now_str(), file_path),
    )
    conn.commit()


# ---------------------------------------------------------------- conversations
def get_or_create_conversation(conn, external_key: str, info: dict) -> int:
    row = conn.execute("SELECT id FROM conversations WHERE external_key=?", (external_key,)).fetchone()
    if row:
        cid = row["id"]
        conn.execute(
            """UPDATE conversations SET title=COALESCE(?,title), self_uid=COALESCE(?,self_uid),
               self_uin=COALESCE(?,self_uin), peer_uid=COALESCE(?,peer_uid),
               peer_uin=COALESCE(?,peer_uin), group_uin=COALESCE(?,group_uin),
               archive_count=archive_count+1, updated_at=?
               WHERE id=?""",
            (info.get("title"), info.get("self_uid"), info.get("self_uin"),
             info.get("peer_uid"), info.get("peer_uin"), info.get("group_uin"), now_str(), cid),
        )
        return cid
    cur = conn.execute(
        """INSERT INTO conversations (external_key, platform, type, title, self_uid, self_uin,
           peer_uid, peer_uin, group_uin, archive_count, created_at, updated_at)
           VALUES (?,?,?,?,?,?,?,?,?,1,?,?)""",
        (external_key, "qq", info.get("type"), info.get("title"), info.get("self_uid"),
         info.get("self_uin"), info.get("peer_uid"), info.get("peer_uin"), info.get("group_uin"),
         now_str(), now_str()),
    )
    return cur.lastrowid


# ---------------------------------------------------------------- people
def get_or_create_person(conn, person_id: str, kind: str, display_name: str,
                         avatar_url: str | None = None, aliases: list | None = None,
                         ts_ms: int | None = None) -> str:
    row = conn.execute("SELECT id FROM people WHERE id=?", (person_id,)).fetchone()
    aliases = aliases or []
    if row:
        conn.execute(
            """UPDATE people SET kind=?, canonical_name=COALESCE(NULLIF(?,''),canonical_name),
               avatar_url=COALESCE(?,avatar_url),
               first_seen_ms=CASE WHEN ? IS NULL THEN first_seen_ms ELSE MIN(first_seen_ms, ?) END,
               last_seen_ms=CASE WHEN ? IS NULL THEN last_seen_ms ELSE MAX(last_seen_ms, ?) END
               WHERE id=?""",
            (kind, display_name, avatar_url, ts_ms, ts_ms, ts_ms, ts_ms, person_id),
        )
        return person_id
    cur = conn.execute(
        """INSERT INTO people (id, kind, canonical_name, aliases_json, platform, avatar_url,
           first_seen_ms, last_seen_ms, metadata_json)
           VALUES (?,?,?,?,?,?,?,?,?)""",
        (person_id, kind, display_name, jdump(aliases), "qq", avatar_url, ts_ms, ts_ms, "{}"),
    )
    return person_id


def upsert_member(conn, conversation_id: int, person_id: str, display_name: str,
                  aliases: list | None, avatar_url: str | None, count: int,
                  first_ts: int | None, last_ts: int | None):
    aliases = aliases or []
    conn.execute(
        """INSERT INTO conversation_members (conversation_id, person_id, display_name, aliases_json,
           message_count, first_seen_ms, last_seen_ms, avatar_url)
           VALUES (?,?,?,?,?,?,?,?)
           ON CONFLICT(conversation_id, person_id) DO UPDATE SET
             display_name=excluded.display_name,
             aliases_json=excluded.aliases_json,
             message_count=MAX(conversation_members.message_count, excluded.message_count),
             first_seen_ms=CASE WHEN excluded.first_seen_ms IS NULL THEN conversation_members.first_seen_ms
                                ELSE MIN(conversation_members.first_seen_ms, excluded.first_seen_ms) END,
             last_seen_ms=CASE WHEN excluded.last_seen_ms IS NULL THEN conversation_members.last_seen_ms
                               ELSE MAX(conversation_members.last_seen_ms, excluded.last_seen_ms) END,
             avatar_url=COALESCE(excluded.avatar_url, conversation_members.avatar_url)""",
        (conversation_id, person_id, display_name, jdump(aliases), count, first_ts, last_ts, avatar_url),
    )


# ---------------------------------------------------------------- messages (batch import)
def message_exists(conn, external_id: str) -> bool:
    return conn.execute("SELECT 1 FROM messages WHERE external_message_id=?", (external_id,)).fetchone() is not None


def insert_raw_message(conn, raw: dict) -> int:
    cur = conn.execute(
        """INSERT OR IGNORE INTO raw_messages (archive_id, chunk_id, external_message_id, raw_uid,
           raw_name, raw_text, raw_html, raw_ts_ms, raw_date, text_truncated, parser_version)
           VALUES (:archive_id,:chunk_id,:external_message_id,:raw_uid,:raw_name,:raw_text,:raw_html,
           :raw_ts_ms,:raw_date,:text_truncated,:parser_version)""",
        raw,
    )
    return cur.lastrowid


def insert_message_full(conn, msg: dict) -> int:
    """msg: normalized message dict; inserts message + segments/mentions/relations/attachments/events + fts."""
    cur = conn.execute(
        """INSERT OR IGNORE INTO messages (external_message_id, conversation_id, sender_person_id,
           sender_platform_uid, is_self, message_kind, ts_ms, local_date, plain_text, display_text,
           semantic_text, search_text, reply_to_message_id, parse_confidence, raw_message_id, archive_id)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (msg["external_message_id"], msg["conversation_id"], msg.get("sender_person_id"),
         msg.get("sender_platform_uid"), 1 if msg.get("is_self") else 0, msg.get("message_kind", "user_message"),
         msg.get("ts_ms"), msg.get("local_date"), msg.get("plain_text", ""), msg.get("display_text", ""),
         msg.get("semantic_text", ""), msg.get("search_text", ""), msg.get("reply_to_message_id"),
         msg.get("parse_confidence", 1.0), msg.get("raw_message_id"), msg.get("archive_id")),
    )
    mid = cur.lastrowid
    if not mid:
        return 0
    seg_rows = []
    for i, seg in enumerate(msg.get("segments", [])):
        seg_rows.append((mid, i, seg.get("type"), seg.get("text") or "", jdump(seg)))
    conn.executemany(
        "INSERT INTO message_segments (message_id, segment_index, segment_type, text_content, metadata_json) VALUES (?,?,?,?,?)",
        seg_rows,
    )
    for m in msg.get("mentions", []):
        conn.execute(
            """INSERT INTO message_mentions (message_id, raw_display_name, resolved_person_id, resolution_status, confidence)
               VALUES (?,?,?,?,?)""",
            (mid, m.get("raw_display_name"), m.get("resolved_person_id"),
             m.get("resolution_status", "unresolved"), m.get("confidence", 0.0)),
        )
    if msg.get("reply_to_message_id"):
        conn.execute(
            "INSERT INTO message_relations (source_message_id, target_message_id, relation_type, confidence) VALUES (?,?,?,?)",
            (mid, msg["reply_to_message_id"], "reply_to", 1.0),
        )
    for a in msg.get("attachments", []):
        conn.execute(
            """INSERT INTO message_attachments (message_id, attachment_type, filename, resource_path,
               remote_url, width, height, size_text, resource_available, metadata_json)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (mid, a.get("attachment_type"), a.get("filename"), a.get("resource_path"),
             a.get("remote_url"), a.get("width"), a.get("height"), a.get("size_text"),
             1 if a.get("resource_available") else 0, jdump(a)),
        )
    if msg.get("system_event"):
        ev = msg["system_event"]
        conn.execute(
            """INSERT INTO system_events (message_id, event_type, actor_person_id, target_person_id,
               actor_display_name, target_display_name, action_id, raw_text, metadata_json)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (mid, ev.get("type"), ev.get("actor_person_id"), ev.get("target_person_id"),
             ev.get("actor_display_name"), ev.get("target_display_name"), ev.get("action_id"),
             ev.get("raw_text"), jdump(ev)),
        )
    try:
        conn.execute(
            "INSERT INTO fts_messages (rowid, search_text, display_text) VALUES (?,?,?)",
            (mid, msg.get("search_text", ""), msg.get("display_text", "")),
        )
    except sqlite3.OperationalError:
        pass
    return mid


# ---------------------------------------------------------------- recompute stats
def refresh_conversation_stats(conn):
    conn.execute(
        """UPDATE conversations SET
             message_count=(SELECT COUNT(*) FROM messages WHERE messages.conversation_id=conversations.id),
             first_ts_ms=(SELECT MIN(ts_ms) FROM messages WHERE messages.conversation_id=conversations.id),
             last_ts_ms=(SELECT MAX(ts_ms) FROM messages WHERE messages.conversation_id=conversations.id)"""
    )
    conn.commit()


def refresh_person_stats(conn):
    conn.execute(
        """UPDATE people SET
             message_count=(SELECT COUNT(*) FROM messages WHERE messages.sender_person_id=people.id),
             first_seen_ms=(SELECT MIN(ts_ms) FROM messages WHERE messages.sender_person_id=people.id),
             last_seen_ms=(SELECT MAX(ts_ms) FROM messages WHERE messages.sender_person_id=people.id)"""
    )
    conn.execute(
        """UPDATE conversation_members SET
             message_count=(SELECT COUNT(*) FROM messages WHERE messages.conversation_id=conversation_members.conversation_id
                              AND messages.sender_person_id=conversation_members.person_id),
             first_seen_ms=(SELECT MIN(ts_ms) FROM messages WHERE messages.conversation_id=conversation_members.conversation_id
                              AND messages.sender_person_id=conversation_members.person_id),
             last_seen_ms=(SELECT MAX(ts_ms) FROM messages WHERE messages.conversation_id=conversation_members.conversation_id
                              AND messages.sender_person_id=conversation_members.person_id)"""
    )
    conn.commit()


def db_stats(conn) -> dict:
    def one(sql):
        r = conn.execute(sql).fetchone()
        return r[0] if r else 0

    return {
        "messages": one("SELECT COUNT(*) FROM messages"),
        "self_messages": one("SELECT COUNT(*) FROM messages WHERE is_self=1"),
        "raw_messages": one("SELECT COUNT(*) FROM raw_messages"),
        "people": one("SELECT COUNT(*) FROM people"),
        "conversations": one("SELECT COUNT(*) FROM conversations"),
        "private_conversations": one("SELECT COUNT(*) FROM conversations WHERE type='private'"),
        "group_conversations": one("SELECT COUNT(*) FROM conversations WHERE type='group'"),
        "episodes": one("SELECT COUNT(*) FROM episodes"),
        "memories": one("SELECT COUNT(*) FROM memories"),
        "archives_scanned": one("SELECT COUNT(*) FROM archives"),
        "archives_done": one("SELECT COUNT(*) FROM archives WHERE status='done'"),
        "archives_empty": one("SELECT COUNT(*) FROM archives WHERE status='skipped_empty'"),
        "archives_error": one("SELECT COUNT(*) FROM archives WHERE status='error'"),
    }


def list_conversations(conn, ctype: str | None = None, q: str | None = None, limit: int = 500):
    """会话列表：消息统计直接从 messages 聚合（导入过程中也准确）。"""
    sql = """SELECT c.id, c.external_key, c.platform, c.type, c.title,
                    c.self_uid, c.self_uin, c.peer_uid, c.peer_uin, c.group_uin,
                    c.archive_count, c.created_at, c.updated_at,
                    COALESCE(m.cnt, 0) AS message_count,
                    m.max_ts AS last_ts_ms,
                    COALESCE(s.self_cnt, 0) AS self_messages
             FROM conversations c
             LEFT JOIN (SELECT conversation_id, COUNT(*) cnt, MAX(ts_ms) max_ts
                        FROM messages GROUP BY conversation_id) m ON m.conversation_id = c.id
             LEFT JOIN (SELECT conversation_id, COUNT(*) self_cnt FROM messages
                        WHERE is_self=1 GROUP BY conversation_id) s ON s.conversation_id = c.id
             WHERE 1=1"""
    args = []
    if ctype:
        sql += " AND c.type=?"
        args.append(ctype)
    if q:
        sql += " AND c.title LIKE ?"
        args.append(f"%{q}%")
    sql += " ORDER BY m.max_ts DESC LIMIT ?"
    args.append(limit)
    return conn.execute(sql, args).fetchall()
