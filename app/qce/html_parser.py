"""QQ Chat Exporter HTML 结构解析。

导出器 HTML 是稳定的生成结构，这里用带位置信息的正则扫描 + 标签匹配来还原
「有序 segments」，不执行任何 JavaScript。原始 HTML 始终保留在 raw_messages 中，
未来可通过 parser_version 重新解析。
"""
from __future__ import annotations

import html as html_mod
import re

MAX_FORWARD_DEPTH = 8

_TAG_RE = re.compile(r"<([a-zA-Z0-9-]+)((?:\"[^\"]*\"|'[^']*'|[^\"'>])*)>", re.S)
_ATTR_RE = re.compile(r'([a-zA-Z_:][-a-zA-Z0-9_:.]*)\s*=\s*("[^"]*"|\'[^\']*\')')


def parse_attrs(attr_text: str) -> dict:
    out = {}
    for name, val in _ATTR_RE.findall(attr_text):
        out[name] = val[1:-1] if val[:1] in "\"'" else val
    return out


def strip_tags(s: str) -> str:
    s = re.sub(r"<[^>]+>", "", s)
    return html_mod.unescape(s)


def match_div(text: str, open_pos: int) -> int:
    """从 <div ...> 开始，返回与之匹配的 </div> 结束位置（含 >）。只统计 div 标签。"""
    depth = 0
    i = open_pos
    n = len(text)
    while i < n:
        lt = text.find("<", i)
        if lt < 0:
            return -1
        gt = text.find(">", lt)
        if gt < 0:
            return -1
        tag_text = text[lt:gt + 1]
        m = re.match(r"<(/?)(div)\b", tag_text, re.I)
        if m:
            if m.group(1) == "/":
                depth -= 1
                if depth == 0:
                    return gt
            else:
                depth += 1
        i = gt + 1
    return -1


def _div_ranges(text: str, class_pattern: str):
    """找到所有 class 匹配的 div 块 (start, end)。"""
    out = []
    for m in re.finditer(r'<div\b([^>]*class="[^"]*"[^>]*)>', text):
        attrs = parse_attrs(m.group(1))
        classes = attrs.get("class", "").split()
        if class_pattern in classes:
            end = match_div(text, m.start())
            if end > 0:
                out.append((m.start(), end))
    return out




