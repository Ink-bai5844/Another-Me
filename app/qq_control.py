"""QQ 桌面控制：只识别与控制「当前打开的聊天」窗口，手动启动/关闭。

技术路径（按可用性依次尝试）：
1. UIAutomation（vendor/uiautomation）：找 QQ 窗口内的输入框（Edit），SetValue + 回车
2. 坐标回退：激活 QQ 窗口 → 点击底部输入区 → 剪贴板粘贴 → 回车

安全约束：
- 仅在用户手动「开始锁定」后生效，可随时「关闭控制」。
- 启动时锁定前台 QQ 窗口；聊天切换不自动停机，由用户手动控制启停。
"""
from __future__ import annotations

import ctypes
import hashlib
import re
import sys
import threading
import time
from ctypes import wintypes
from pathlib import Path

# vendor 依赖（uiautomation/comtypes），若已安装到项目 vendor 目录
_VENDOR = Path(__file__).resolve().parent.parent / "vendor"
if _VENDOR.exists() and str(_VENDOR) not in sys.path:
    sys.path.insert(0, str(_VENDOR))

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

QQ_PROCESS_NAMES = frozenset({"qq.exe", "qqex.exe"})
QQ_NT_CLASSES = ("Chrome_WidgetWin_1", "Chrome_WidgetWin_0", "Chrome_WidgetWin_2")


def is_qq_process(process_name: str | None) -> bool:
    """进程名统一按小写比较，避免 QQ.exe / qq.exe 的大小写差异。"""
    return (process_name or "").strip().lower() in QQ_PROCESS_NAMES


def is_qq_window(win: dict | None) -> bool:
    """只信任 QQ 进程，不用 Electron 类名猜测，避免误认 Chrome/VS Code。"""
    return bool(win and win.get("hwnd") and is_qq_process(win.get("process")))


def is_qq_nt(win: dict) -> bool:
    return (win.get("class") or "").startswith("Chrome_WidgetWin")


GENERIC_TITLES = {"qq", "qq.exe", ""}


def is_generic_title(title: str) -> bool:
    return (title or "").strip().lower() in GENERIC_TITLES

# ---------------------------------------------------------------- Win32 基础
_WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

# ctypes 默认把返回值当 32 位 int；窗口句柄和内存句柄在 64 位 Python 上必须显式声明。
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
user32.GetWindowTextLengthW.restype = ctypes.c_int
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowTextW.restype = ctypes.c_int
user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetClassNameW.restype = ctypes.c_int
user32.IsWindow.argtypes = [wintypes.HWND]
user32.IsWindow.restype = wintypes.BOOL
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsWindowVisible.restype = wintypes.BOOL
user32.IsIconic.argtypes = [wintypes.HWND]
user32.IsIconic.restype = wintypes.BOOL
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.GetWindowRect.restype = wintypes.BOOL
user32.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.GetClientRect.restype = wintypes.BOOL
user32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
user32.ClientToScreen.restype = wintypes.BOOL
user32.EnumWindows.argtypes = [_WNDENUMPROC, wintypes.LPARAM]
user32.EnumWindows.restype = wintypes.BOOL
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.ShowWindow.restype = wintypes.BOOL
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.SetForegroundWindow.restype = wintypes.BOOL
user32.BringWindowToTop.argtypes = [wintypes.HWND]
user32.BringWindowToTop.restype = wintypes.BOOL
user32.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
user32.AttachThreadInput.restype = wintypes.BOOL
user32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
user32.SetCursorPos.restype = wintypes.BOOL
user32.mouse_event.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.DWORD,
                               wintypes.DWORD, ctypes.c_size_t]
user32.keybd_event.argtypes = [wintypes.BYTE, wintypes.BYTE, wintypes.DWORD, ctypes.c_size_t]
user32.OpenClipboard.argtypes = [wintypes.HWND]
user32.OpenClipboard.restype = wintypes.BOOL
user32.EmptyClipboard.restype = wintypes.BOOL
user32.CloseClipboard.restype = wintypes.BOOL
user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
user32.SetClipboardData.restype = wintypes.HANDLE
kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
kernel32.GlobalAlloc.restype = wintypes.HANDLE
kernel32.GlobalLock.argtypes = [wintypes.HANDLE]
kernel32.GlobalLock.restype = ctypes.c_void_p
kernel32.GlobalUnlock.argtypes = [wintypes.HANDLE]
kernel32.GlobalUnlock.restype = wintypes.BOOL
kernel32.GlobalFree.argtypes = [wintypes.HANDLE]
kernel32.GlobalFree.restype = wintypes.HANDLE


