"""读取 QQ Chat Exporter 压缩包：manifest、chunk（安全截取 JSON）、目录扫描。"""
from __future__ import annotations

import json
import os
import re
import zipfile
from pathlib import Path

CHUNK_CALLBACK = "__QCE_CHUNK__"
MSGID_CALLBACK = "__QCE_MSGID_INDEX__"


class QCEFormatError(Exception):
    pass


def read_manifest(zf: zipfile.ZipFile) -> dict:
    if "data/manifest.json" not in zf.namelist():
        raise QCEFormatError("missing data/manifest.json")
    raw = zf.read("data/manifest.json")
    try:
        return json.loads(raw.decode("utf-8"))
    except Exception as e:
        raise QCEFormatError(f"manifest.json parse error: {e}")


def extract_messages_array(source: str) -> list[dict]:
    """从 chunk JS 中安全截取 messages JSON 数组，不执行任何 JS。"""
    if CHUNK_CALLBACK not in source:
        raise QCEFormatError("unknown chunk callback")
    marker = "messages:["
    pos = source.find(marker)
    if pos < 0:
        raise QCEFormatError("chunk has no messages:[ marker")
    start = pos + len("messages:")
    end = _match_bracket(source, start, "[", "]")
    if end < 0:
        raise QCEFormatError("chunk messages array is not closed")
    array_text = source[start:end + 1]
    try:
        return json.loads(array_text)
    except Exception as e:
        raise QCEFormatError(f"chunk messages json error: {e}")


def _match_bracket(text: str, start: int, open_ch: str, close_ch: str) -> int:
    """??????? JSON ???????? \" ????"""
    depth = 0
    i = start
    n = len(text)
    in_str = False
    while i < n:
        c = text[i]
        if in_str:
            if c == "\\" and i + 1 < n:
                i += 2
                continue
            if c == '"':
                in_str = False
            i += 1
            continue
        if c == '"':
            in_str = True
        elif c == open_ch:
            depth += 1
        elif c == close_ch:
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def conversation_external_key(manifest: dict) -> str:
    chat = manifest.get("chat", {})
    ctype = chat.get("type", "private")
    self_uin = chat.get("selfUin") or ""
    if ctype == "group":
        gid = chat.get("peerUid") or chat.get("peerUin") or ""
        return f"qq:group:{self_uin}:{gid}"
    peer = chat.get("peerUin") or chat.get("peerUid") or ""
    return f"qq:private:{self_uin}:{peer}"


def scan_archive_info(path: str | Path) -> dict:
    """读取一个 zip 的 manifest，返回导入所需的元信息。"""
    path = str(path)
    st = os.stat(path)
    with zipfile.ZipFile(path) as zf:
        manifest = read_manifest(zf)
    chat = manifest.get("chat", {})
    stats = manifest.get("stats", {})
    return {
        "file_path": path,
        "filename": os.path.basename(path),
        "format": manifest.get("format"),
        "version": manifest.get("version"),
        "exporter_name": (manifest.get("exporter") or {}).get("name"),
        "exporter_version": (manifest.get("exporter") or {}).get("version"),
        "chat_type": chat.get("type", "private"),
        "chat_name": chat.get("name", ""),
        "self_uid": chat.get("selfUid"),
        "self_uin": chat.get("selfUin"),
        "peer_uid": chat.get("peerUid"),
        "peer_uin": chat.get("peerUin"),
        "group_uin": chat.get("peerUid") if chat.get("type") == "group" else None,
        "total_messages": stats.get("totalMessages", 0),
        "first_time": stats.get("firstTime"),
        "last_time": stats.get("lastTime"),
        "senders": manifest.get("senders", []),
        "chunks": manifest.get("chunks", []),
        "file_size": st.st_size,
        "file_mtime": st.st_mtime,
        "export_time": manifest.get("exportTime"),
    }


def iter_archives(data_dir: str | Path):
    """递归遍历 data 目录下的所有 zip。"""
    data_dir = Path(data_dir)
    if not data_dir.exists():
        return
    for root, _dirs, files in os.walk(data_dir):
        for f in sorted(files):
            if f.lower().endswith(".zip"):
                yield Path(root) / f
