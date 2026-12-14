"""Các hàm Windows qua ctypes: keyboard/mouse hook, gửi phím, vị trí con trỏ."""

from __future__ import annotations

import ctypes
import logging
import os
import threading
from ctypes import wintypes
from typing import Callable

from . import keys as K
from .keys import KeyEvent

log = logging.getLogger(__name__)
_OWN_PID = os.getpid()

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

ULONG_PTR = wintypes.WPARAM
LRESULT = wintypes.LPARAM

WH_KEYBOARD_LL = 13
WH_MOUSE_LL = 14
HC_ACTION = 0
WM_QUIT = 0x0012
WM_KEYDOWN, WM_KEYUP, WM_SYSKEYDOWN, WM_SYSKEYUP = 0x100, 0x101, 0x104, 0x105
WM_LBUTTONDOWN, WM_RBUTTONDOWN, WM_MBUTTONDOWN = 0x201, 0x204, 0x207

INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004

# Đánh dấu phím do chính bộ gõ gửi, để hook bỏ qua
MAGIC = 0x54_4E_47_55  # "TNGU"
VK_NONAME_SUPPRESS = 0xE8  # mã phím không dùng, để chặn menu khi nhả Alt / Win


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("vkCode", wintypes.DWORD), ("scanCode", wintypes.DWORD),
                ("flags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("dwExtraInfo", ULONG_PTR)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("dwExtraInfo", ULONG_PTR)]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG),
                ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD),
                ("wParamH", wintypes.WORD)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]


class GUITHREADINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("flags", wintypes.DWORD),
                ("hwndActive", wintypes.HWND), ("hwndFocus", wintypes.HWND),
                ("hwndCapture", wintypes.HWND), ("hwndMenuOwner", wintypes.HWND),
                ("hwndMoveSize", wintypes.HWND), ("hwndCaret", wintypes.HWND),
                ("rcCaret", wintypes.RECT)]


HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
WINEVENTPROC = ctypes.WINFUNCTYPE(None, wintypes.HANDLE, wintypes.DWORD, wintypes.HWND,
                                  wintypes.LONG, wintypes.LONG, wintypes.DWORD, wintypes.DWORD)
WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

EVENT_SYSTEM_FOREGROUND = 0x0003
EVENT_OBJECT_FOCUS = 0x8005
WINEVENT_OUTOFCONTEXT = 0x0000
WINEVENT_SKIPOWNPROCESS = 0x0002
GA_ROOT = 2
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000

# Cửa sổ hệ thống thoáng qua (taskbar, Alt+Tab, Start...) – không tính là "chuyển ứng dụng"
IGNORED_CLASSES = {
    "Shell_TrayWnd", "Shell_SecondaryTrayWnd", "NotifyIconOverflowWindow",
    "TopLevelWindowForOverflowXamlIsland", "Windows.UI.Core.CoreWindow",
    "XamlExplorerHostIslandWindow", "MultitaskingViewFrame", "TaskSwitcherWnd",
    "ForegroundStaging", "Progman", "WorkerW", "#32768", "tooltips_class32",
}

user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
user32.SetWindowsHookExW.restype = wintypes.HHOOK
user32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
user32.CallNextHookEx.restype = LRESULT
user32.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
user32.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
user32.SendInput.restype = wintypes.UINT
user32.GetKeyState.argtypes = [ctypes.c_int]
user32.GetKeyState.restype = ctypes.c_short
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.GetGUIThreadInfo.argtypes = [wintypes.DWORD, ctypes.POINTER(GUITHREADINFO)]
user32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
user32.GetParent.argtypes = [wintypes.HWND]
user32.GetParent.restype = wintypes.HWND
user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.GetWindowLongW.restype = wintypes.LONG
user32.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.LONG]
user32.SetWindowLongW.restype = wintypes.LONG
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                ctypes.c_int, ctypes.c_int, wintypes.UINT]
user32.MessageBoxW.argtypes = [wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.UINT]
kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
kernel32.GetModuleHandleW.restype = wintypes.HMODULE
kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
kernel32.CreateMutexW.restype = wintypes.HANDLE
kernel32.GetCurrentThreadId.restype = wintypes.DWORD
user32.SetWinEventHook.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.HMODULE, WINEVENTPROC,
                                   wintypes.DWORD, wintypes.DWORD, wintypes.DWORD]