class _PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", ctypes.c_size_t),
        ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", wintypes.LONG),
        ("dwFlags", wintypes.DWORD),
        ("szExeFile", ctypes.c_wchar * 260),
    ]


kernel32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
kernel32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_PROCESSENTRY32W)]
kernel32.Process32FirstW.restype = wintypes.BOOL
kernel32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_PROCESSENTRY32W)]
kernel32.Process32NextW.restype = wintypes.BOOL
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CloseHandle.restype = wintypes.BOOL


def _process_snapshot() -> dict[int, str]:
    """一次 Toolhelp 快照返回 pid -> exe，供窗口枚举和环境诊断复用。"""
    try:
        TH32CS_SNAPPROCESS = 0x00000002
        snap = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
        invalid_handle = ctypes.c_void_p(-1).value
        if not snap or snap == invalid_handle:
            return {}
        try:
            entry = _PROCESSENTRY32W()
            entry.dwSize = ctypes.sizeof(_PROCESSENTRY32W)
            ok = kernel32.Process32FirstW(snap, ctypes.byref(entry))
            processes = {}
            while ok:
                processes[int(entry.th32ProcessID)] = entry.szExeFile
                ok = kernel32.Process32NextW(snap, ctypes.byref(entry))
            return processes
        finally:
            kernel32.CloseHandle(snap)
    except Exception:
        return {}


def _process_name(pid: int) -> str:
    return _process_snapshot().get(pid, "")


def _window_title(hwnd) -> str:
    length = user32.GetWindowTextLengthW(hwnd)
    if length <= 0:
        return ""
    buf = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buf, length + 1)
    return buf.value


def _window_class(hwnd) -> str:
    buf = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buf, 256)
    return buf.value


def _window_rect(hwnd) -> tuple:
    rect = wintypes.RECT()
    if user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return (rect.left, rect.top, rect.right, rect.bottom)
    return (0, 0, 0, 0)


def enum_windows(visible_only: bool = True) -> list[dict]:
    """枚举顶层窗口，返回 [{hwnd, pid, process, class, title, rect, visible}]。"""
    results = []
    processes = _process_snapshot()

    @_WNDENUMPROC
    def _cb(hwnd, lparam):
        visible = bool(user32.IsWindowVisible(hwnd))
        if visible_only and not visible:
            return True
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        results.append({
            "hwnd": hwnd,
            "pid": pid.value,
            "process": processes.get(pid.value, ""),
            "class": _window_class(hwnd),
            "title": _window_title(hwnd),
            "rect": _window_rect(hwnd),
            "visible": visible,
        })
        return True

    user32.EnumWindows(_cb, 0)
    return results


def find_qq_windows(include_hidden: bool = True) -> list[dict]:
    """按进程名识别 QQ（QQ.exe / QQEX.exe），避免把 Chrome/VS Code 误判。

    include_hidden=True 时包含最小化/隐藏窗口（QQ 缩到托盘也能看到）。
    """
    windows = enum_windows(visible_only=not include_hidden)
    qq = []
    for w in windows:
        if is_qq_window(w):
            w = dict(w)
            w["title"] = w["title"] or "（无标题）"
            qq.append(w)
    # 可见窗口优先，其次按面积
    qq.sort(key=lambda w: (0 if w["visible"] else 1,
                           -((w["rect"][2] - w["rect"][0]) * (w["rect"][3] - w["rect"][1]))))
    return qq


def foreground_window() -> dict | None:
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return None
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return {
        "hwnd": hwnd,
        "pid": pid.value,
        "process": _process_name(pid.value),
        "class": _window_class(hwnd),
        "title": _window_title(hwnd),
        "rect": _window_rect(hwnd),
    }


