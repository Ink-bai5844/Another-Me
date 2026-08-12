"""消息标准化：把原始消息 + 解析出的 segments 转成规范化消息字典。"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

from .. import db
from . import html_parser

TZ = timezone(timedelta(hours=8), name="Asia/Shanghai")


def _fmt_ts(ts_ms: int) -> str:
    try:
        return datetime.fromtimestamp(ts_ms / 1000, TZ).isoformat(timespec="seconds")
    except Exception:
        return ""


def _short(s: str, n: int = 60) -> str:
    s = s.replace("\n", " ")
    return s if len(s) <= n else s[:n] + "…"


def segment_to_text(seg: dict, shorten_quotes: bool = True) -> str:
    t = seg.get("type")
    if t == "text":
        return seg.get("text") or ""
    if t == "mention":
        return "@" + (seg.get("display_name") or "")
    if t == "reply":
        name = seg.get("quoted_sender_name") or "未知"
        q = _short(seg.get("quoted_text") or "", 40) if shorten_quotes else (seg.get("quoted_text") or "")
        return f"[回复 {name}: {q}]"
    if t == "image":
        return "[图片]"
    if t == "sticker":
        return "[表情包]"
    if t == "market_sticker":
        return f"[商城表情:{seg.get('label') or '未知'}]"
    if t == "native_emoji":
        label = (seg.get("label") or "").lstrip("/")
        return f"[QQ表情:{label}]" if label else "[QQ表情]"
    if t == "file":
        return f"[文件:{seg.get('filename') or '未知'}]"
    if t == "video":
        return "[视频]"
    if t == "link":
        return seg.get("url") or seg.get("display_text") or "[链接]"
    if t == "link_card":
        return f"[链接:{seg.get('title') or '未知'}]"
    if t == "forward_bundle":
        items = seg.get("items") or []
        return f"[转发消息 {len(items)}条]"
    return ""


def build_texts(segments: list[dict]) -> tuple[str, str, str]:
    """返回 (display_text, semantic_text, search_text)。"""
    parts = [segment_to_text(s) for s in segments if segment_to_text(s)]
    display = " ".join(p for p in parts if p).strip()
    return display, display, display


def normalize_message(raw: dict, parsed: dict, ctx: dict) -> dict:
    """ctx: {conversation_id, self_uid, self_uin, self_name, member_by_uid, alias_lookup}"""
    uid = raw.get("uid") or ""
    name = raw.get("name") or ""
    is_self = bool(uid and ctx.get("self_uid") and uid == ctx["self_uid"])
    ts_ms = raw.get("ts")
    local_date = raw.get("date")

    segments = parsed.get("segments", [])
    system_event = parsed.get("system_event")
    kind = parsed.get("message_kind", "user_message")

    reply_to = None
    for seg in segments:
        if seg.get("type") == "reply":
            reply_to = seg.get("target_message_id")
            break

    # 提及解析
    mentions = []
    alias_lookup = ctx.get("alias_lookup") or {}
    for seg in segments:
        if seg.get("type") != "mention":
            continue
        name_m = seg.get("display_name") or ""
        resolved = None
        status = "unresolved"
        conf = 0.0
        candidates = alias_lookup.get(name_m)
        if candidates:
            if len(candidates) == 1:
                resolved = candidates[0]
                status = "resolved"
                conf = 0.95
            else:
                status = "ambiguous"
                conf = 0.1
        mentions.append({"raw_display_name": name_m, "resolved_person_id": resolved,
                         "resolution_status": status, "confidence": conf})

    # 附件
    attachments = []
    for seg in segments:
        t = seg.get("type")
        if t == "image":
            attachments.append({"attachment_type": "image", "filename": seg.get("filename"),
                                "resource_path": seg.get("resource_path"), "remote_url": seg.get("remote_url"),
                                "width": seg.get("width"), "height": seg.get("height"), "resource_available": False})
        elif t == "sticker":
            attachments.append({"attachment_type": "sticker", "filename": seg.get("filename"),
                                "resource_path": seg.get("resource_path"), "remote_url": seg.get("remote_url"),
                                "resource_available": False})
        elif t == "file":
            attachments.append({"attachment_type": "file", "filename": seg.get("filename"),
                                "resource_path": seg.get("resource_path"), "size_text": seg.get("size_text"),
                                "resource_available": False})
        elif t == "video":
            attachments.append({"attachment_type": "video", "filename": seg.get("filename"),
                                "resource_path": seg.get("resource_path"), "resource_available": False})
        elif t == "link":
            attachments.append({"attachment_type": "link", "filename": seg.get("display_text"),
                                "remote_url": seg.get("url"), "resource_available": False})

    display = " ".join(segment_to_text(s) for s in segments if segment_to_text(s)).strip()
    if not display:
        display = (raw.get("text") or "").strip()

    if kind == "system_event" and system_event:
        display = system_event.get("raw_text") or display
        semantic = f"系统事件：{display}"
        search = display
    else:
        sender_for_text = (ctx.get("self_name") or "我") if is_self else (name or "对方")
        semantic = f"{sender_for_text} 说：“{display}”"
        search = display
        for m in mentions:
            if m["raw_display_name"]:
                search += f" @{m['raw_display_name']}"
        if reply_to:
            search += " 回复原消息"

    parse_conf = 1.0
    if reply_to is None and any(s.get("type") == "reply" for s in segments):
        parse_conf = 0.6
    if any(m["resolution_status"] in ("unresolved", "ambiguous") for m in mentions):
        parse_conf = min(parse_conf, 0.6)

    sender_person_id = uid if uid and uid not in ("未知", "", "unknown") else None
    return {
        "external_message_id": raw.get("id"),
        "conversation_id": ctx["conversation_id"],
        "sender_person_id": sender_person_id,
        "sender_platform_uid": uid,
        "sender_name": name,
        "is_self": is_self,
        "message_kind": kind,
        "ts_ms": ts_ms,
        "local_date": local_date,
        "plain_text": display,
        "display_text": display,
        "semantic_text": semantic,
        "search_text": search,
        "reply_to_message_id": reply_to,
        "parse_confidence": parse_conf,
        "raw_message_id": raw.get("_raw_id"),
        "archive_id": ctx.get("archive_id"),
        "segments": segments,
        "mentions": mentions,
        "attachments": attachments,
        "system_event": system_event,
    }
