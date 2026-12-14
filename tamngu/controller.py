"""Bộ điều khiển: nhận phím từ keyboard hook, quyết định chặn phím hay cho đi
qua, và gửi chữ ra ứng dụng đang dùng.

Không phụ thuộc trực tiếp Windows: mọi thao tác hệ thống đi qua đối tượng
`sender` (xem win32.Sender), nên có thể test bằng một sender giả.
"""

from __future__ import annotations

import logging
import threading
from collections import OrderedDict
from typing import Callable, Protocol

from . import keys as K
from .keys import KeyEvent, hotkey_from_event, hotkey_from_mods, modifier_name, parse_hotkey
from .pinyin import PinyinComposer, PinyinDict, UserFreq
from .telex import TelexEngine

log = logging.getLogger(__name__)

MODES = ("en", "vi", "zh")
MEMORY_SCOPES = ("off", "app", "window")
SINGLE_LINE_ROLES = {"text", "combobox"}  # ô một dòng: To, Cc, Subject, ô tìm kiếm...
MULTI_LINE_ROLES = {"document"}  # vùng soạn thảo: nội dung thư, văn bản...


def field_kind(role: str) -> str:
    if role in MULTI_LINE_ROLES:
        return "multi"
    if role in SINGLE_LINE_ROLES:
        return "single"
    return "other"


def field_key(role: str, name: str) -> str:
    """Khoá nhận diện một ô. Vùng soạn thảo bỏ tên vì tên thường là tiêu đề thư, hay đổi."""
    return role if role in MULTI_LINE_ROLES else f"{role}:{name}"


HOTKEY_NAMES = ("cycle", "english", "vietnamese", "chinese", "toggle_vi_en",
                "toggle_traditional", "settings")
MAX_WINDOWS = 500  # số cửa sổ tối đa được ghi nhớ trong phiên
MODE_NAMES = {"en": "English", "vi": "Tiếng Việt", "zh": "中文 Pinyin"}

# Dấu câu kiểu Trung Quốc: (vk, shift) -> ký tự
ZH_PUNCT = {
    (K.VK_OEM_COMMA, False): "，",
    (K.VK_OEM_PERIOD, False): "。",
    (K.VK_OEM_1, False): "；",
    (K.VK_OEM_1, True): "：",
    (K.VK_OEM_2, True): "？",
    (0x31, True): "！",
    (K.VK_OEM_4, False): "【",
    (K.VK_OEM_6, False): "】",
    (0x39, True): "（",
    (0x30, True): "）",
    (K.VK_OEM_5, False): "、",
    (0x34, True): "￥",
    (K.VK_OEM_COMMA, True): "《",
    (K.VK_OEM_PERIOD, True): "》",
    (0x36, True): "……",
}


class Sender(Protocol):
    def replace(self, backspaces: int, text: str) -> None: ...
    def suppress_menu(self) -> None: ...
    def caret_pos(self) -> tuple[int, int] | None: ...