def activate_window(hwnd) -> bool:
    """把窗口带到前台并恢复。"""
    user32.ShowWindow(hwnd, 9)  # SW_RESTORE
    user32.SetForegroundWindow(hwnd)
    time.sleep(0.15)
    if user32.GetForegroundWindow() != hwnd:
        # 前台锁定（如窗口处于后台）时，用 AttachThreadInput 提高成功率
        try:
            fg = user32.GetForegroundWindow()
            fg_tid = user32.GetWindowThreadProcessId(fg, None)
            cur_tid = kernel32.GetCurrentThreadId()
            target_tid = user32.GetWindowThreadProcessId(hwnd, None)
            if fg_tid:
                user32.AttachThreadInput(cur_tid, fg_tid, True)
            if target_tid:
                user32.AttachThreadInput(cur_tid, target_tid, True)
            user32.BringWindowToTop(hwnd)
            user32.SetForegroundWindow(hwnd)
            if fg_tid:
                user32.AttachThreadInput(cur_tid, fg_tid, False)
            if target_tid:
                user32.AttachThreadInput(cur_tid, target_tid, False)
        except Exception:
            pass
    time.sleep(0.15)
    return user32.GetForegroundWindow() == hwnd


def set_clipboard(text: str) -> bool:
    """用 CF_UNICODETEXT 写剪贴板（无第三方依赖）。"""
    opened = False
    handle = None
    transferred = False
    try:
        # 剪贴板可能被 QQ/浏览器短暂占用，做一个很短的有界重试。
        for _ in range(10):
            if user32.OpenClipboard(None):
                opened = True
                break
            time.sleep(0.03)
        if not opened:
            return False
        user32.EmptyClipboard()
        data = (text + "\0").encode("utf-16-le")
        handle = kernel32.GlobalAlloc(0x0042, len(data))  # GMEM_MOVEABLE|GMEM_ZEROINIT
        if not handle:
            return False
        ptr = kernel32.GlobalLock(handle)
        if not ptr:
            return False
        ctypes.memmove(ptr, data, len(data))
        kernel32.GlobalUnlock(handle)
        transferred = bool(user32.SetClipboardData(13, handle))  # CF_UNICODETEXT
        return transferred
    except Exception:
        return False
    finally:
        if opened:
            try:
                user32.CloseClipboard()
            except Exception:
                pass
        if handle and not transferred:
            try:
                kernel32.GlobalFree(handle)
            except Exception:
                pass


_KEYEVENTF_KEYUP = 0x0002
_VK_CONTROL = 0x11
_VK_V = 0x56
_VK_RETURN = 0x0D


def send_key(vk: int, up: bool = False):
    flags = _KEYEVENTF_KEYUP if up else 0
    user32.keybd_event(vk, 0, flags, 0)
    time.sleep(0.03)


def paste_and_enter():
    send_key(_VK_CONTROL)
    send_key(_VK_V)
    send_key(_VK_V, up=True)
    send_key(_VK_CONTROL, up=True)
    time.sleep(0.12)
    send_key(_VK_RETURN)
    send_key(_VK_RETURN, up=True)


def client_point(hwnd, fx: float, fy: float) -> tuple:
    """把窗口客户区相对坐标(0~1)转屏幕坐标。"""
    rect = wintypes.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(rect))
    pt = wintypes.POINT(rect.left, rect.top)
    user32.ClientToScreen(hwnd, ctypes.byref(pt))
    return (pt.x + int(rect.right * fx), pt.y + int(rect.bottom * fy))


def click_input_area(hwnd, bottom_offset: int = 80) -> bool:
    """点击 QQ NT 底部输入区；默认位置按用户截图校准在输入区中央。"""
    rect = wintypes.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(rect))
    if rect.right < 50 or rect.bottom < 50:
        return False
    x, y = client_point(hwnd, 0.5, 1.0)
    click_at_screen(x, y - max(40, int(bottom_offset)))
    return True


def click_at_screen(x: int, y: int):
    user32.SetCursorPos(x, y)
    time.sleep(0.05)
    user32.mouse_event(0x0002, 0, 0, 0, 0)  # left down
    time.sleep(0.03)
    user32.mouse_event(0x0004, 0, 0, 0, 0)  # left up
    time.sleep(0.08)