user32.SetWinEventHook.restype = wintypes.HANDLE
user32.UnhookWinEvent.argtypes = [wintypes.HANDLE]
user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
user32.GetAncestor.restype = wintypes.HWND
user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.EnumChildWindows.argtypes = [wintypes.HWND, WNDENUMPROC, wintypes.LPARAM]
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                ctypes.POINTER(wintypes.DWORD)]


# ------------------------------------------------------------ gửi phím

def _key_input(vk: int = 0, scan: int = 0, flags: int = 0) -> INPUT:
    inp = INPUT()
    inp.type = INPUT_KEYBOARD
    inp.ki = KEYBDINPUT(vk, scan, flags, 0, MAGIC)
    return inp


class Sender:
    """Gửi phím / chữ Unicode tới ứng dụng đang được chọn."""

    def replace(self, backspaces: int, text: str) -> None:
        inputs: list[INPUT] = []
        for _ in range(backspaces):
            inputs.append(_key_input(K.VK_BACK))
            inputs.append(_key_input(K.VK_BACK, flags=KEYEVENTF_KEYUP))
        data = text.encode("utf-16-le")
        for i in range(0, len(data), 2):
            unit = data[i] | (data[i + 1] << 8)
            inputs.append(_key_input(0, unit, KEYEVENTF_UNICODE))
            inputs.append(_key_input(0, unit, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP))
        self._send(inputs)

    def suppress_menu(self) -> None:
        self._send([_key_input(VK_NONAME_SUPPRESS),
                    _key_input(VK_NONAME_SUPPRESS, flags=KEYEVENTF_KEYUP)])

    @staticmethod
    def _send(inputs: list[INPUT]) -> None:
        if not inputs:
            return
        arr = (INPUT * len(inputs))(*inputs)
        sent = user32.SendInput(len(inputs), arr, ctypes.sizeof(INPUT))
        if sent != len(inputs):
            log.warning("SendInput chỉ gửi được %d/%d (lỗi %d)", sent, len(inputs),
                        ctypes.get_last_error())

    def caret_pos(self) -> tuple[int, int] | None:
        """Vị trí con trỏ soạn thảo (góc dưới trái), hoặc vị trí chuột."""
        try:
            hwnd = user32.GetForegroundWindow()
            tid = user32.GetWindowThreadProcessId(hwnd, None)
            info = GUITHREADINFO()
            info.cbSize = ctypes.sizeof(GUITHREADINFO)
            if tid and user32.GetGUIThreadInfo(tid, ctypes.byref(info)) and info.hwndCaret:
                pt = wintypes.POINT(info.rcCaret.left, info.rcCaret.bottom)
                if user32.ClientToScreen(info.hwndCaret, ctypes.byref(pt)) and (pt.x or pt.y):
                    return pt.x, pt.y + 4
            pt = wintypes.POINT()
            if user32.GetCursorPos(ctypes.byref(pt)):
                return pt.x + 12, pt.y + 20
        except OSError:
            pass
        return None


# ------------------------------------------------------------ cửa sổ đang dùng

def process_name(pid: int) -> str:
    """Tên file chạy của tiến trình, vd "zalo.exe" (chữ thường); "" nếu không đọc được."""
    h = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not h:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(1024)
        size = wintypes.DWORD(len(buf))
        if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            return buf.value.replace("/", "\\").rsplit("\\", 1)[-1].lower()
        return ""
    finally:
        kernel32.CloseHandle(h)


def class_name(hwnd: int) -> str:
    buf = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buf, len(buf))
    return buf.value


def window_pid(hwnd: int) -> int:
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


def window_app(hwnd: int) -> str:
    """Tên ứng dụng sở hữu cửa sổ. Ứng dụng UWP (Store) nằm trong
    ApplicationFrameHost.exe nên phải tìm tiến trình thật ở cửa sổ con."""
    pid = window_pid(hwnd)
    name = process_name(pid)
    if name == "applicationframehost.exe":
        found: list[int] = []

        def cb(child: int, _lp: int) -> bool:
            cpid = window_pid(child)
            if cpid and cpid != pid:
                found.append(cpid)
                return False
            return True

        user32.EnumChildWindows(hwnd, WNDENUMPROC(cb), 0)
        if found:
            name = process_name(found[0]) or name
    return name


