"""SnowLuma OneBot 11 adapter：HTTP 动作 + WebSocket 实时事件。"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import secrets
import socket
import struct
import threading
import time
import urllib.error
import urllib.request
from collections import deque
from pathlib import Path
from urllib.parse import urlparse

from . import config


class SnowLumaError(RuntimeError):
    pass


def _deep_merge(base: dict, overlay: dict) -> dict:
    result = dict(base)
    for key, value in overlay.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        elif isinstance(value, list) and isinstance(result.get(key), list):
            current = list(result[key])
            positions = {
                str(item.get("name")): index for index, item in enumerate(current)
                if isinstance(item, dict) and item.get("name")
            }
            for item in value:
                name = str(item.get("name")) if isinstance(item, dict) and item.get("name") else ""
                if name and name in positions and isinstance(current[positions[name]], dict):
                    current[positions[name]] = _deep_merge(current[positions[name]], item)
                else:
                    current.append(item)
            result[key] = current
        else:
            result[key] = value
    return result


def _connect_host(value) -> str:
    host = str(value or "127.0.0.1")
    return "127.0.0.1" if host in {"0.0.0.0", "::", "[::]"} else host


def _network_nodes(value) -> list[dict]:
    if isinstance(value, dict):
        return [value]
    if isinstance(value, list):
        return [item for item in value if isinstance(item, dict)]
    return []


def _message_text(message, raw_message: str | None = None) -> str:
    if isinstance(message, str):
        return message.strip()
    parts = []
    labels = {
        "image": "[图片]", "face": "[表情]", "record": "[语音]", "video": "[视频]",
        "file": "[文件]", "json": "[卡片]", "xml": "[卡片]", "forward": "[转发消息]",
        "reply": "[回复]", "dice": "[骰子]", "rps": "[猜拳]", "poke": "[戳一戳]",
    }
    for segment in message or []:
        if not isinstance(segment, dict):
            continue
        kind = str(segment.get("type") or "")
        data = segment.get("data") if isinstance(segment.get("data"), dict) else {}
        if kind == "text":
            parts.append(str(data.get("text") or ""))
        elif kind == "at":
            parts.append(f"@{data.get('name') or data.get('qq') or ''}")
        elif kind in labels:
            parts.append(labels[kind])
        elif kind:
            parts.append(f"[{kind}]")
    text = "".join(parts).strip()
    return text or str(raw_message or "").strip()


def _message_mentions(message, raw_message: str | None = None) -> list[str]:
    """Extract mentioned account IDs from OneBot segments or common raw encodings."""
    values = []
    if isinstance(message, list):
        for segment in message:
            if not isinstance(segment, dict) or str(segment.get("type") or "") != "at":
                continue
            data = segment.get("data") if isinstance(segment.get("data"), dict) else {}
            value = data.get("qq") or data.get("user_id") or data.get("target_id")
            value = str(value or "").strip()
            if value:
                values.append(value)
    raw_values = []
    if isinstance(message, str):
        raw_values.append(message)
    if raw_message:
        raw_values.append(str(raw_message))
    for raw in raw_values:
        values.extend(re.findall(r"\[CQ:at,[^\]]*?qq=([^,\]]+)", raw, flags=re.I))
        values.extend(re.findall(r"(?<![\w@])@(\d{5,20})(?!\d)", raw))
    out = []
    seen = set()
    for value in values:
        normalized = str(value).strip()
        if normalized and normalized not in seen:
            seen.add(normalized)
            out.append(normalized)
    return out


class _WebSocket:
    """足够连接本地 OneBot WS Server 的 RFC 6455 客户端。"""

    def __init__(self, url: str, token: str, timeout: float = 75.0):
        parsed = urlparse(url)
        if parsed.scheme != "ws" or not parsed.hostname:
            raise SnowLumaError("SnowLuma WebSocket 地址无效")
        port = parsed.port or 80
        self.sock = socket.create_connection((parsed.hostname, port), timeout=5.0)
        self._rx_buffer = bytearray()
        self.sock.settimeout(timeout)
        key = base64.b64encode(secrets.token_bytes(16)).decode("ascii")
        path = parsed.path or "/"
        if parsed.query:
            path += "?" + parsed.query
        headers = [
            f"GET {path} HTTP/1.1",
            f"Host: {parsed.hostname}:{port}",
            "Upgrade: websocket",
            "Connection: Upgrade",
            f"Sec-WebSocket-Key: {key}",
            "Sec-WebSocket-Version: 13",
        ]
        if token:
            headers.append(f"Authorization: Bearer {token}")
        self.sock.sendall(("\r\n".join(headers) + "\r\n\r\n").encode("ascii"))
        response = self._read_headers()
        first = response.split("\r\n", 1)[0]
        if " 101 " not in first:
            self.close()
            raise SnowLumaError(f"SnowLuma WebSocket 握手失败：{first}")
        expected = base64.b64encode(hashlib.sha1(
            (key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode("ascii")
        ).digest()).decode("ascii")
        response_headers = {}
        for line in response.split("\r\n")[1:]:
            if ":" in line:
                name, value = line.split(":", 1)
                response_headers[name.strip().lower()] = value.strip()
        if response_headers.get("sec-websocket-accept") != expected:
            self.close()
            raise SnowLumaError("SnowLuma WebSocket 握手校验失败")

    def _read_headers(self) -> str:
        data = bytearray()
        while b"\r\n\r\n" not in data and len(data) < 65536:
            chunk = self.sock.recv(4096)
            if not chunk:
                break
            data.extend(chunk)
        marker = data.find(b"\r\n\r\n")
        if marker < 0:
            raise SnowLumaError("SnowLuma WebSocket 握手响应不完整")
        self._rx_buffer.extend(data[marker + 4:])
        return bytes(data[:marker + 4]).decode("iso-8859-1", errors="replace")

    def _recv_exact(self, size: int) -> bytes:
        data = bytearray()
        if self._rx_buffer:
            take = min(size, len(self._rx_buffer))
            data.extend(self._rx_buffer[:take])
            del self._rx_buffer[:take]
        while len(data) < size:
            chunk = self.sock.recv(size - len(data))
            if not chunk:
                raise ConnectionError("SnowLuma WebSocket 已断开")
            data.extend(chunk)
        return bytes(data)

    def _send_frame(self, opcode: int, payload: bytes = b"") -> None:
        mask = secrets.token_bytes(4)
        length = len(payload)
        head = bytearray([0x80 | opcode])
        if length < 126:
            head.append(0x80 | length)
        elif length <= 0xFFFF:
            head.append(0x80 | 126)
            head.extend(struct.pack("!H", length))
        else:
            head.append(0x80 | 127)
            head.extend(struct.pack("!Q", length))
        head.extend(mask)
        head.extend(bytes(value ^ mask[i % 4] for i, value in enumerate(payload)))
        self.sock.sendall(head)

    def receive_text(self) -> str | None:
        fragments = bytearray()
        text_started = False
        while True:
            first, second = self._recv_exact(2)
            final, opcode = bool(first & 0x80), first & 0x0F
            masked = bool(second & 0x80)
            length = second & 0x7F
            if length == 126:
                length = struct.unpack("!H", self._recv_exact(2))[0]
            elif length == 127:
                length = struct.unpack("!Q", self._recv_exact(8))[0]
            if length > 16 * 1024 * 1024:
                raise SnowLumaError("SnowLuma WebSocket 帧过大")
            mask = self._recv_exact(4) if masked else b""
            payload = self._recv_exact(length)
            if masked:
                payload = bytes(value ^ mask[i % 4] for i, value in enumerate(payload))
            if opcode == 0x8:
                return None
            if opcode == 0x9:
                self._send_frame(0xA, payload)
                continue
            if opcode == 0xA:
                continue
            if opcode == 0x1:
                text_started = True
                fragments.extend(payload)
            elif opcode == 0x0 and text_started:
                fragments.extend(payload)
            else:
                continue
            if final:
                return bytes(fragments).decode("utf-8", errors="replace")

    def close(self) -> None:
        sock = getattr(self, "sock", None)
        if sock:
            try:
                sock.close()
            except Exception:
                pass
            self.sock = None


class SnowLumaClient:
    def __init__(self, root: str | Path | None = None):
        self.root = Path(root) if root else self._discover_root()
        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._ws: _WebSocket | None = None
        self._connected = False
        self._connection_generation = 0
        self._online = False
        self._good = False
        self._last_error = ""
        self._connected_at: float | None = None
        self._self_id = ""
        self._buffers: dict[tuple[str, str], deque[dict]] = {}
        self._history_refreshed: dict[tuple[str, str], float] = {}
        self._history_generation: dict[tuple[str, str], int] = {}
        self._seen_ids: deque[str] = deque(maxlen=2000)
        self._seen_set: set[str] = set()
        self._logs: deque[dict] = deque(maxlen=80)

    @staticmethod
    def _discover_root() -> Path:
        env = os.environ.get("SNOWLUMA_DIR")
        if env:
            return Path(env)
        candidates = sorted(config.PROJECT_ROOT.glob("SnowLuma-v*-win-x64"), reverse=True)
        return candidates[0] if candidates else config.PROJECT_ROOT / "SnowLuma-v1.14.0-win-x64"

    def _config(self) -> dict:
        files = sorted(
            path for path in (self.root / "config").glob("onebot_*.json")
            if re.fullmatch(r"onebot_\d+\.json", path.name)
        )
        if not files:
            raise SnowLumaError(f"未找到 SnowLuma OneBot 配置：{self.root / 'config'}")
        requested_account = str(os.environ.get("SNOWLUMA_ACCOUNT") or "").strip()
        if requested_account:
            selected = next((path for path in files if path.stem == f"onebot_{requested_account}"), None)
            if not selected:
                raise SnowLumaError("SNOWLUMA_ACCOUNT 对应的 OneBot 配置不存在")
        else:
            selected = files[0]
        try:
            data = json.loads(selected.read_text(encoding="utf-8"))
            global_path = self.root / "config" / "onebot.json"
            if global_path.exists() and data.get("mode") != "snapshot":
                global_data = json.loads(global_path.read_text(encoding="utf-8"))
                data = _deep_merge(global_data, data)
        except Exception as exc:
            raise SnowLumaError(f"SnowLuma OneBot 配置读取失败：{exc}") from exc
        networks = data.get("networks") or {}
        http_nodes = [node for node in _network_nodes(networks.get("httpServers"))
                      if node.get("enabled") is not False]
        ws_nodes = [node for node in _network_nodes(networks.get("wsServers"))
                    if node.get("enabled") is not False and str(node.get("role") or "Universal") in {"Event", "Universal"}]
        http = http_nodes[0] if http_nodes else None
        ws = next((node for node in ws_nodes if str(node.get("role") or "Universal") == "Universal"),
                  ws_nodes[0] if ws_nodes else None)
        if not http or not ws:
            raise SnowLumaError("SnowLuma 需要同时启用 OneBot HTTP Server 和 WS Server")
        return {
            "account": selected.stem.removeprefix("onebot_"),
            "http_url": f"http://{_connect_host(http.get('host'))}:{int(http.get('port') or 3000)}{http.get('path') or '/'}",
            "http_token": str(http.get("accessToken") or ""),
            "ws_url": f"ws://{_connect_host(ws.get('host'))}:{int(ws.get('port') or 3001)}{ws.get('path') or '/'}",
            "ws_token": str(ws.get("accessToken") or ""),
        }

    def _log(self, kind: str, message: str) -> None:
        with self._lock:
            self._logs.append({"kind": kind, "message": message, "time": time.strftime("%H:%M:%S")})

    def _action(self, action: str, params: dict | None = None, timeout: int = 10):
        cfg = self._config()
        url = cfg["http_url"].rstrip("/") + "/" + action
        request = urllib.request.Request(
            url,
            data=json.dumps(params or {}, ensure_ascii=False).encode("utf-8"),
            method="POST",
        )
        request.add_header("Content-Type", "application/json")
        if cfg["http_token"]:
            request.add_header("Authorization", f"Bearer {cfg['http_token']}")
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                result = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise SnowLumaError(f"SnowLuma HTTP {exc.code}") from exc
        except urllib.error.URLError as exc:
            raise SnowLumaError(f"无法连接 SnowLuma：{exc.reason}") from exc
        except Exception as exc:
            raise SnowLumaError(f"SnowLuma 请求失败：{exc}") from exc
        if result.get("status") != "ok" or int(result.get("retcode") or 0) != 0:
            wording = str(result.get("wording") or result.get("message") or "动作失败")[:160]
            raise SnowLumaError(f"SnowLuma {action} 失败：{wording}")
        return result.get("data")

    def ensure_listener(self) -> None:
        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            self._stop_event.clear()
            self._thread = threading.Thread(target=self._listen_loop, name="snowluma-events", daemon=True)
            self._thread.start()

    def close(self) -> None:
        self._stop_event.set()
        with self._lock:
            thread = self._thread
            ws = self._ws
        if ws:
            ws.close()
        if thread and thread is not threading.current_thread():
            thread.join(timeout=2.0)

    def _listen_loop(self) -> None:
        delay = 1.0
        while not self._stop_event.is_set():
            ws = None
            try:
                cfg = self._config()
                ws = _WebSocket(cfg["ws_url"], cfg["ws_token"])
                with self._lock:
                    self._ws = ws
                    self._connected = True
                    self._connection_generation += 1
                    self._last_error = ""
                    self._connected_at = time.time()
                self._log("connect", "SnowLuma 事件流已连接")
                delay = 1.0
                while not self._stop_event.is_set():
                    raw = ws.receive_text()
                    if raw is None:
                        raise ConnectionError("事件流已关闭")
                    try:
                        event = json.loads(raw)
                    except Exception:
                        continue
                    if isinstance(event, dict):
                        self._handle_event(event)
            except Exception as exc:
                with self._lock:
                    self._connected = False
                    self._last_error = str(exc)[:180]
                if not self._stop_event.is_set():
                    self._log("error", f"SnowLuma 事件流断开，准备重连：{str(exc)[:120]}")
                    self._stop_event.wait(delay)
                    delay = min(delay * 2, 15.0)
            finally:
                if ws:
                    ws.close()
                with self._lock:
                    if self._ws is ws:
                        self._ws = None
        with self._lock:
            self._connected = False

    def _remember_id(self, event_id: str) -> bool:
        if not event_id:
            return True
        with self._lock:
            if event_id in self._seen_set:
                return False
            if len(self._seen_ids) == self._seen_ids.maxlen:
                old = self._seen_ids.popleft()
                self._seen_set.discard(old)
            self._seen_ids.append(event_id)
            self._seen_set.add(event_id)
        return True

    def _handle_event(self, event: dict) -> None:
        if event.get("self_id"):
            with self._lock:
                self._self_id = str(event["self_id"])
        event_status = event.get("status") if isinstance(event.get("status"), dict) else None
        if event_status is not None:
            with self._lock:
                self._online = bool(event_status.get("online", self._online))
                self._good = bool(event_status.get("good", self._good))
        if event.get("post_type") not in {"message", "message_sent"}:
            return
        message_type = str(event.get("message_type") or "")
        if message_type not in {"private", "group"}:
            return
        event_id = str(event.get("message_id") or "")
        if not self._remember_id(f"{message_type}:{event_id}" if event_id else ""):
            return
        user_id = str(event.get("user_id") or "")
        is_self = event.get("post_type") == "message_sent" or bool(self._self_id and user_id == self._self_id)
        target_id = str(event.get("group_id") or "") if message_type == "group" else user_id
        if is_self and message_type == "private":
            target_id = str(event.get("target_id") or event.get("peer_id") or target_id)
        if not target_id:
            return
        item = self._event_item(event, message_type, target_id)
        if not item:
            return
        with self._lock:
            self._merge_items(message_type, target_id, [item])

    def _event_item(self, event: dict, message_type: str, target_id: str) -> dict | None:
        """把实时事件或历史记录统一为自动回复状态机使用的消息。"""
        user_id = str(event.get("user_id") or "")
        is_self = event.get("post_type") == "message_sent" or bool(self._self_id and user_id == self._self_id)
        message = event.get("message")
        raw_message = event.get("raw_message")
        content = _message_text(message, raw_message)
        if not content:
            return None
        mention_user_ids = _message_mentions(message, raw_message)
        with self._lock:
            self_id = self._self_id
        sender = event.get("sender") if isinstance(event.get("sender"), dict) else {}
        sender_name = str(sender.get("card") or sender.get("nickname") or "").strip()
        event_id = str(event.get("message_id") or "")
        item = {
            "speaker": "self" if is_self else "other",
            "is_self": is_self,
            "sender": sender_name,
            "content": content,
            "fingerprint": event_id or hashlib.sha256(
                f"{message_type}\x1f{target_id}\x1f{user_id}\x1f{content}\x1f{event.get('time')}".encode("utf-8")
            ).hexdigest()[:24],
            "message_id": event_id,
            "sender_id": user_id,
            "mention_user_ids": mention_user_ids,
            "mentions_self": bool(self_id and self_id in mention_user_ids),
            "mentions_all": "all" in {value.casefold() for value in mention_user_ids},
            "time": event.get("time"),
            "sequence": event.get("message_seq") or event.get("real_id") or 0,
        }
        return item

    def _merge_items(self, target_type: str, target_id: str, items: list[dict]) -> int:
        key = (target_type, target_id)
        existing = list(self._buffers.get(key, ()))
        existing_fingerprints = {str(item.get("fingerprint") or "") for item in existing}
        merged: dict[str, dict] = {}
        order: list[str] = []
        for item in existing + items:
            fingerprint = str(item.get("fingerprint") or "")
            if not fingerprint:
                continue
            if fingerprint not in merged:
                order.append(fingerprint)
            merged[fingerprint] = item
        values = [merged[fingerprint] for fingerprint in order]
        values.sort(key=lambda item: (
            int(item.get("time") or 0),
            int(item.get("sequence") or 0),
            order.index(str(item.get("fingerprint") or "")),
        ))
        self._buffers[key] = deque(values[-200:], maxlen=200)
        return len({
            str(item.get("fingerprint") or "") for item in items
            if item.get("fingerprint") and str(item.get("fingerprint")) not in existing_fingerprints
        })

    def _refresh_history(self, target_type: str, target_id: str) -> int:
        key = (target_type, target_id)
        action = "get_friend_msg_history" if target_type == "private" else "get_group_msg_history"
        id_key = "user_id" if target_type == "private" else "group_id"
        value = int(target_id) if target_id.isdigit() else target_id
        data = self._action(action, {
            id_key: value,
            "message_id": 0,
            "count": 50,
            "reverse_order": True,
        }) or {}
        rows = data.get("messages") if isinstance(data, dict) else []
        try:
            account = self._config()["account"]
        except Exception:
            account = ""
        with self._lock:
            if account:
                self._self_id = str(account)
        items = []
        for row in rows or []:
            if not isinstance(row, dict):
                continue
            item = self._event_item(row, target_type, target_id)
            if item:
                items.append(item)
        with self._lock:
            added = self._merge_items(target_type, target_id, items)
            self._history_refreshed[key] = time.monotonic()
        return added

    def status(self) -> dict:
        self.ensure_listener()
        configured = False
        try:
            cfg = self._config()
            configured = True
            if cfg.get("account"):
                with self._lock:
                    self._self_id = str(cfg["account"])
            data = self._action("get_status", {}, timeout=4) or {}
            http_online = bool(data.get("online", True))
            http_good = bool(data.get("good", True))
            http_error = ""
            with self._lock:
                self._online = http_online
                self._good = http_good
        except Exception as exc:
            http_online = False
            http_good = False
            http_error = str(exc)[:180]
        with self._lock:
            return {
                "configured": configured,
                "connected": self._connected,
                "online": http_online,
                "good": http_good,
                "self_id": self._self_id,
                "error": http_error or self._last_error,
                "connected_at": self._connected_at,
                "buffered_targets": len(self._buffers),
                "logs": list(self._logs)[-30:],
            }

    def automation_state(self) -> dict:
        self.ensure_listener()
        with self._lock:
            connected = self._connected
            online = self._online
            good = self._good
            error = self._last_error
        ready = connected and online and good
        return {
            "enabled": ready,
            "ready": ready,
            "arming": False,
            "error": error or ("SnowLuma QQ 账号尚未就绪" if connected and not ready else ""),
        }

    def list_targets(self, target_type: str) -> list[dict]:
        if target_type == "private":
            rows = self._action("get_friend_list", {}) or []
            targets = []
            for row in rows:
                target_id = str(row.get("user_id") or "")
                if target_id:
                    targets.append({
                        "id": target_id,
                        "name": str(row.get("remark") or row.get("nickname") or target_id),
                        "nickname": str(row.get("nickname") or ""),
                        "type": "private",
                    })
            targets.sort(key=lambda item: item["name"].casefold())
            return targets
        if target_type == "group":
            rows = self._action("get_group_list", {}) or []
            targets = []
            for row in rows:
                target_id = str(row.get("group_id") or "")
                if target_id:
                    targets.append({
                        "id": target_id,
                        "name": str(row.get("group_remark") or row.get("group_name") or target_id),
                        "member_count": row.get("member_count"),
                        "type": "group",
                    })
            targets.sort(key=lambda item: item["name"].casefold())
            return targets
        raise SnowLumaError("目标类型必须是 private 或 group")

    def snapshot(self, conversation: dict) -> dict:
        self.ensure_listener()
        target_type = str(conversation.get("target_type") or "")
        target_id = str(conversation.get("target_id") or "")
        if target_type not in {"private", "group"} or not target_id:
            return {"ok": False, "message": "未选择 SnowLuma 自动回复目标"}
        key = (target_type, target_id)
        with self._lock:
            generation = self._connection_generation
            history_loaded = key in self._history_refreshed
            history_generation = self._history_generation.get(key, -1)
        history_resynced = False
        if not history_loaded or history_generation != generation:
            try:
                added = self._refresh_history(target_type, target_id)
            except Exception as exc:
                return {"ok": False, "message": f"SnowLuma 历史消息读取失败：{exc}"}
            with self._lock:
                self._history_generation[key] = generation
            history_resynced = history_loaded and added > 0
        with self._lock:
            if not self._connected:
                return {"ok": False, "message": self._last_error or "SnowLuma 事件流尚未连接"}
            messages = list(self._buffers.get((target_type, target_id), ()))
            self_id = self._self_id
        return {
            "ok": True,
            "header": "",
            "conversation_type": target_type,
            "messages": messages,
            "self_id": self_id,
            "source": "snowluma",
            "history_resynced": history_resynced,
            "observed_at": time.time(),
        }

    def send(self, target_type: str, target_id: str, text: str, *,
             reply_to: str | None = None, mention: str | None = None) -> dict:
        target_id = str(target_id or "").strip()
        text = str(text or "").strip()
        if target_type not in {"private", "group"} or not target_id:
            return {"ok": False, "message": "未选择 SnowLuma 发送目标"}
        if not text:
            return {"ok": False, "message": "发送内容为空"}
        action = "send_private_msg" if target_type == "private" else "send_group_msg"
        id_key = "user_id" if target_type == "private" else "group_id"
        message = []
        if target_type == "group" and reply_to:
            message.append({"type": "reply", "data": {"id": str(reply_to)}})
        if target_type == "group" and mention:
            message.append({"type": "at", "data": {"qq": str(mention)}})
            message.append({"type": "text", "data": {"text": " "}})
        message.append({"type": "text", "data": {"text": text}})
        try:
            data = self._action(action, {
                id_key: int(target_id) if target_id.isdigit() else target_id,
                "message": message,
            }) or {}
        except Exception as exc:
            return {"ok": False, "message": str(exc)}
        local = {
            "speaker": "self", "is_self": True, "sender": "", "content": text,
            "fingerprint": str(data.get("message_id") or hashlib.sha256(
                f"self\x1f{target_type}\x1f{target_id}\x1f{text}\x1f{time.time_ns()}".encode("utf-8")
            ).hexdigest()[:24]),
            "message_id": str(data.get("message_id") or ""), "time": int(time.time()),
            "sender_id": self._self_id,
        }
        with self._lock:
            self._buffers.setdefault((target_type, target_id), deque(maxlen=200)).append(local)
        self._log("send", f"已通过 SnowLuma 发送（{len(text)} 字）")
        return {"ok": True, "message": "已通过 SnowLuma 发送", "method": "snowluma",
                "message_id": data.get("message_id"), "reply_to": reply_to or "",
                "mention": mention or ""}


CLIENT = SnowLumaClient()