# ---------------------------------------------------------------- UIA 可见消息读取（只读）
_VISIBLE_TEXT_TYPES = frozenset({"TextControl", "HyperlinkControl"})
_VISIBLE_IMAGE_NAMES = frozenset({"图片", "[图片]", "动画表情", "[动画表情]", "表情"})
_IGNORED_VISIBLE_NAMES = frozenset({
    "语音通话", "视频通话", "屏幕共享", "聊天设置", "更多", "发送",
    "截图", "消息记录", "群公告", "群成员",
})


def _normalize_visible_text(value: str | None) -> str:
    text = (value or "").replace("\u200b", "").replace("\ufeff", "")
    return re.sub(r"\s+", " ", text).strip()


def _client_screen_rect(hwnd) -> tuple[int, int, int, int]:
    rect = wintypes.RECT()
    if not user32.GetClientRect(hwnd, ctypes.byref(rect)):
        return (0, 0, 0, 0)
    origin = wintypes.POINT(rect.left, rect.top)
    if not user32.ClientToScreen(hwnd, ctypes.byref(origin)):
        return (0, 0, 0, 0)
    return (origin.x, origin.y, origin.x + rect.right, origin.y + rect.bottom)


def _visible_message_key(message: dict) -> str:
    raw = "\x1f".join([
        "self" if message.get("is_self") else "other",
        _normalize_visible_text(message.get("sender")),
        _normalize_visible_text(message.get("content")),
    ])
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


