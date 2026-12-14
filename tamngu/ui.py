"""Giao diện bằng Tkinter: cửa sổ chọn chữ Hán và thông báo đổi chế độ."""

from __future__ import annotations

import queue
import tkinter as tk
from typing import Callable

from . import win32

BG = "#ffffff"
FG = "#1f2328"
MUTED = "#6e7781"
ACCENT = "#0969da"
BORDER = "#d0d7de"

MODE_STYLE = {
    "en": ("EN", "English", "#57606a"),
    "vi": ("VI", "Tiếng Việt", "#cf222e"),
    "zh": ("中", "中文 Pinyin", "#1a7f37"),
}


class _Floating:
    def __init__(self, root: tk.Tk) -> None:
        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.configure(bg=BORDER)
        self.win.update_idletasks()
        self.hwnd = win32.top_hwnd(self.win.winfo_id())
        win32.make_floating(self.hwnd)
        win32.hide(self.hwnd)
        self.visible = False

    def show_at(self, x: int, y: int) -> None:
        self.win.update_idletasks()
        w, h = self.win.winfo_reqwidth(), self.win.winfo_reqheight()
        sw, sh = self.win.winfo_screenwidth(), self.win.winfo_screenheight()
        x = max(0, min(x, sw - w - 4))
        if y + h > sh - 40:
            y = max(0, y - h - 36)
        self.win.geometry(f"+{x}+{y}")
        win32.show_no_activate(self.hwnd, x, y)
        self.visible = True

    def hide(self) -> None:
        if self.visible:
            win32.hide(self.hwnd)
            self.visible = False


class CandidateWindow(_Floating):
    def __init__(self, root: tk.Tk, font_size: int = 14) -> None:
        super().__init__(root)
        self.font = ("Microsoft YaHei UI", font_size)
        self.small = ("Segoe UI", max(9, font_size - 4))
        inner = tk.Frame(self.win, bg=BG, padx=8, pady=4)
        inner.pack(padx=1, pady=1)
        self.buf = tk.Label(inner, bg=BG, fg=ACCENT, font=self.small, anchor="w")
        self.buf.pack(fill="x")
        self.row = tk.Frame(inner, bg=BG)
        self.row.pack(fill="x")
        self.labels: list[tk.Label] = []
        self.pager = tk.Label(inner, bg=BG, fg=MUTED, font=self.small, anchor="e")
        self.pager.pack(fill="x")
        self._last_pos: tuple[int, int] | None = None

    def set_font(self, size: int) -> None:
        self.font = ("Microsoft YaHei UI", size)
        self.small = ("Segoe UI", max(9, size - 4))
        self.buf.configure(font=self.small)
        self.pager.configure(font=self.small)
        for lb in self.labels:
            lb.configure(font=self.font)

    def update(self, state: dict | None) -> None:
        if not state:
            self.hide()
            self._last_pos = None
            return
        self.buf.configure(text=state["buffer"])
        items = state["items"]
        while len(self.labels) < len(items):
            lb = tk.Label(self.row, bg=BG, font=self.font, padx=4)
            lb.pack(side="left")
            self.labels.append(lb)
        for i, lb in enumerate(self.labels):
            if i < len(items):
                hl = i == state["highlight"]
                lb.configure(text=f"{i + 1}.{items[i]}", fg="#ffffff" if hl else FG,
                             bg=ACCENT if hl else BG)
                lb.pack(side="left")
            else:
                lb.pack_forget()
        self.pager.configure(
            text=f"◀ -   {state['page'] + 1}/{state['page_count']}   = ▶" if state["page_count"] > 1 else "")
        pos = state.get("caret") or self._last_pos or (200, 200)
        self._last_pos = pos
        self.show_at(*pos)


class ModeToast(_Floating):
    def __init__(self, root: tk.Tk) -> None:
        super().__init__(root)
        self.label = tk.Label(self.win, font=("Segoe UI", 16, "bold"), fg="#ffffff",
                              padx=22, pady=10)
        self.label.pack(padx=0, pady=0)
        self._job = None

    def flash(self, mode: str, traditional: bool) -> None:
        short, name, color = MODE_STYLE[mode]
        if mode == "zh":
            name += " · " + ("繁體" if traditional else "简体")
        self.label.configure(text=f"{short}   {name}", bg=color)
        self.win.configure(bg=color)
        self.win.update_idletasks()
        sw, sh = self.win.winfo_screenwidth(), self.win.winfo_screenheight()
        w = self.win.winfo_reqwidth()
        self.show_at((sw - w) // 2, int(sh * 0.82))
        if self._job:
            self.win.after_cancel(self._job)
        self._job = self.win.after(900, self.hide)


class UI:
    """Chạy ở luồng chính; các luồng khác gửi việc qua hàng đợi `post`."""

    def __init__(self, font_size: int = 14) -> None:
        self.root = tk.Tk()
        self.root.withdraw()
        self.cands = CandidateWindow(self.root, font_size)
        self.toast = ModeToast(self.root)
        self._q: queue.Queue[Callable[[], None]] = queue.Queue()
        self.root.after(10, self._poll)

    def post(self, fn: Callable[[], None]) -> None:
        self._q.put(fn)

    def _poll(self) -> None:
        try:
            while True:
                self._q.get_nowait()()
        except queue.Empty:
            pass
        except Exception:
            import logging

            logging.getLogger(__name__).exception("Lỗi giao diện")
        self.root.after(10, self._poll)

    def run(self) -> None:
        self.root.mainloop()

    def quit(self) -> None:
        self.post(self.root.destroy)