# ------------------------------------------------------------ hook

class InputHook:
    """Keyboard + mouse hook cấp thấp, chạy trong một luồng riêng."""

    def __init__(self, on_key: Callable[[KeyEvent], bool], on_click: Callable[[], None],
                 on_focus: Callable[[int, str], None] | None = None,
                 on_key_up: Callable[[int], None] | None = None,
                 on_field: Callable[[int, str, str, str], None] | None = None,
                 field_filter: Callable[[str], bool] | None = None) -> None:
        self.on_key = on_key
        self.on_click = on_click
        self.on_focus = on_focus
        self.on_key_up = on_key_up
        # Theo dõi từng ô nhập liệu (chỉ với ứng dụng mà field_filter(app) trả về True)
        self.on_field = on_field
        self.field_filter = field_filter or (lambda app: False)
        self._fields = None
        self._app_cache: dict[int, str] = {}
        self._thread: threading.Thread | None = None
        self._tid = 0
        self._ready = threading.Event()
        self._blocked: set[int] = set()
        self._mods: set[int] = set()
        # giữ tham chiếu để callback không bị thu gom
        self._kb_proc = HOOKPROC(self._keyboard)
        self._ms_proc = HOOKPROC(self._mouse)
        self._fg_proc = WINEVENTPROC(self._foreground)
        self._focus_proc = WINEVENTPROC(self._object_focus)

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="input-hook", daemon=True)
        self._thread.start()
        self._ready.wait(5)

    def stop(self) -> None:
        if self._tid:
            user32.PostThreadMessageW(self._tid, WM_QUIT, 0, 0)

    def _run(self) -> None:
        self._tid = kernel32.GetCurrentThreadId()
        hmod = kernel32.GetModuleHandleW(None)
        kb = user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._kb_proc, hmod, 0)
        ms = user32.SetWindowsHookExW(WH_MOUSE_LL, self._ms_proc, hmod, 0)
        if not kb:
            log.error("Không cài được keyboard hook (lỗi %d)", ctypes.get_last_error())
        fg = None
        if self.on_focus:
            fg = user32.SetWinEventHook(EVENT_SYSTEM_FOREGROUND, EVENT_SYSTEM_FOREGROUND, None,
                                        self._fg_proc, 0, 0,
                                        WINEVENT_OUTOFCONTEXT | WINEVENT_SKIPOWNPROCESS)
        of = None
        if self.on_field:
            from .a11y import FieldWatcher

            self._fields = FieldWatcher(self.on_field)
            of = user32.SetWinEventHook(EVENT_OBJECT_FOCUS, EVENT_OBJECT_FOCUS, None,
                                        self._focus_proc, 0, 0,
                                        WINEVENT_OUTOFCONTEXT | WINEVENT_SKIPOWNPROCESS)
        if self.on_focus or self.on_field:
            self._foreground(None, EVENT_SYSTEM_FOREGROUND, user32.GetForegroundWindow(), 0, 0, 0, 0)
        self._ready.set()
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))
        if kb:
            user32.UnhookWindowsHookEx(kb)
        if ms:
            user32.UnhookWindowsHookEx(ms)
        if fg:
            user32.UnhookWinEvent(fg)
        if of:
            user32.UnhookWinEvent(of)
        if self._fields:
            self._fields.stop()

    def _app_of(self, hwnd: int) -> str:
        pid = window_pid(hwnd)
        name = self._app_cache.get(pid)
        if name is None:
            name = window_app(hwnd)
            if len(self._app_cache) > 500:
                self._app_cache.clear()
            self._app_cache[pid] = name
        return name

    def _object_focus(self, _hook, _event, hwnd, id_object, id_child, _thread, _time) -> None:
        """Con trỏ nhập chuyển sang ô khác. Chỉ ghi nhận rồi để luồng a11y xử lý."""
        if not hwnd or not self._fields:
            return
        try:
            root = user32.GetAncestor(hwnd, GA_ROOT) or hwnd
            if window_pid(root) == _OWN_PID:
                return
            app = self._app_of(root)
            if app and self.field_filter(app):
                self._fields.focus_event(int(hwnd), id_object, id_child, int(root), app)
        except Exception:
            log.exception("Lỗi khi xử lý đổi ô nhập liệu")

    def _foreground(self, _hook, _event, hwnd, id_object, _child, _thread, _time) -> None:
        if not hwnd or id_object != 0 or not self.on_focus:
            return
        try:
            root = user32.GetAncestor(hwnd, GA_ROOT) or hwnd
            if class_name(root) in IGNORED_CLASSES:
                return
            if window_pid(root) == _OWN_PID:
                return
            app = window_app(root)
            if app:
                self.on_focus(int(root), app)
                if self._fields and self.field_filter(app):
                    self._fields.wake_window(int(root))
        except Exception:
            log.exception("Lỗi khi xử lý chuyển cửa sổ")

    def _has(self, group: set[int]) -> bool:
        return bool(self._mods & group)

    def _keyboard(self, code: int, wparam: int, lparam: int) -> int:
        if code == HC_ACTION:
            kb = ctypes.cast(lparam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
            if kb.dwExtraInfo != MAGIC:
                vk = kb.vkCode
                down = wparam in (WM_KEYDOWN, WM_SYSKEYDOWN)
                if vk in K.MODIFIER_KEYS and vk != K.VK_CAPITAL:
                    (self._mods.add if down else self._mods.discard)(vk)
                if down:
                    ev = KeyEvent(
                        vk,
                        shift=self._has(K.SHIFT_KEYS),
                        ctrl=self._has(K.CTRL_KEYS),
                        alt=self._has(K.ALT_KEYS),
                        win=self._has(K.WIN_KEYS),
                        caps=bool(user32.GetKeyState(K.VK_CAPITAL) & 1),
                        own_window=window_pid(user32.GetForegroundWindow()) == _OWN_PID,
                    )
                    try:
                        block = self.on_key(ev)
                    except Exception:  # không bao giờ để lỗi làm treo bàn phím
                        log.exception("Lỗi khi xử lý phím")
                        block = False
                    if block:
                        self._blocked.add(vk)
                        return 1
                else:
                    if self.on_key_up:
                        try:
                            self.on_key_up(vk)
                        except Exception:
                            log.exception("Lỗi khi xử lý thả phím")
                    if vk in self._blocked:
                        self._blocked.discard(vk)
                        return 1
        return user32.CallNextHookEx(None, code, wparam, lparam)

    def _mouse(self, code: int, wparam: int, lparam: int) -> int:
        if code == HC_ACTION and wparam in (WM_LBUTTONDOWN, WM_RBUTTONDOWN, WM_MBUTTONDOWN):
            try:
                self.on_click()
            except Exception:
                log.exception("Lỗi khi xử lý chuột")
        return user32.CallNextHookEx(None, code, wparam, lparam)


# ------------------------------------------------------------ cửa sổ

GWL_EXSTYLE = -20
WS_EX_TOPMOST = 0x00000008
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000
SW_HIDE = 0
SW_SHOWNOACTIVATE = 4
HWND_TOPMOST = -1
SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE, SWP_SHOWWINDOW = 0x1, 0x2, 0x10, 0x40


def make_floating(hwnd: int) -> None:
    """Cửa sổ nổi, luôn trên cùng, không lấy focus khỏi ứng dụng đang gõ."""
    style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
    user32.SetWindowLongW(hwnd, GWL_EXSTYLE,
                          style | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE | WS_EX_TOPMOST)


def show_no_activate(hwnd: int, x: int, y: int) -> None:
    user32.SetWindowPos(hwnd, HWND_TOPMOST, x, y, 0, 0,
                        SWP_NOSIZE | SWP_NOACTIVATE | SWP_SHOWWINDOW)


def hide(hwnd: int) -> None:
    user32.ShowWindow(hwnd, SW_HIDE)


def top_hwnd(widget_id: int) -> int:
    return user32.GetParent(widget_id) or widget_id


# ------------------------------------------------------------ tiện ích

_mutex = None


def single_instance(name: str = "Local\\TamNguIME") -> bool:
    global _mutex
    _mutex = kernel32.CreateMutexW(None, False, name)
    return ctypes.get_last_error() != 183  # ERROR_ALREADY_EXISTS


def set_dpi_aware() -> None:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except (OSError, AttributeError):
        try:
            user32.SetProcessDPIAware()
        except (OSError, AttributeError):
            pass


def message_box(text: str, title: str = "Tam Ngữ IME") -> None:
    user32.MessageBoxW(None, text, title, 0x40)