def _nodes_to_visible_snapshot(nodes: list[dict], client_rect: tuple[int, int, int, int],
                               conversation_type: str | None = None) -> dict:
    """把 UIA 文本节点归一化为有序消息；函数保持纯计算，便于用脱敏节点测试。"""
    left, top, right, bottom = client_rect
    width, height = right - left, bottom - top
    if width < 300 or height < 240:
        raise RuntimeError("QQ 窗口过小，无法识别消息")

    chat_left = left + int(width * 0.235)
    pane_top = top + int(height * 0.10)
    pane_bottom = top + int(height * 0.77)
    if conversation_type not in {"private", "group"}:
        group_signal = False
        for node in nodes:
            name = _normalize_visible_text(node.get("name"))
            rect = tuple(node.get("rect") or ())
            if not name or len(rect) != 4:
                continue
            nl, nt, nr, nb = rect
            in_header = chat_left <= nl < left + int(width * 0.72) and top <= nt < pane_top
            member_count = bool(in_header and re.search(r"[（(]\s*\d+\s*[）)]\s*$", name))
            group_panel = bool(nl >= left + int(width * 0.84) and (
                name.startswith("群成员") or name in {"群公告", "群应用", "群文件"}
            ))
            if member_count or group_panel:
                group_signal = True
                break
        conversation_type = "group" if group_signal else "private"
    chat_right = left + int(width * (0.865 if conversation_type == "group" else 0.98))
    pane_width = chat_right - chat_left

    header_candidates = []
    text_nodes = []
    seen_nodes = set()
    for node in nodes:
        name = _normalize_visible_text(node.get("name"))
        rect = tuple(node.get("rect") or ())
        ctype = node.get("control_type") or ""
        if not name or len(rect) != 4 or len(name) > 1200:
            continue
        nl, nt, nr, nb = rect
        if nr <= nl or nb <= nt:
            continue
        dedupe_key = (name, nl, nt, nr, nb)
        if dedupe_key in seen_nodes:
            continue
        seen_nodes.add(dedupe_key)

        if (ctype in _VISIBLE_TEXT_TYPES and chat_left <= nl < chat_left + int(pane_width * 0.62)
                and top + int(height * 0.025) <= nt < pane_top):
            header_candidates.append(node | {"name": name})

        cx, cy = (nl + nr) / 2, (nt + nb) / 2
        if ctype not in _VISIBLE_TEXT_TYPES and not (ctype == "ImageControl" and name in _VISIBLE_IMAGE_NAMES):
            continue
        if name in _IGNORED_VISIBLE_NAMES or re.fullmatch(r"\d{1,2}:\d{2}", name):
            continue
        if not (chat_left <= cx <= chat_right and pane_top <= cy <= pane_bottom):
            continue
        text_nodes.append({"name": name, "rect": (nl, nt, nr, nb), "control_type": ctype})

    header = ""
    if header_candidates:
        # 标题位于聊天栏左侧；右侧依次是通话、分享和更多按钮。
        header_node = min(header_candidates, key=lambda n: (n["rect"][0], n["rect"][1], -len(n["name"])))
        header = header_node["name"]

    text_nodes.sort(key=lambda n: (n["rect"][1], n["rect"][0]))
    clusters: list[list[dict]] = []
    for node in text_nodes:
        nl, nt, nr, nb = node["rect"]
        center_x = (nl + nr) / 2
        right_aligned = nr >= chat_right - int(pane_width * 0.08)
        node["is_self"] = bool(right_aligned or center_x >= chat_left + pane_width * 0.66)
        if clusters:
            last = clusters[-1]
            last_bottom = max(item["rect"][3] for item in last)
            last_left = min(item["rect"][0] for item in last)
            same_side = last[0]["is_self"] == node["is_self"]
            close_vertically = -4 <= nt - last_bottom <= 18
            aligned = abs(nl - last_left) <= 90
            if same_side and close_vertically and aligned:
                last.append(node)
                continue
        clusters.append([node])

    messages = []
    for cluster in clusters:
        names = [item["name"] for item in cluster]
        sender = ""
        content_names = names
        if conversation_type == "group" and not cluster[0]["is_self"] and len(cluster) >= 2:
            first_height = cluster[0]["rect"][3] - cluster[0]["rect"][1]
            first_gap = cluster[1]["rect"][1] - cluster[0]["rect"][3]
            if len(names[0]) <= 48 and first_height <= 32 and first_gap <= 18:
                sender, content_names = names[0], names[1:]
        content = "\n".join(x for x in content_names if x).strip()
        if not content:
            continue
        message = {
            "speaker": "self" if cluster[0]["is_self"] else "other",
            "is_self": cluster[0]["is_self"],
            "sender": sender,
            "content": content,
            "top": min(item["rect"][1] for item in cluster) - top,
            "bottom": max(item["rect"][3] for item in cluster) - top,
        }
        message["fingerprint"] = _visible_message_key(message)
        messages.append(message)

    return {
        "header": header,
        "conversation_type": conversation_type,
        "messages": messages,
        "node_count": len(nodes),
        "text_node_count": len(text_nodes),
        "pane": {"left": chat_left, "top": pane_top, "right": chat_right, "bottom": pane_bottom},
    }


def uia_visible_snapshot(hwnd, conversation_type: str | None = None) -> dict:
    """读取 QQ 当前可见消息。不会激活窗口、移动鼠标、写剪贴板或发送按键。"""
    try:
        import uiautomation as auto
    except Exception as exc:
        raise RuntimeError(f"UIAutomation 不可用: {exc}") from exc

    client_rect = _client_screen_rect(hwnd)
    nodes = []
    try:
        with auto.UIAutomationInitializerInThread():
            root = auto.ControlFromHandle(hwnd)
            if root is None:
                raise RuntimeError("无法读取 QQ 的 UIAutomation 根节点")
            stack = [(root, 0)]
            visited = 0
            while stack and visited < 1600:
                ctrl, depth = stack.pop()
                visited += 1
                try:
                    rect = ctrl.BoundingRectangle
                    nodes.append({
                        "name": ctrl.Name,
                        "control_type": ctrl.ControlTypeName,
                        "rect": (rect.left, rect.top, rect.right, rect.bottom),
                    })
                except Exception:
                    pass
                if depth >= 36:
                    continue
                try:
                    children = ctrl.GetChildren()
                except Exception:
                    children = []
                for child in reversed(children[:500]):
                    stack.append((child, depth + 1))
    except RuntimeError:
        raise
    except Exception as exc:
        raise RuntimeError(f"读取 QQ 可见消息失败: {exc}") from exc
    return _nodes_to_visible_snapshot(nodes, client_rect, conversation_type)


