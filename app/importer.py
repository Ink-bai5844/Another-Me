"""导入器：扫描 data 目录，解析 QQ Chat Exporter 压缩包并写入 SQLite。"""
from __future__ import annotations

import json
import os
import threading
import time
import traceback
import zipfile

from . import config, db
from .qce import chunk as qce_chunk
from .qce import html_parser, normalizer


class ImportManager:
    def __init__(self, data_dir: str | None = None):
        self.data_dir = str(data_dir or config.DATA_DIR)
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._cancel = False
        self.scan_results: list[dict] = []
        self.state = {
            "phase": "idle",          # idle / scanning / importing / finalizing / done / error
            "current_archive": "",
            "archives_done": 0,
            "archives_total": 0,
            "messages_done": 0,
            "messages_total": 0,
            "errors": [],
            "started_at": None,
            "finished_at": None,
            "message": "",
        }

    # ------------------------------------------------------------ 扫描
    def scan(self, force: bool = False) -> list[dict]:
        with self._lock:
            if self.scan_results and not force:
                return self.scan_results
        self.state["phase"] = "scanning"
        self.state["message"] = "正在扫描聊天记录目录…"
        results = []
        conn = db.connect()
        try:
            for p in qce_chunk.iter_archives(self.data_dir):
                try:
                    info = qce_chunk.scan_archive_info(p)
                    info["_skip_empty"] = info["total_messages"] == 0 and not info["chunks"]
                    db.upsert_archive(conn, {
                        "file_path": info["file_path"], "filename": info["filename"],
                        "format": info.get("format"), "version": info.get("version"),
                        "exporter_name": info.get("exporter_name"), "exporter_version": info.get("exporter_version"),
                        "chat_type": info.get("chat_type"), "chat_name": info.get("chat_name"),
                        "self_uid": info.get("self_uid"), "self_uin": info.get("self_uin"),
                        "peer_uid": info.get("peer_uid"), "peer_uin": info.get("peer_uin"),
                        "group_uin": info.get("group_uin"),
                        "total_messages": info.get("total_messages") or 0,
                        "file_size": info.get("file_size"), "file_mtime": info.get("file_mtime"),
                        "status": "skipped_empty" if info["_skip_empty"] else "scanned",
                        "scanned_at": db.now_str(),
                    })
                    results.append(info)
                except Exception as e:
                    results.append({"file_path": str(p), "filename": os.path.basename(str(p)),
                                    "_skip_empty": False, "error": str(e), "total_messages": 0,
                                    "chat_type": "?", "chat_name": "?", "export_time": ""})
                    db.upsert_archive(conn, {
                        "file_path": str(p), "filename": os.path.basename(str(p)),
                        "format": None, "version": None, "exporter_name": None, "exporter_version": None,
                        "chat_type": "?", "chat_name": "?", "self_uid": None, "self_uin": None,
                        "peer_uid": None, "peer_uin": None, "group_uin": None,
                        "total_messages": 0, "file_size": os.path.getsize(str(p)),
                        "file_mtime": os.path.getmtime(str(p)),
                        "status": "error", "scanned_at": db.now_str(),
                    })
            with self._lock:
                self.scan_results = results
            self.state["phase"] = "idle"
            self.state["message"] = f"扫描完成，共 {len(results)} 个压缩包"
            return results
        finally:
            conn.close()

    def sorted_archives(self) -> list[dict]:
        """按会话最新导出优先排序，保证同一会话重复导出时先导入数据最全的版本。"""
        def sort_key(info):
            return (
                info.get("chat_type", ""),
                info.get("chat_name", ""),
                info.get("export_time") or "",
                info.get("file_path", ""),
            )
        return sorted(self.scan_results, key=sort_key, reverse=True)

    # ------------------------------------------------------------ 导入
    @property
    def busy(self) -> bool:
        return self.state["phase"] in ("scanning", "importing", "finalizing")

    def start(self, limit: int | None = None, paths: list[str] | None = None,
              finalize: bool = True):
        if self.busy:
            return False
        self._cancel = False
        # 同步初始化状态，避免竞态：调用方立即能看到「导入中」
        with self._lock:
            targets = self.scan_results or []
        if paths:
            targets = [t for t in targets if t.get("file_path") in paths]
        nonempty = [t for t in targets if not t.get("_skip_empty")]
        self.state.update({
            "phase": "importing", "started_at": db.now_str(), "finished_at": None,
            "archives_done": 0, "archives_total": len(nonempty),
            "messages_done": 0,
            "messages_total": sum(t.get("total_messages") or 0 for t in nonempty),
            "errors": [], "message": "开始导入…",
        })
        self._thread = threading.Thread(target=self._run, args=(limit, paths, finalize), daemon=True)
        self._thread.start()
        return True

    def cancel(self):
        self._cancel = True

    def _run(self, limit, paths, finalize):
        conn = db.connect()
        t0 = time.time()
        try:
            with self._lock:
                targets = self.scan_results or self.scan()
            if paths:
                targets = [t for t in targets if t.get("file_path") in paths]
            nonempty = [t for t in targets if not t.get("_skip_empty")]
            self.state["archives_total"] = len(nonempty)
            self.state["messages_total"] = sum(t.get("total_messages") or 0 for t in nonempty)
            ordered = self.sorted_archives()
            if paths:
                ordered = [t for t in ordered if t.get("file_path") in paths]
            done = 0
            for info in ordered:
                if self._cancel:
                    self.state["message"] = "已取消"
                    break
                if info.get("_skip_empty"):
                    continue
                if limit is not None and done >= limit:
                    break
                self.state["current_archive"] = info["filename"]
                try:
                    imported = self._import_archive(conn, info)
                    self.state["messages_done"] += imported
                except Exception as e:
                    err = f"{info['filename']}: {e}"
                    self.state["errors"].append(err)
                    db.mark_archive_status(conn, info["file_path"], "error", error=err[:500])
                    traceback.print_exc()
                done += 1
                self.state["archives_done"] = done

            self.state["phase"] = "finalizing"
            self.state["message"] = "正在汇总统计…"
            db.refresh_conversation_stats(conn)
            db.refresh_person_stats(conn)

            if finalize and not self._cancel:
                from . import segmenter
                self.state["message"] = "正在生成对话片段…"
                n = segmenter.segment_all(conn, progress=self._progress_cb)
                self.state["message"] = f"生成对话片段 {n} 个"

            self.state["phase"] = "done" if not self._cancel else "idle"
            self.state["finished_at"] = db.now_str()
            self.state["message"] = (self.state["message"] or "") + f"，耗时 {int(time.time()-t0)}s"
        except Exception:
            self.state["phase"] = "error"
            self.state["message"] = traceback.format_exc()[-1000:]
            traceback.print_exc()
        finally:
            conn.close()

    def _progress_cb(self, done, total):
        self.state["message"] = f"正在生成对话片段… {done}/{total}"

    def _import_archive(self, conn, info: dict) -> int:
        path = info["file_path"]
        db.mark_archive_status(conn, path, "importing")
        conn.commit()
        with zipfile.ZipFile(path) as zf:
            manifest = qce_chunk.read_manifest(zf)
            chat = manifest.get("chat", {})
            ctype = chat.get("type", "private")
            self_uid = chat.get("selfUid") or ""
            self_uin = chat.get("selfUin") or ""
            self_name = chat.get("selfName") or ""
            peer_uid = chat.get("peerUid")
            peer_uin = chat.get("peerUin")
            group_uin = peer_uid if ctype == "group" else None
            key = qce_chunk.conversation_external_key(manifest)
            title = chat.get("name") or "未知会话"

            conv_id = db.get_or_create_conversation(conn, key, {
                "type": ctype, "title": title, "self_uid": self_uid, "self_uin": self_uin,
                "peer_uid": peer_uid, "peer_uin": peer_uin, "group_uin": group_uin,
            })

            # 创建 self 人物
            if self_uid:
                db.get_or_create_person(conn, self_uid, "self", self_name or "我", None, [], None)
                db.upsert_member(conn, conv_id, self_uid, self_name or "我", [], None, 0, None, None)

            # 发送者列表 -> 人物 + 成员
            member_by_uid = {}
            alias_lookup = {}
            for s in manifest.get("senders", []):
                uid = s.get("uid") or ""
                dname = s.get("displayName") or ""
                aliases = s.get("aliases") or []
                if not uid:
                    continue
                kind = "self" if uid == self_uid else ("contact" if ctype == "private" else "group_member")
                db.get_or_create_person(conn, uid, kind, dname, s.get("avatar"), aliases, None)
                db.upsert_member(conn, conv_id, uid, dname, aliases, s.get("avatar"),
                                 s.get("count") or 0, None, None)
                member_by_uid[uid] = {"name": dname, "avatar": s.get("avatar")}
                for a in [dname] + aliases:
                    if a:
                        alias_lookup.setdefault(a, [])
                        if uid not in alias_lookup[a]:
                            alias_lookup[a].append(uid)

            # 从数据库补充该会话的历史成员（用于 @ 消歧）
            for row in conn.execute(
                "SELECT person_id, display_name, aliases_json FROM conversation_members WHERE conversation_id=?",
                (conv_id,),
            ):
                uid = row["person_id"]
                if uid not in member_by_uid:
                    member_by_uid[uid] = {"name": row["display_name"] or ""}
                names = [row["display_name"]] if row["display_name"] else []
                try:
                    names += json.loads(row["aliases_json"] or "[]")
                except Exception:
                    pass
                for a in names:
                    if a:
                        alias_lookup.setdefault(a, [])
                        if uid not in alias_lookup[a]:
                            alias_lookup[a].append(uid)

            ctx = {
                "conversation_id": conv_id,
                "self_uid": self_uid,
                "self_uin": self_uin,
                "self_name": self_name or "我",
                "member_by_uid": member_by_uid,
                "alias_lookup": alias_lookup,
                "archive_id": None,
            }

            # 查/建 archive 行
            row = conn.execute("SELECT id FROM archives WHERE file_path=?", (path,)).fetchone()
            ctx["archive_id"] = row["id"] if row else None

            imported = 0
            for ch_info in manifest.get("chunks", []):
                if self._cancel:
                    break
                chunk_id = ch_info.get("id")
                chunk_file = ch_info.get("file")
                if not chunk_file:
                    continue
                source = zf.read(chunk_file).decode("utf-8", errors="replace")
                messages = qce_chunk.extract_messages_array(source)
                for raw in messages:
                    if self._cancel:
                        break
                    ext_id = raw.get("id")
                    if not ext_id or db.message_exists(conn, ext_id):
                        continue
                    try:
                        parsed = html_parser.parse_message_html(raw.get("html") or "")
                        raw_id = db.insert_raw_message(conn, {
                            "archive_id": ctx["archive_id"], "chunk_id": chunk_id,
                            "external_message_id": ext_id, "raw_uid": raw.get("uid"),
                            "raw_name": raw.get("name"), "raw_text": raw.get("text"),
                            "raw_html": raw.get("html"), "raw_ts_ms": raw.get("ts"),
                            "raw_date": raw.get("date"),
                            "text_truncated": 1 if raw.get("textTruncated") else 0,
                            "parser_version": db.PARSER_VERSION,
                        })
                        raw["_raw_id"] = raw_id
                        norm = normalizer.normalize_message(raw, parsed, ctx)
                        if db.insert_message_full(conn, norm):
                            imported += 1
                            # 别名观察：消息中出现的名称与成员显示名不同时记录
                            nm = raw.get("name")
                            mb = member_by_uid.get(raw.get("uid"))
                            if nm and mb and nm != mb.get("name"):
                                conn.execute(
                                    """INSERT OR IGNORE INTO alias_observations
                                       (person_id, conversation_id, alias, alias_source, message_id, observed_at_ms, confidence)
                                       VALUES (?,?,?,?,?,?,?)""",
                                    (raw.get("uid"), conv_id, nm, "message_name", norm["raw_message_id"],
                                     raw.get("ts") or 0, 0.9),
                                )
                    except Exception as e:
                        self.state["errors"].append(f"{info['filename']} {ext_id}: {e}")
                        if len(self.state["errors"]) > 200:
                            break
                conn.commit()
            db.mark_archive_status(conn, path, "done", imported=imported)
            conn.commit()
            return imported
