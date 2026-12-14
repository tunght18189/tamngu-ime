"""Nhận biết ô đang nhập liệu (To, Subject, nội dung thư...) qua Windows Accessibility (MSAA).

Mỗi khi con trỏ nhập chuyển sang ô khác, Windows phát sự kiện EVENT_OBJECT_FOCUS.
Ta hỏi đối tượng IAccessible của ô đó lấy "vai trò" (role: ô văn bản, hộp chọn,
tài liệu...) và "tên" (thường là nhãn của ô, vd "Subject").

Các lời gọi COM sang tiến trình khác có thể chậm, nên chạy ở một luồng riêng để
không bao giờ làm chậm keyboard hook.
"""

from __future__ import annotations

import ctypes
import logging
import queue
import threading
from ctypes import wintypes
from typing import Callable

log = logging.getLogger(__name__)

oleacc = ctypes.WinDLL("oleacc")
ole32 = ctypes.WinDLL("ole32")
oleaut32 = ctypes.WinDLL("oleaut32")

HRESULT = ctypes.c_long
OBJID_CLIENT = -4
CHILDID_SELF = 0
VT_I4 = 3
VT_BSTR = 8
COINIT_MULTITHREADED = 0

# Vai trò MSAA hay gặp ở ô nhập liệu
ROLE_NAMES = {
    0x0A: "client",
    0x0F: "document",
    0x1E: "link",
    0x29: "statictext",
    0x2A: "text",
    0x2E: "combobox",
    0x21: "list",
    0x22: "listitem",
    0x2B: "pushbutton",
}
SINGLE_LINE = {"text", "combobox"}
MULTI_LINE = {"document"}


class VARIANT(ctypes.Structure):
    _fields_ = [("vt", ctypes.c_ushort), ("r1", ctypes.c_ushort), ("r2", ctypes.c_ushort),
                ("r3", ctypes.c_ushort), ("val", ctypes.c_void_p), ("val2", ctypes.c_void_p)]

    @classmethod
    def i4(cls, value: int) -> "VARIANT":
        v = cls()
        v.vt = VT_I4
        v.val = value & 0xFFFFFFFF
        return v

    @property
    def i4_value(self) -> int:
        x = (self.val or 0) & 0xFFFFFFFF
        return x - (1 << 32) if x & 0x80000000 else x


class GUID(ctypes.Structure):
    _fields_ = [("d1", wintypes.DWORD), ("d2", wintypes.WORD), ("d3", wintypes.WORD),
                ("d4", ctypes.c_ubyte * 8)]


IID_IAccessible = GUID(0x618736E0, 0x3C3D, 0x11CF,
                       (ctypes.c_ubyte * 8)(0x81, 0x0C, 0x00, 0xAA, 0x00, 0x38, 0x9B, 0x71))

oleacc.AccessibleObjectFromEvent.argtypes = [wintypes.HWND, wintypes.DWORD, wintypes.DWORD,
                                             ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(VARIANT)]
oleacc.AccessibleObjectFromEvent.restype = HRESULT
oleacc.AccessibleObjectFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.POINTER(GUID),
                                              ctypes.POINTER(ctypes.c_void_p)]
oleacc.AccessibleObjectFromWindow.restype = HRESULT
ole32.CoInitializeEx.argtypes = [ctypes.c_void_p, wintypes.DWORD]
ole32.CoInitializeEx.restype = HRESULT
oleaut32.SysStringLen.argtypes = [ctypes.c_void_p]
oleaut32.SysStringLen.restype = ctypes.c_uint
oleaut32.SysFreeString.argtypes = [ctypes.c_void_p]
oleaut32.VariantClear.argtypes = [ctypes.POINTER(VARIANT)]

# Vị trí hàm trong bảng vtable của IAccessible
_RELEASE = 2
_GET_ACC_NAME = 10
_GET_ACC_ROLE = 13

_ReleaseProto = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)
_NameProto = ctypes.WINFUNCTYPE(HRESULT, ctypes.c_void_p, VARIANT, ctypes.POINTER(ctypes.c_void_p))
_RoleProto = ctypes.WINFUNCTYPE(HRESULT, ctypes.c_void_p, VARIANT, ctypes.POINTER(VARIANT))