# ---------------------------------------------------------------- UIA 输入框
def uia_find_input(hwnd):
    """在 QQ 窗口里找可编辑输入框（EditControl），返回 (control, method)。"""
    try:
        import uiautomation as auto
    except Exception:
        return None
    try:
        root = auto.ControlFromHandle(hwnd)
        if root is None:
            return None
        found = None
        stack = [root]
        depth = 0
        while stack and depth < 40:
            nxt = []
            for ctrl in stack:
                try:
                    if ctrl.ControlTypeName == "EditControl":
                        if ctrl.IsEnabled:
                            return ctrl
                        found = ctrl
                except Exception:
                    pass
                try:
                    for child in ctrl.GetChildren():
                        nxt.append(child)
                except Exception:
                    pass
            stack = nxt[:400]
            depth += 1
        return found
    except Exception:
        return None


def uia_set_value(ctrl, text: str) -> bool:
    try:
        import uiautomation as auto
        ctrl.SetFocus()
        time.sleep(0.1)
        value_pattern = ctrl.GetPattern(auto.PatternId.ValuePattern)
        if value_pattern:
            value_pattern.SetValue(text)
            time.sleep(0.15)
            return True
    except Exception:
        pass
    return False


# ---------------------------------------------------------------- 控制器
class QQController:
    def __init__(self):
        # _log() 会从已持锁的状态变更中调用，因此这里必须可重入。
        self._lock = threading.RLock()
        self._monitor = None
        self._stop_event = threading.Event()
        self._arm_cancel = threading.Event()
        self.enabled = False
        self.arming = False
        self.locked = None      # {hwnd, title, pid}
        self.locked_changed = False
        self.logs: list[dict] = []
        self.last_send = None

    # ---- 状态
    def status(self) -> dict:
        with self._lock:
            qq_windows = []
            try:
                qq_windows = [{"title": w["title"], "hwnd": w["hwnd"], "pid": w["pid"],
                              "class": w["class"], "visible": w["visible"]}
                              for w in find_qq_windows()[:8]]
            except Exception:
                pass
            return {
                "enabled": self.enabled,
                "arming": self.arming,
                "locked": self.locked,
                "qq_kind": ("QQNT" if self.locked and is_qq_nt(self.locked) else
                            ("QQ经典" if self.locked else None)),
                "locked_changed": self.locked_changed,
                "qq_windows": qq_windows,
                "qq_running": len(qq_windows) > 0,
                "logs": self.logs[-50:],
                "last_send": self.last_send,
                "environment": self.environment(),
            }

    def environment(self) -> dict:
        try:
            total = len(enum_windows(visible_only=False))
            fg = foreground_window()
            process_names = list(_process_snapshot().values())
            qq_process_count = sum(1 for name in process_names if is_qq_process(name))
            if total > 0:
                message = "可访问桌面窗口"
            elif qq_process_count:
                message = "QQ 正在运行，但本进程看不到桌面窗口；请关闭本服务后直接双击 run.bat 启动"
            else:
                message = "无法访问桌面窗口；请直接双击 run.bat 启动，不要在受限环境运行"
            return {"desktop_access": total > 0, "visible_windows": total,
                    "foreground": fg["title"] if fg else None,
                    "qq_process_count": qq_process_count,
                    "message": message}
        except Exception as e:
            return {"desktop_access": False, "visible_windows": 0, "message": f"错误: {e}"}

    def automation_state(self) -> dict:
        """供自动回复线程做低开销安全检查，不枚举桌面窗口。"""
        with self._lock:
            locked = dict(self.locked) if self.locked else None
            state = {
                "enabled": self.enabled,
                "arming": self.arming,
                "locked_changed": self.locked_changed,
                "locked": locked,
            }
        hwnd = (locked or {}).get("hwnd")
        state["window_exists"] = bool(hwnd and user32.IsWindow(hwnd))
        state["window_minimized"] = bool(hwnd and state["window_exists"] and user32.IsIconic(hwnd))
        state["ready"] = bool(
            state["enabled"] and not state["arming"]
            and state["window_exists"] and not state["window_minimized"]
        )
        return state

    def snapshot(self, conversation_type: str | None = None) -> dict:
        """返回当前锁定聊天的可见消息快照；这是严格只读操作。"""
        state = self.automation_state()
        if not state["enabled"]:
            return {"ok": False, "message": "QQ 控制未开启"}
        if state["arming"]:
            return {"ok": False, "message": "正在重新锁定 QQ"}
        if not state["window_exists"]:
            return {"ok": False, "message": "锁定的 QQ 窗口已关闭"}
        if state["window_minimized"]:
            return {"ok": False, "message": "QQ 窗口已最小化，无法稳定识别可见消息"}
        try:
            snap = uia_visible_snapshot(state["locked"]["hwnd"], conversation_type)
        except Exception as exc:
            return {"ok": False, "message": str(exc)}
        return {"ok": True, **snap, "observed_at": time.time()}

    # ---- 启动 / 关闭
    def _wait_for_foreground_qq(self, wait_seconds: float) -> tuple[dict | None, dict | None]:
        """等待用户把目标 QQ 聊天切到前台，返回 (QQ窗口, 最后前台窗口)。"""
        try:
            wait_seconds = float(wait_seconds or 0)
        except (TypeError, ValueError):
            wait_seconds = 0.0
        wait_seconds = max(0.0, min(wait_seconds, 15.0))
        deadline = time.monotonic() + wait_seconds
        last_foreground = None
        while not self._arm_cancel.is_set():
            last_foreground = foreground_window()
            if is_qq_window(last_foreground):
                return last_foreground, last_foreground
            if time.monotonic() >= deadline:
                break
            time.sleep(0.1)
        return None, last_foreground

    def _locked_window(self, win: dict) -> dict:
        return {"hwnd": win["hwnd"], "title": win["title"], "pid": win["pid"],
                "class": win.get("class") or "",
                "title_generic": is_generic_title(win["title"])}

    def _start_monitor(self):
        self._monitor = threading.Thread(target=self._monitor_loop, daemon=True)
        self._monitor.start()

    def start(self, wait_seconds: float = 0) -> dict:
        """开始锁定；网页调用时会留出数秒让用户切换到目标 QQ 聊天。"""
        with self._lock:
            if self.enabled:
                return {"ok": False, "message": "控制已开启"}
            if self.arming:
                return {"ok": False, "message": "正在等待 QQ 切到前台"}
            self.arming = True
            self._arm_cancel.clear()
        try:
            fg, last_foreground = self._wait_for_foreground_qq(wait_seconds)
        finally:
            with self._lock:
                self.arming = False
        with self._lock:
            if self._arm_cancel.is_set():
                return {"ok": False, "message": "锁定已取消"}
            if not fg or not fg["hwnd"]:
                process = (last_foreground or {}).get("process") or "未知进程"
                return {"ok": False,
                        "message": f"等待超时，前台不是 QQ（{process}）。请重试并在倒计时内切到目标 QQ 聊天"}
            self.locked = self._locked_window(fg)
            self.locked_changed = False
            self.enabled = True
            self._stop_event.clear()
            self._start_monitor()
            self._log("start", f"已启动控制，锁定窗口：{fg['title'] or 'QQ'}")
            return {"ok": True,
                    "message": "已启动，锁定当前 QQ 窗口；切换聊天不会自动停止",
                    "locked": self.locked}

    def stop(self) -> dict:
        with self._lock:
            self.enabled = False
            self.arming = False
            self._arm_cancel.set()
            self._stop_event.set()
            self._log("stop", "已关闭控制")
            return {"ok": True, "message": "已关闭"}

    def _log(self, kind: str, message: str):
        with self._lock:
            self.logs.append({"kind": kind, "message": message, "time": time.strftime("%H:%M:%S")})
            if len(self.logs) > 200:
                self.logs = self.logs[-200:]

    def _monitor_loop(self):
        while not self._stop_event.is_set():
            try:
                with self._lock:
                    locked = self.locked
                if locked:
                    if not user32.IsWindow(locked["hwnd"]):
                        self._log("warn", "锁定窗口已不存在，已暂停发送")
            except Exception:
                pass
            self._stop_event.wait(1.0)

    # ---- 手动重新锁定另一个 QQ 窗口
    def relock(self, wait_seconds: float = 0) -> dict:
        with self._lock:
            if not self.enabled:
                return {"ok": False, "message": "控制未开启"}
            if self.arming:
                return {"ok": False, "message": "正在等待 QQ 切到前台"}
            self.arming = True
            self._arm_cancel.clear()
        try:
            fg, last_foreground = self._wait_for_foreground_qq(wait_seconds)
        finally:
            with self._lock:
                self.arming = False
        with self._lock:
            if self._arm_cancel.is_set():
                return {"ok": False, "message": "重新锁定已取消"}
            if not fg or not fg["hwnd"]:
                process = (last_foreground or {}).get("process") or "未知进程"
                return {"ok": False,
                        "message": f"等待超时，前台不是 QQ（{process}）。请重试并在倒计时内切到目标聊天"}
            self.locked = self._locked_window(fg)
            self.locked_changed = False
            self._log("start", f"已重新锁定：{fg['title'] or 'QQ'}")
            return {"ok": True, "message": f"已重新锁定：{fg['title'] or 'QQ'}", "locked": self.locked}

    # ---- 诊断：只定位输入框，不发送
    def click_input(self) -> dict:
        with self._lock:
            if not self.enabled:
                return {"ok": False, "message": "控制未开启"}
            if self.arming:
                return {"ok": False, "message": "正在重新锁定，请等待完成"}
            locked = dict(self.locked)
        if not user32.IsWindow(locked["hwnd"]):
            return {"ok": False, "message": "QQ 窗口已关闭"}
        if not activate_window(locked["hwnd"]):
            return {"ok": False, "message": "无法激活 QQ 窗口"}
        ok = click_input_area(locked["hwnd"])
        self._log("diag", "已点击底部输入区" if ok else "点击失败（窗口过小）")
        return {"ok": ok,
                "message": "已点击底部输入区（未发送）。若 QQ 里光标没进输入框，说明坐标需调整" if ok else "点击失败"}

    # ---- 发送
    def send(self, text: str) -> dict:
        text = (text or "").strip()
        if not text:
            return {"ok": False, "message": "内容为空"}
        with self._lock:
            if not self.enabled:
                return {"ok": False, "message": "QQ 控制未开启，请先在「QQ」页启动"}
            if self.arming:
                return {"ok": False, "message": "正在重新锁定，为安全已禁止发送"}
            locked = dict(self.locked)
        hwnd = locked["hwnd"]
        if not user32.IsWindow(hwnd):
            return {"ok": False, "message": "QQ 窗口已关闭，请重新启动控制"}
        # 激活窗口
        if not activate_window(hwnd):
            return {"ok": False, "message": "无法激活 QQ 窗口，请手动把 QQ 切到前台后重试"}
        # QQ NT（Electron）优先点击+粘贴；经典 QQ 优先 UIA
        is_nt = is_qq_nt({"class": locked.get("class", "")})
        methods = ("clipboard", "uia") if is_nt else ("uia", "clipboard")
        used = None
        ok = False
        for method in methods:
            if method == "uia":
                ctrl = uia_find_input(hwnd)
                if ctrl is not None:
                    ok = uia_set_value(ctrl, text)
                    used = "uia"
                    if ok:
                        send_key(_VK_RETURN)
                        send_key(_VK_RETURN, up=True)
            else:
                used = "clipboard"
                if not click_input_area(hwnd):
                    continue
                if not set_clipboard(text):
                    return {"ok": False, "message": "剪贴板写入失败"}
                paste_and_enter()
                ok = True
            if ok:
                break
        if ok:
            with self._lock:
                self.last_send = {"char_count": len(text), "time": time.strftime("%H:%M:%S"),
                                  "method": used, "chat": locked["title"]}
            self._log("send", f"[{used}] 已执行发送动作（{len(text)} 字）")
            return {"ok": True, "message": f"已执行发送动作（{used}）", "method": used}
        return {"ok": False, "message": "未找到可用的输入方式"}


CONTROLLER = QQController()