def top_level_ranges(ranges: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Keep only top-level ranges not contained by another range."""
    out = []
    for r in ranges:
        if not any(o != r and o[0] <= r[0] and r[1] <= o[1] for o in ranges):
            out.append(r)
    return sorted(out)

# ---------------------------------------------------------------- 各类块解析
def parse_reply_block(block: str) -> dict:
    attrs_m = re.search(r'<div\b([^>]*)>', block)
    attrs = parse_attrs(attrs_m.group(1)) if attrs_m else {}
    data = {
        "type": "reply",
        "target_message_id": attrs.get("data-reply-to"),
        "quoted_sender_name": None,
        "quoted_time_text": None,
        "quoted_text": "",
        "has_attachment": False,
    }
    m = re.search(r"<strong>(.*?)</strong>", block, re.S)
    if m:
        data["quoted_sender_name"] = strip_tags(m.group(1)).strip()
    m = re.search(r'class="reply-content-time"[^>]*>(.*?)<', block, re.S)
    if m:
        data["quoted_time_text"] = strip_tags(m.group(1)).strip()
    # 引用正文（用标签匹配避免提前截断）
    tm = re.search(r'<div class="reply-content-text">', block)
    if tm:
        end = match_div(block, tm.start())
        if end > 0:
            data["quoted_text"] = strip_tags(block[tm.start():end + 1]).strip()
    else:
        am = re.search(r'<div class="reply-content-attachment">', block)
        if am:
            end = match_div(block, am.start())
            if end > 0:
                data["has_attachment"] = True
                data["quoted_text"] = strip_tags(block[am.start():end + 1]).strip()
    data["quoted_text"] = data["quoted_text"][:300]
    return data


def _iter_images(text: str):
    """按位置顺序返回 (pos, image类segment)，不含头像/系统图。"""
    out = []
    for m in re.finditer(r"<img\b[^>]*>", text, re.S):
        attrs = parse_attrs(m.group(0))
        classes = attrs.get("class", "").split()
        if "market-face" in classes:
            out.append((m.start(), {
                "type": "market_sticker",
                "label": attrs.get("alt") or attrs.get("title") or "",
                "remote_url": attrs.get("src"),
                "fallback_url": attrs.get("fallback_url") or attrs.get("data-fallback"),
            }))
        elif any("face-emoji" in c for c in classes):
            out.append((m.start(), {
                "type": "native_emoji", "label": attrs.get("alt") or attrs.get("title") or "",
                "remote_url": attrs.get("src"),
            }))
        elif "sticker-img" in classes or "sticker" in classes:
            out.append((m.start(), {
                "type": "sticker", "resource_path": attrs.get("src"),
                "filename": attrs.get("alt") or attrs.get("title"),
                "remote_url": attrs.get("src"),
            }))
        else:
            if any(c in classes for c in ("avatar", "avatar-fallback", "reply-content-thumb",
                                          "system-message-image", "face-emoji-image")):
                continue
            out.append((m.start(), {
                "type": "image", "resource_path": attrs.get("src"),
                "filename": attrs.get("alt") or attrs.get("title"),
                "remote_url": attrs.get("src"),
                "width": _int_or_none(attrs.get("width")),
                "height": _int_or_none(attrs.get("height")),
            }))
    return out


def _int_or_none(s):
    try:
        return int(s) if s else None
    except (TypeError, ValueError):
        return None


def parse_forward_block(block: str, depth: int = 0) -> dict:
    if depth > MAX_FORWARD_DEPTH:
        return {"type": "forward_bundle", "parse_error": "max_depth_exceeded", "items": []}
    title = "转发消息"
    m = re.search(r'<div class="forward-card-header">(.*?)</div>', block, re.S)
    if m:
        title = strip_tags(m.group(1)).strip() or title
    items = []
    for lm in re.finditer(r'<div class="forward-card-line">', block):
        end = match_div(block, lm.start())
        if end <= 0:
            continue
        line = block[lm.start():end + 1]
        sender = None
        sm = re.search(r'<span class="forward-card-sender">(.*?)</span>', line, re.S)
        if sm:
            sender = strip_tags(sm.group(1)).rstrip(":").strip()
        items.append({"sender_display_name": sender, "segments": parse_forward_line_body(line)})
    return {"type": "forward_bundle", "title": title, "items": items, "nested": depth > 0}


def parse_forward_line_body(line: str) -> list[dict]:
    segs = []
    ranges = []
    for fsm in re.finditer(r'<div class="forward-card"', line):
        end = match_div(line, fsm.start())
        if end > 0:
            ranges.append((fsm.start(), end))
            segs.append(parse_forward_block(line[fsm.start():end + 1], depth=1))

    def outside(pos):
        return not any(s <= pos < e for s, e in ranges)

    for pos, seg in _iter_images(line):
        if outside(pos):
            segs.append(seg)
    remain = line
    for s, e in sorted(ranges, reverse=True):
        remain = remain[:s] + remain[e:]
    text = strip_tags(remain).strip()
    if text and not (len(segs) == 1 and segs[0].get("type") in ("image", "sticker")):
        segs.append({"type": "text", "text": text})
    return segs


def parse_system_event(block: str) -> dict:
    sm = re.search(r'<div class="system-message">(.*?)</div>', block, re.S)
    body = sm.group(1) if sm else block
    raw_text = strip_tags(body).strip()
    action_id = None
    link_m = re.search(r'href="[^"]*actionId=(\d+)"', body)
    if link_m:
        action_id = link_m.group(1)
    ev_type = "unknown_system_event"
    actor = None
    target = None
    if "撤回了一条消息" in raw_text:
        ev_type = "recall"
        actor = raw_text.split("撤回了一条消息")[0].strip() or None
    elif "精华消息" in raw_text:
        ev_type = "group_essence_added"
        m = re.match(r"([^将]+)将([^的]+)的消息", raw_text)
        if m:
            actor, target = m.group(1).strip(), m.group(2).strip()
    elif action_id is not None or any(k in raw_text for k in ("戳了戳", "拍了拍", "揉了揉", "喷了喷", "亲了亲")):
        ev_type = "nudge"
        parts = re.split(r"<a\b.*?</a>", body, flags=re.S)
        if len(parts) >= 2:
            actor = strip_tags(parts[0]).strip() or None
            target = strip_tags(parts[1]).strip() or None
        else:
            for k in ("戳了戳", "拍了拍", "揉了揉", "喷了喷", "亲了亲"):
                if k in raw_text:
                    actor, target = raw_text.split(k, 1)
                    actor = actor.strip() or None
                    target = target.strip() or None
                    break
    elif "加入了群聊" in raw_text:
        ev_type = "group_member_join"
    elif "退出群聊" in raw_text or "移出群聊" in raw_text:
        ev_type = "group_member_leave"
    elif "邀请" in raw_text:
        ev_type = "group_invite"
    return {
        "type": ev_type,
        "action_id": action_id,
        "raw_text": raw_text[:500],
        "actor_display_name": actor,
        "target_display_name": target,
    }


# ---------------------------------------------------------------- 主入口
def parse_message_html(html: str) -> dict:
    """返回 {message_kind, segments, system_event}。"""
    sys_ranges = _div_ranges(html, "system-message-container")
    if sys_ranges:
        block = html[sys_ranges[0][0]:sys_ranges[0][1]]
        ev = parse_system_event(block)
        return {"message_kind": "system_event", "segments": [], "system_event": ev}

    reply_ranges = top_level_ranges(_div_ranges(html, "reply-content"))
    forward_ranges = top_level_ranges(_div_ranges(html, "forward-card"))
    # ?????????????? img/text ????????
    ignore_ranges = (_div_ranges(html, "avatar") + _div_ranges(html, "message-header")
                     + _div_ranges(html, "date-divider") + sys_ranges)

    segments: list[dict] = []
    for start, end in sorted(reply_ranges):
        segments.append(parse_reply_block(html[start:end]))
    for start, end in sorted(forward_ranges):
        segments.append(parse_forward_block(html[start:end]))

    masked = sorted(reply_ranges + forward_ranges + sys_ranges + ignore_ranges)

    def outside(pos: int) -> bool:
        return not any(s <= pos < e for s, e in masked)

    candidates: list[tuple[int, dict]] = []

    for m in re.finditer(r'<span class="text-content">(.*?)</span>', html, re.S):
        if outside(m.start()):
            txt = strip_tags(m.group(1))
            if txt:
                candidates.append((m.start(), {"type": "text", "text": txt}))

    for m in re.finditer(r'<span class="at-mention">(.*?)</span>', html, re.S):
        if outside(m.start()):
            raw = strip_tags(m.group(1)).strip()
            candidates.append((m.start(), {"type": "mention", "display_name": raw.lstrip("@").strip(),
                                           "raw_text": raw}))

    for pos, seg in _iter_images(html):
        if outside(pos):
            candidates.append((pos, seg))

    # image-content div 分支（防止个别 img 无 src 的情况遗漏）
    for start, end in _div_ranges(html, "image-content"):
        if outside(start):
            im = re.search(r"<img\b[^>]*>", html[start:end])
            if im:
                attrs = parse_attrs(im.group(0))
                candidates.append((start, {
                    "type": "image", "resource_path": attrs.get("src"),
                    "filename": attrs.get("alt") or attrs.get("title"),
                    "remote_url": attrs.get("src"),
                    "width": _int_or_none(attrs.get("width")),
                    "height": _int_or_none(attrs.get("height")),
                }))

    for m in re.finditer(r'<div\b([^>]*class="video-bubble"[^>]*)>', html):
        if outside(m.start()):
            attrs = parse_attrs(m.group(1))
            candidates.append((m.start(), {"type": "video", "filename": attrs.get("data-name"),
                                           "resource_path": attrs.get("data-src")}))

    for m in re.finditer(r'<a\b([^>]*class="message-file[^"]*"[^>]*)>(.*?)</a>', html, re.S):
        if outside(m.start()):
            attrs = parse_attrs(m.group(1))
            fname = re.search(r'<span class="fname">(.*?)</span>', m.group(2), re.S)
            fsize = re.search(r'<span class="fsize">(.*?)</span>', m.group(2), re.S)
            candidates.append((m.start(), {
                "type": "file",
                "filename": strip_tags(fname.group(1)).strip() if fname else attrs.get("href"),
                "size_text": strip_tags(fsize.group(1)).strip() if fsize else None,
                "resource_path": attrs.get("href"),
            }))

    for m in re.finditer(r'<a\b([^>]*class="msg-link"[^>]*)>(.*?)</a>', html, re.S):
        if outside(m.start()):
            attrs = parse_attrs(m.group(1))
            candidates.append((m.start(), {"type": "link", "url": attrs.get("href"),
                                           "display_text": strip_tags(m.group(2)).strip() or attrs.get("href")}))

    for start, end in _div_ranges(html, "json-card"):
        if outside(start):
            block = html[start:end]
            title = re.search(r'<div class="json-title">(.*?)</div>', block, re.S)
            desc = re.search(r'<div class="json-description">(.*?)</div>', block, re.S)
            url = re.search(r'<a\b([^>]*)>(.*?)</a>', block, re.S)
            candidates.append((start, {
                "type": "link_card",
                "title": strip_tags(title.group(1)).strip() if title else "",
                "description": strip_tags(desc.group(1)).strip() if desc else "",
                "url": parse_attrs(url.group(1)).get("href") if url else None,
            }))

    candidates.sort(key=lambda x: x[0])
    for _pos, seg in candidates:
        if not _duplicate_segment(segments, seg):
            segments.append(seg)

    has_forward = any(s.get("type") == "forward_bundle" for s in segments)
    has_text = any(s.get("type") == "text" and s.get("text") for s in segments)
    if not segments:
        return {"message_kind": "user_message", "segments": [], "system_event": None}
    kind = "forward_bundle" if (has_forward and not has_text) else "user_message"
    return {"message_kind": kind, "segments": segments, "system_event": None}


def _duplicate_segment(segments: list[dict], seg: dict) -> bool:
    if seg.get("type") not in ("image", "sticker", "market_sticker", "native_emoji"):
        return False
    src = seg.get("resource_path") or seg.get("remote_url") or seg.get("label")
    if not src:
        return False
    for s in segments:
        if s.get("type") == seg["type"]:
            s_src = s.get("resource_path") or s.get("remote_url") or s.get("label")
            if s_src and s_src == src:
                return True
    return False