def _method(ptr: int, index: int, proto):
    vtbl = ctypes.cast(ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    return proto(vtbl[index])


def _release(ptr: int) -> None:
    if ptr:
        _method(ptr, _RELEASE, _ReleaseProto)(ptr)


def _bstr(p: int | None) -> str:
    if not p:
        return ""
    n = oleaut32.SysStringLen(p)
    s = ctypes.wstring_at(p, n)
    oleaut32.SysFreeString(p)
    return s


def describe(ptr: int, child: VARIANT) -> tuple[str, str]:
    """Trả về (vai trò, tên) của một đối tượng IAccessible."""
    role = "unknown"
    var = VARIANT()
    if _method(ptr, _GET_ACC_ROLE, _RoleProto)(ptr, child, ctypes.byref(var)) == 0:
        if var.vt == VT_I4:
            r = var.i4_value
            role = ROLE_NAMES.get(r, f"role{r}")
        elif var.vt == VT_BSTR:
            role = ctypes.wstring_at(var.val) if var.val else "unknown"
        oleaut32.VariantClear(ctypes.byref(var))
    name_p = ctypes.c_void_p()
    name = ""
    if _method(ptr, _GET_ACC_NAME, _NameProto)(ptr, child, ctypes.byref(name_p)) == 0:
        name = _bstr(name_p.value)
    return role, name.strip()


def field_from_event(hwnd: int, id_object: int, id_child: int) -> tuple[str, str] | None:
    ptr = ctypes.c_void_p()
    child = VARIANT()
    hr = oleacc.AccessibleObjectFromEvent(hwnd, id_object & 0xFFFFFFFF, id_child & 0xFFFFFFFF,
                                          ctypes.byref(ptr), ctypes.byref(child))
    if hr != 0 or not ptr.value:
        return None
    try:
        return describe(ptr.value, child)
    finally:
        oleaut32.VariantClear(ctypes.byref(child))
        _release(ptr.value)


def wake(hwnd: int) -> None:
    """Hỏi IAccessible của cửa sổ một lần: Firefox/Thunderbird (Gecko) chỉ bật
    hỗ trợ trợ năng và phát sự kiện focus sau khi có chương trình hỏi như vậy."""
    ptr = ctypes.c_void_p()
    if oleacc.AccessibleObjectFromWindow(hwnd, OBJID_CLIENT & 0xFFFFFFFF,
                                         ctypes.byref(IID_IAccessible), ctypes.byref(ptr)) == 0:
        _release(ptr.value)


class FieldWatcher:
    """Luồng nền xử lý sự kiện đổi ô nhập liệu.

    on_field(root_hwnd, app, role, name) được gọi với ô mới nhất.
    """

    def __init__(self, on_field: Callable[[int, str, str, str], None]) -> None:
        self.on_field = on_field
        self._q: queue.Queue = queue.Queue()
        self._woken: set[int] = set()
        self._thread = threading.Thread(target=self._run, name="a11y", daemon=True)
        self._thread.start()

    def focus_event(self, hwnd: int, id_object: int, id_child: int, root: int, app: str) -> None:
        self._q.put(("focus", hwnd, id_object, id_child, root, app))

    def wake_window(self, root: int) -> None:
        self._q.put(("wake", root, 0, 0, root, ""))

    def stop(self) -> None:
        self._q.put(None)

    def _run(self) -> None:
        ole32.CoInitializeEx(None, COINIT_MULTITHREADED)
        while True:
            item = self._q.get()
            if item is None:
                return
            # chỉ xử lý sự kiện focus mới nhất (bỏ các sự kiện cũ dồn lại)
            pending = [item]
            try:
                while True:
                    nxt = self._q.get_nowait()
                    if nxt is None:
                        return
                    pending.append(nxt)
            except queue.Empty:
                pass
            for it in pending:
                if it[0] == "wake":
                    self._wake(it[1])
            focus = [it for it in pending if it[0] == "focus"]
            if focus:
                self._focus(*focus[-1][1:])

    def _wake(self, root: int) -> None:
        if root in self._woken:
            return
        try:
            wake(root)
            self._woken.add(root)
            if len(self._woken) > 2000:
                self._woken.clear()
        except OSError:
            log.debug("Không hỏi được IAccessible của cửa sổ %s", root)

    def _focus(self, hwnd: int, id_object: int, id_child: int, root: int, app: str) -> None:
        try:
            info = field_from_event(hwnd, id_object, id_child)
        except OSError:
            log.debug("Không đọc được ô nhập liệu", exc_info=True)
            return
        if info:
            role, name = info
            log.debug("Ô nhập: %s role=%s name=%r", app, role, name)
            self.on_field(root, app, role, name)