class Controller:
    def __init__(self, cfg: dict, sender: Sender,
                 on_candidates: Callable[[dict | None], None] = lambda s: None,
                 on_mode: Callable[[str, bool, str], None] = lambda m, t, src: None,
                 user_freq_path: str | None = None,
                 app_modes: dict[str, str] | None = None,
                 on_memory_changed: Callable[[], None] = lambda: None,
                 field_modes: dict[str, dict[str, str]] | None = None) -> None:
        self.cfg = cfg
        self.sender = sender
        self.on_candidates = on_candidates
        self.on_mode = on_mode
        self.on_memory_changed = on_memory_changed
        self.lock = threading.RLock()
        # Ghi nhớ ngôn ngữ: theo tên ứng dụng (lưu lại giữa các lần chạy)
        # và theo từng cửa sổ (chỉ trong phiên hiện tại)
        self.app_modes: dict[str, str] = {
            k.lower(): v for k, v in (app_modes or {}).items() if v in MODES}
        self.window_modes: OrderedDict[int, str] = OrderedDict()
        self.focus: tuple[int, str] | None = None  # (mã cửa sổ, tên ứng dụng)
        # Ghi nhớ theo từng ô nhập liệu: {ứng dụng: {khoá ô: chế độ}}
        self.field_modes: dict[str, dict[str, str]] = {
            a.lower(): {k: v for k, v in m.items() if v in MODES}
            for a, m in (field_modes or {}).items() if isinstance(m, dict)}
        self.field: str | None = None  # khoá của ô đang nhập (chỉ ở ứng dụng theo dõi ô)
        self.on_open_settings: Callable[[], None] = lambda: None
        # theo dõi phím bổ trợ cho phím tắt kiểu Ctrl+Shift (nhấn rồi thả)
        self._mods_down: set[str] = set()
        self._mods_peak: set[str] = set()
        self._dirty = True
        self._capture: Callable[[str | None], None] | None = None
        self.vi = TelexEngine()
        self.zh: PinyinComposer | None = None
        self._user_freq_path = user_freq_path
        self._caret: tuple[int, int] | None = None
        self.mode = cfg.get("last_mode") if cfg.get("remember_mode") else cfg.get("start_mode")
        if self.mode not in MODES:
            self.mode = "vi"
        self.apply_config()

    # -------------------------------------------------- cấu hình
    def apply_config(self) -> None:
        with self.lock:
            self.vi.modern_tone = self.cfg.get("tone_style") == "new"
            self.vi.w_as_u = bool(self.cfg.get("w_as_u", True))
            self.vi.auto_restore = bool(self.cfg.get("vi_auto_restore", True))
            hk = self.cfg.get("hotkeys", {})
            self.hotkeys = {name: parse_hotkey(hk.get(name, "")) for name in HOTKEY_NAMES}
            scope = self.cfg.get("remember_per", "app")
            self.memory_scope = scope if scope in MEMORY_SCOPES else "app"
            self.app_rules = {k.lower(): v for k, v in (self.cfg.get("app_rules") or {}).items()
                              if v in MODES}
            self.field_apps = {
                k.lower(): {kind: v.get(kind, "") for kind in ("single", "multi")}
                for k, v in (self.cfg.get("field_apps") or {}).items() if isinstance(v, dict)}
            if self.zh:
                self.zh.page_size = max(1, min(9, int(self.cfg.get("zh_page_size", 7))))
                self.zh.set_traditional(bool(self.cfg.get("zh_traditional")))

    def set_dictionary(self, d: PinyinDict) -> None:
        with self.lock:
            self.zh = PinyinComposer(
                d, UserFreq(self._user_freq_path),
                traditional=bool(self.cfg.get("zh_traditional")),
                page_size=max(1, min(9, int(self.cfg.get("zh_page_size", 7)))),
            )

    # -------------------------------------------------- chế độ
    def set_mode(self, mode: str, source: str = "user") -> None:
        """Đổi chế độ. source = "user" (người dùng chọn) hoặc "focus" (tự đổi khi chuyển cửa sổ)."""
        with self.lock:
            if mode not in MODES:
                return
            self.reset()
            self.mode = mode
            self.cfg["last_mode"] = mode
            if source == "user":
                self._remember(mode)
        self.on_mode(self.mode, bool(self.cfg.get("zh_traditional")), source)

    def cycle_mode(self) -> None:
        self.set_mode(MODES[(MODES.index(self.mode) + 1) % len(MODES)])

    def set_traditional(self, value: bool) -> None:
        with self.lock:
            self.cfg["zh_traditional"] = bool(value)
            if self.zh:
                self.zh.set_traditional(bool(value))
            self._update_candidates()
        self.on_mode(self.mode, bool(value), "user")

    # -------------------------------------------------- ghi nhớ theo ứng dụng / cửa sổ
    def _remember(self, mode: str) -> None:
        if not self.focus:
            return
        hwnd, app = self.focus
        if self.field and app in self.field_apps:
            # đang ở một ô của ứng dụng theo dõi ô nhập: nhớ cho riêng ô này
            mem = self.field_modes.setdefault(app, {})
            if mem.get(self.field) != mode:
                mem[self.field] = mode
                self.on_memory_changed()
            return
        if self.memory_scope == "off":
            return
        if app in self.app_rules:
            return  # ứng dụng có quy tắc cố định thì không ghi nhớ
        changed = self.app_modes.get(app) != mode
        self.app_modes[app] = mode  # cửa sổ mới của ứng dụng này sẽ dùng chế độ này
        if self.memory_scope == "window":
            self.window_modes[hwnd] = mode
            self.window_modes.move_to_end(hwnd)
            while len(self.window_modes) > MAX_WINDOWS:
                self.window_modes.popitem(last=False)
        if changed:
            self.on_memory_changed()

    def mode_for(self, hwnd: int, app: str) -> str | None:
        """Chế độ nên dùng cho cửa sổ/ứng dụng này, hoặc None nếu giữ nguyên."""
        app = app.lower()
        if app in self.app_rules:
            return self.app_rules[app]
        if self.memory_scope == "off":
            return None
        if self.memory_scope == "window" and hwnd in self.window_modes:
            return self.window_modes[hwnd]
        return self.app_modes.get(app)

    def on_focus(self, hwnd: int, app: str) -> None:
        """Gọi khi người dùng chuyển sang cửa sổ khác."""
        app = app.lower()
        with self.lock:
            if self.focus and self.focus[0] == hwnd:
                return
            self.reset()
            self.focus = (hwnd, app)
            self.field = None
            target = self.mode_for(hwnd, app)
        if target and target != self.mode:
            self.set_mode(target, source="focus")

    # -------------------------------------------------- ghi nhớ theo ô nhập liệu
    def is_field_app(self, app: str) -> bool:
        return app.lower() in self.field_apps

    def mode_for_field(self, app: str, role: str, name: str) -> str | None:
        app = app.lower()
        rule = self.field_apps.get(app)
        if rule is None:
            return None
        learned = self.field_modes.get(app, {}).get(field_key(role, name))
        if learned:
            return learned
        kind = field_kind(role)
        target = rule.get(kind) if kind != "other" else None
        return target if target in MODES else None

    def on_field(self, hwnd: int, app: str, role: str, name: str) -> None:
        """Gọi khi con trỏ nhập chuyển sang một ô khác trong ứng dụng theo dõi ô nhập."""
        app = app.lower()
        if app not in self.field_apps:
            return
        key = field_key(role, name)
        with self.lock:
            if not self.focus or self.focus[0] != hwnd:
                self.focus = (hwnd, app)
            kind = field_kind(role)
            new_field = key if kind != "other" or key in self.field_modes.get(app, {}) else None
            if new_field == self.field:
                return
            self.reset()
            self.field = new_field
            target = self.mode_for_field(app, role, name) if new_field else None
        if target and target != self.mode:
            self.set_mode(target, source="focus")

    def forget_all(self) -> None:
        with self.lock:
            self.app_modes.clear()
            self.window_modes.clear()
            self.field_modes.clear()
        self.on_memory_changed()

    def reset(self) -> None:
        """Bỏ trạng thái đang gõ (khi click chuột, đổi cửa sổ...)."""
        with self.lock:
            self._dirty = True
            self.vi.reset()
            if self.zh and self.zh.active:
                self.zh.clear()
                self._update_candidates()

    # -------------------------------------------------- xử lý phím
    # -------------------------------------------------- ghi phím tắt (bảng điều khiển)
    def begin_capture(self, callback: Callable[[str | None], None]) -> None:
        """Phím tắt tiếp theo người dùng bấm được gửi cho `callback` dưới dạng chữ
        (vd "ctrl+shift+space"); "" nếu bấm Backspace (xoá), None nếu bấm Esc (huỷ)."""
        with self.lock:
            self._capture = callback

    def cancel_capture(self) -> None:
        with self.lock:
            self._capture = None

    @property
    def capturing(self) -> bool:
        return self._capture is not None

    # -------------------------------------------------- xử lý phím
    def handle_key(self, ev: KeyEvent) -> bool:
        """Phím được nhấn xuống. Trả về True nếu phím bị chặn (không gửi tới ứng dụng)."""
        mod = modifier_name(ev.vk)
        with self.lock:
            if mod:
                if not self._mods_down:
                    self._mods_peak = set()
                    self._dirty = False
                self._mods_down.add(mod)
                self._mods_peak.add(mod)
                return False
            if ev.vk == K.VK_CAPITAL:
                return False
            self._dirty = True
            if self._capture:
                cb, self._capture = self._capture, None
                if ev.plain and not ev.shift and ev.vk == K.VK_ESCAPE:
                    cb(None)
                elif ev.plain and not ev.shift and ev.vk == K.VK_BACK:
                    cb("")
                else:
                    cb(hotkey_from_event(ev).to_text())
                return True
            if self._handle_hotkey(ev):
                if ev.alt or ev.win:
                    self.sender.suppress_menu()
                return True
            if ev.own_window:
                return False  # gõ trong bảng điều khiển: để nguyên
            if self.mode == "vi":
                return self._key_vi(ev)
            if self.mode == "zh" and self.zh is not None:
                return self._key_zh(ev)
            return False

    def handle_key_up(self, vk: int) -> None:
        """Phím được thả ra: dùng cho phím tắt chỉ gồm phím bổ trợ (Ctrl+Shift)."""
        mod = modifier_name(vk)
        if not mod:
            return
        with self.lock:
            self._mods_down.discard(mod)
            if self._mods_down or self._dirty:
                return
            self._dirty = True
            peak = frozenset(self._mods_peak)
            if len(peak) < 2:
                return
            if self._capture:
                cb, self._capture = self._capture, None
                cb(hotkey_from_mods(peak).to_text())
                return
            for name, fn in self._actions():
                h = self.hotkeys.get(name)
                if h and h.matches_mods(peak):
                    fn()
                    return

    def _actions(self) -> list[tuple[str, Callable[[], None]]]:
        acts: list[tuple[str, Callable[[], None]]] = [
            ("cycle", self.cycle_mode),
            ("english", lambda: self.set_mode("en")),
            ("vietnamese", lambda: self.set_mode("vi")),
            ("chinese", lambda: self.set_mode("zh")),
            ("toggle_vi_en", lambda: self.set_mode("en" if self.mode == "vi" else "vi")),
            ("settings", lambda: self.on_open_settings()),
        ]
        if self.mode == "zh":
            acts.append(("toggle_traditional",
                         lambda: self.set_traditional(not self.cfg.get("zh_traditional"))))
        return acts

    def _handle_hotkey(self, ev: KeyEvent) -> bool:
        for name, fn in self._actions():
            h = self.hotkeys.get(name)
            if h and h.matches(ev):
                fn()
                return True
        return False

    # ---------------- tiếng Việt
    def _key_vi(self, ev: KeyEvent) -> bool:
        if ev.is_letter and ev.plain:
            ch = ev.letter
            old = self.vi.output
            new = self.vi.feed(ch)
            if new == old + ch:
                return False  # không biến đổi gì: để phím đi qua bình thường
            p = 0
            while p < len(old) and p < len(new) and old[p] == new[p]:
                p += 1
            self.sender.replace(len(old) - p, new[p:])
            return True
        if ev.vk == K.VK_BACK and ev.plain and self.vi.active:
            self.vi.backspace()
            return False
        self.vi.reset()
        return False

    # ---------------- tiếng Trung
    def _key_zh(self, ev: KeyEvent) -> bool:
        zh = self.zh
        assert zh is not None
        if zh.active:
            handled = self._key_zh_composing(ev)
            if handled is not None:
                self._update_candidates()
                return handled
            # phím khác: chốt ứng viên đang chọn rồi xử lý phím như bình thường
            text = zh.select()
            if text:
                self.sender.replace(0, text)
            zh.clear()
            self._update_candidates()

        if ev.is_letter and ev.plain and not ev.shift and not ev.caps:
            self._caret = self.sender.caret_pos()
            zh.add(ev.letter)
            self._update_candidates()
            return True
        if ev.plain and self.cfg.get("zh_fullwidth_punct", True):
            p = ZH_PUNCT.get((ev.vk, ev.shift))
            if p:
                self.sender.replace(0, p)
                return True
        return False

    def _key_zh_composing(self, ev: KeyEvent) -> bool | None:
        zh = self.zh
        assert zh is not None
        if not ev.plain:
            return None
        vk = ev.vk
        if ev.is_letter:
            zh.add(ev.letter)
        elif vk == K.VK_OEM_7 and not ev.shift:
            zh.add("'")
        elif ev.digit is not None and ev.digit >= 1:
            text = zh.select(ev.digit - 1)
            if text:
                self.sender.replace(0, text)
        elif vk == K.VK_SPACE:
            text = zh.select()
            if text:
                self.sender.replace(0, text)
            else:
                self.sender.replace(0, zh.commit_raw())
        elif vk == K.VK_RETURN:
            self.sender.replace(0, zh.commit_raw())
        elif vk == K.VK_BACK:
            zh.backspace()
        elif vk == K.VK_ESCAPE:
            zh.clear()
        elif vk in (K.VK_OEM_MINUS, K.VK_PRIOR):
            zh.prev_page()
        elif vk in (K.VK_OEM_PLUS, K.VK_NEXT, K.VK_TAB):
            zh.next_page()
        elif vk in (K.VK_LEFT, K.VK_UP):
            zh.move(-1)
        elif vk in (K.VK_RIGHT, K.VK_DOWN):
            zh.move(1)
        else:
            return None
        return True

    def _update_candidates(self) -> None:
        zh = self.zh
        if not zh or not zh.active:
            self.on_candidates(None)
            return
        self.on_candidates({
            "buffer": zh.buffer,
            "items": [c.text for c in zh.page_items()],
            "highlight": zh.highlight,
            "page": zh.page,
            "page_count": zh.page_count,
            "caret": self._caret,
        })
