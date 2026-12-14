"""Mã phím ảo Windows (virtual-key) và phân tích phím tắt."""

from __future__ import annotations

from dataclasses import dataclass

VK_BACK = 0x08
VK_TAB = 0x09
VK_RETURN = 0x0D
VK_SHIFT = 0x10
VK_CONTROL = 0x11
VK_MENU = 0x12  # Alt
VK_CAPITAL = 0x14
VK_ESCAPE = 0x1B
VK_SPACE = 0x20
VK_PRIOR = 0x21  # Page Up
VK_NEXT = 0x22  # Page Down
VK_LEFT, VK_UP, VK_RIGHT, VK_DOWN = 0x25, 0x26, 0x27, 0x28
VK_LWIN, VK_RWIN = 0x5B, 0x5C
VK_NUMPAD0 = 0x60
VK_LSHIFT, VK_RSHIFT = 0xA0, 0xA1
VK_LCONTROL, VK_RCONTROL = 0xA2, 0xA3
VK_LMENU, VK_RMENU = 0xA4, 0xA5
VK_OEM_1 = 0xBA  # ;:
VK_OEM_PLUS = 0xBB  # =+
VK_OEM_COMMA = 0xBC  # ,<
VK_OEM_MINUS = 0xBD  # -_
VK_OEM_PERIOD = 0xBE  # .>
VK_OEM_2 = 0xBF  # /?
VK_OEM_3 = 0xC0  # `~
VK_OEM_4 = 0xDB  # [{
VK_OEM_5 = 0xDC  # \|
VK_OEM_6 = 0xDD  # ]}
VK_OEM_7 = 0xDE  # '"

SHIFT_KEYS = {VK_SHIFT, VK_LSHIFT, VK_RSHIFT}
CTRL_KEYS = {VK_CONTROL, VK_LCONTROL, VK_RCONTROL}
ALT_KEYS = {VK_MENU, VK_LMENU, VK_RMENU}
WIN_KEYS = {VK_LWIN, VK_RWIN}
MODIFIER_KEYS = SHIFT_KEYS | CTRL_KEYS | ALT_KEYS | WIN_KEYS | {VK_CAPITAL}

NAMED = {
    "space": VK_SPACE, "tab": VK_TAB, "enter": VK_RETURN, "esc": VK_ESCAPE,
    "backspace": VK_BACK, "`": VK_OEM_3, "-": VK_OEM_MINUS, "=": VK_OEM_PLUS,
    ",": VK_OEM_COMMA, ".": VK_OEM_PERIOD, "/": VK_OEM_2, ";": VK_OEM_1,
    "'": VK_OEM_7, "[": VK_OEM_4, "]": VK_OEM_6, "\\": VK_OEM_5,
}
for _i in range(1, 13):
    NAMED[f"f{_i}"] = 0x6F + _i


@dataclass(frozen=True)
class KeyEvent:
    vk: int
    shift: bool = False
    ctrl: bool = False
    alt: bool = False
    win: bool = False
    caps: bool = False
    own_window: bool = False  # đang gõ trong cửa sổ của chính bộ gõ (bảng điều khiển)

    @property
    def is_letter(self) -> bool:
        return 0x41 <= self.vk <= 0x5A

    @property
    def letter(self) -> str:
        """Chữ cái (đã xét Shift / Caps Lock)."""
        ch = chr(self.vk)  # vk của chữ cái trùng mã ASCII chữ hoa
        return ch if (self.shift != self.caps) else ch.lower()

    @property
    def digit(self) -> int | None:
        if 0x30 <= self.vk <= 0x39 and not self.shift:
            return self.vk - 0x30
        if VK_NUMPAD0 <= self.vk <= VK_NUMPAD0 + 9:
            return self.vk - VK_NUMPAD0
        return None

    @property
    def plain(self) -> bool:
        """Không giữ Ctrl / Alt / Win."""
        return not (self.ctrl or self.alt or self.win)


MOD_ORDER = ("ctrl", "shift", "alt", "win")


def modifier_name(vk: int) -> str | None:
    if vk in CTRL_KEYS:
        return "ctrl"
    if vk in SHIFT_KEYS:
        return "shift"
    if vk in ALT_KEYS:
        return "alt"
    if vk in WIN_KEYS:
        return "win"
    return None


@dataclass(frozen=True)
class Hotkey:
    """Phím tắt. vk = None nghĩa là chỉ gồm phím bổ trợ (vd Ctrl+Shift kiểu Unikey):
    kích hoạt khi nhấn rồi thả mà không bấm phím nào khác."""

    vk: int | None
    shift: bool
    ctrl: bool
    alt: bool
    win: bool

    @property
    def mods(self) -> frozenset[str]:
        return frozenset(m for m in MOD_ORDER if getattr(self, m))

    def matches(self, ev: KeyEvent) -> bool:
        return (self.vk is not None and ev.vk == self.vk and ev.shift == self.shift
                and ev.ctrl == self.ctrl and ev.alt == self.alt and ev.win == self.win)

    def matches_mods(self, mods: set[str] | frozenset[str]) -> bool:
        return self.vk is None and self.mods == frozenset(mods)

    def to_text(self) -> str:
        parts = [m for m in MOD_ORDER if getattr(self, m)]
        if self.vk is not None:
            parts.append(vk_name(self.vk))
        return "+".join(parts)

    def pretty(self) -> str:
        names = {"ctrl": "Ctrl", "shift": "Shift", "alt": "Alt", "win": "Win"}
        parts = [names[m] for m in MOD_ORDER if getattr(self, m)]
        if self.vk is not None:
            n = vk_name(self.vk)
            parts.append(n.upper() if len(n) <= 3 and n[:1] in "fF" and n[1:].isdigit()
                         else n.capitalize() if len(n) > 1 else n.upper())
        return " + ".join(parts)


_VK_TO_NAME = {v: k for k, v in NAMED.items()}


def vk_name(vk: int) -> str:
    if 0x41 <= vk <= 0x5A or 0x30 <= vk <= 0x39:
        return chr(vk).lower()
    return _VK_TO_NAME.get(vk, f"vk{vk:02x}")


def hotkey_from_event(ev: KeyEvent) -> Hotkey:
    return Hotkey(ev.vk, ev.shift, ev.ctrl, ev.alt, ev.win)


def hotkey_from_mods(mods: set[str] | frozenset[str]) -> Hotkey:
    return Hotkey(None, "shift" in mods, "ctrl" in mods, "alt" in mods, "win" in mods)


def parse_hotkey(text: str) -> Hotkey | None:
    if not text:
        return None
    parts = [p.strip().lower() for p in text.replace(" ", "").split("+") if p.strip()]
    if not parts:
        return None
    alias = {"control": "ctrl"}
    parts = [alias.get(p, p) for p in parts]
    if all(p in MOD_ORDER for p in parts):
        mods = set(parts)
        return hotkey_from_mods(mods) if len(mods) >= 2 else None
    mods = set(parts[:-1])
    key = parts[-1]
    if len(key) == 1 and key.isalnum():
        vk = ord(key.upper())
    elif key in NAMED:
        vk = NAMED[key]
    elif key.startswith("vk") and len(key) > 2:
        try:
            vk = int(key[2:], 16)
        except ValueError:
            return None
    else:
        return None
    return Hotkey(vk, "shift" in mods, "ctrl" in mods, "alt" in mods, "win" in mods)
