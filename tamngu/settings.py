"""Bảng điều khiển (giống Unikey): chỉnh mọi tuỳ chọn và phím tắt bằng giao diện."""

from __future__ import annotations

import copy
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable, Protocol

from . import config
from .keys import parse_hotkey

MODE_LABELS = {"en": "English", "vi": "Tiếng Việt", "zh": "中文 Pinyin"}
LABEL_MODES = {v: k for k, v in MODE_LABELS.items()}
START_LAST = "Nhớ ngôn ngữ dùng lần cuối"

HOTKEY_ROWS = [
    ("cycle", "Đổi vòng English → Việt → 中文"),
    ("english", "Chuyển sang English"),
    ("vietnamese", "Chuyển sang Tiếng Việt"),
    ("chinese", "Chuyển sang 中文 Pinyin"),
    ("toggle_traditional", "Giản thể ↔ phồn thể (khi gõ 中文)"),
    ("settings", "Mở bảng điều khiển"),
]
VI_PRESETS = ["ctrl+shift", "alt+z"]


class Host(Protocol):
    """Những gì bảng điều khiển cần từ ứng dụng (xem app.App)."""

    cfg: dict
    controller: object

    def post(self, fn: Callable[[], None]) -> None: ...
    def autostart_enabled(self) -> bool: ...
    def apply_settings(self, cfg: dict, app_modes: dict[str, str], autostart: bool,
                       field_modes: dict[str, dict[str, str]] | None = None) -> None: ...


def pretty(text: str) -> str:
    h = parse_hotkey(text)
    return h.pretty() if h else "(không dùng)"


def normalize_app(name: str) -> str:
    name = name.strip().strip('"').replace("/", "\\").rsplit("\\", 1)[-1].lower()
    if name and "." not in name:
        name += ".exe"
    return name


class SettingsWindow:
    def __init__(self, root: tk.Tk, host: Host) -> None:
        self.host = host
        self.ctl = host.controller
        self.win = tk.Toplevel(root)
        self.win.title("Tam Ngữ IME – Bảng điều khiển")
        self.win.resizable(False, False)
        self.win.protocol("WM_DELETE_WINDOW", self.close)
        self._set_icon()

        self.work = copy.deepcopy(host.cfg)
        with self.ctl.lock:
            self.memory: dict[str, str] = dict(self.ctl.app_modes)
            self.field_memory: dict[str, dict[str, str]] = {
                a: dict(m) for a, m in self.ctl.field_modes.items()}
        self.autostart = tk.BooleanVar(value=host.autostart_enabled())
        self._capturing: str | None = None

        self.v: dict[str, tk.Variable] = {}
        self.hk_vars: dict[str, tk.StringVar] = {}
        self.hk_entries: dict[str, ttk.Entry] = {}

        outer = ttk.Frame(self.win, padding=10)
        outer.pack(fill="both", expand=True)
        nb = ttk.Notebook(outer)
        nb.pack(fill="both", expand=True)
        nb.add(self._tab_general(nb), text="  Chung  ")
        nb.add(self._tab_hotkeys(nb), text="  Phím tắt  ")
        nb.add(self._tab_vietnamese(nb), text="  Tiếng Việt  ")
        nb.add(self._tab_chinese(nb), text="  Tiếng Trung  ")
        nb.add(self._tab_apps(nb), text="  Ứng dụng  ")
        nb.add(self._tab_fields(nb), text="  Ô nhập liệu  ")
        self.notebook = nb

        bar = ttk.Frame(outer, padding=(0, 10, 0, 0))
        bar.pack(fill="x")
        ttk.Button(bar, text="Mặc định", command=self.reset_defaults).pack(side="left")
        ttk.Button(bar, text="Áp dụng", command=self.apply).pack(side="right")
        ttk.Button(bar, text="Huỷ", command=self.close).pack(side="right", padx=6)
        ttk.Button(bar, text="OK", command=self.ok, default="active").pack(side="right")

        self.load_values(self.work)
        self.show()

    # ------------------------------------------------------------ cửa sổ
    def _set_icon(self) -> None:
        try:
            from PIL import ImageTk

            from .tray import make_icon

            self._icon = ImageTk.PhotoImage(make_icon("vi", False), master=self.win)
            self.win.iconphoto(False, self._icon)
        except Exception:
            pass

    def show(self) -> None:
        self.win.deiconify()
        self.win.update_idletasks()
        w, h = self.win.winfo_reqwidth(), self.win.winfo_reqheight()
        sw, sh = self.win.winfo_screenwidth(), self.win.winfo_screenheight()
        self.win.geometry(f"+{(sw - w) // 2}+{(sh - h) // 3}")
        self.win.lift()
        self.win.attributes("-topmost", True)
        self.win.after(300, lambda: self.win.attributes("-topmost", False))
        self.win.focus_force()

    def close(self) -> None:
        self._stop_capture()
        self.win.destroy()

    @property
    def alive(self) -> bool:
        try:
            return bool(self.win.winfo_exists())
        except tk.TclError:
            return False

    # ------------------------------------------------------------ tiện ích
    def _var(self, key: str, kind=tk.StringVar) -> tk.Variable:
        if key not in self.v:
            self.v[key] = kind(master=self.win)
        return self.v[key]

    def _check(self, parent, text: str, key: str) -> ttk.Checkbutton:
        cb = ttk.Checkbutton(parent, text=text, variable=self._var(key, tk.BooleanVar))
        cb.pack(anchor="w", pady=2)
        return cb

    @staticmethod
    def _group(parent, text: str) -> ttk.LabelFrame:
        g = ttk.LabelFrame(parent, text=text, padding=(10, 6))
        g.pack(fill="x", pady=(0, 8))
        return g

    # ------------------------------------------------------------ thẻ Chung
    def _tab_general(self, nb) -> ttk.Frame:
        f = ttk.Frame(nb, padding=12)
        g = self._group(f, "Khi khởi động")
        row = ttk.Frame(g)
        row.pack(fill="x", pady=2)
        ttk.Label(row, text="Ngôn ngữ ban đầu:").pack(side="left")
        ttk.Combobox(row, textvariable=self._var("start"), state="readonly", width=30,
                     values=[START_LAST, *MODE_LABELS.values()]).pack(side="left", padx=8)
        ttk.Checkbutton(g, text="Khởi động cùng Windows", variable=self.autostart).pack(anchor="w", pady=2)
        self._check(g, "Mở bảng điều khiển mỗi khi khởi động bộ gõ", "show_settings_on_start")

        g = self._group(f, "Ghi nhớ ngôn ngữ khi chuyển cửa sổ")
        for value, text in (("app", "Theo từng ứng dụng (Zalo luôn tiếng Việt, VS Code luôn English…)"),
                            ("window", "Theo từng cửa sổ"),
                            ("off", "Tắt – dùng chung một ngôn ngữ cho mọi nơi")):
            ttk.Radiobutton(g, text=text, value=value,
                            variable=self._var("remember_per")).pack(anchor="w", pady=1)

        g = self._group(f, "Thông báo")
        self._check(g, "Hiện thông báo nhỏ giữa màn hình khi đổi ngôn ngữ", "show_osd")
        self._check(g, "Thông báo cả khi bộ gõ tự đổi lúc chuyển cửa sổ", "osd_on_focus")
        return f

    # ------------------------------------------------------------ thẻ Phím tắt
    def _hotkey_row(self, parent, row: int, name: str, label: str) -> None:
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=3)
        var = tk.StringVar(master=self.win)
        self.hk_vars[name] = var
        e = ttk.Entry(parent, textvariable=var, width=24, state="readonly", justify="center")
        e.grid(row=row, column=1, padx=8)
        self.hk_entries[name] = e
        ttk.Button(parent, text="Đặt…", width=6,
                   command=lambda: self._start_capture(name)).grid(row=row, column=2)
        ttk.Button(parent, text="Xoá", width=5,
                   command=lambda: self._set_hotkey(name, "")).grid(row=row, column=3, padx=(4, 0))

    def _tab_hotkeys(self, nb) -> ttk.Frame:
        f = ttk.Frame(nb, padding=12)
        g = self._group(f, "Bật / tắt tiếng Việt (như Unikey)")
        presets = ttk.Frame(g)
        presets.pack(fill="x")
        pv = self._var("vi_preset")
        ttk.Radiobutton(presets, text="Ctrl + Shift", value="ctrl+shift", variable=pv,
                        command=self._preset_changed).pack(side="left", padx=(0, 16))
        ttk.Radiobutton(presets, text="Alt + Z", value="alt+z", variable=pv,
                        command=self._preset_changed).pack(side="left", padx=(0, 16))
        ttk.Radiobutton(presets, text="Khác:", value="custom", variable=pv,
                        command=self._preset_changed).pack(side="left")
        custom = ttk.Frame(presets)
        custom.pack(side="left")
        self._hotkey_row(custom, 0, "toggle_vi_en", "")

        g = self._group(f, "Chuyển ngôn ngữ")
        grid = ttk.Frame(g)
        grid.pack(fill="x")
        for i, (name, label) in enumerate(HOTKEY_ROWS):
            self._hotkey_row(grid, i, name, label)

        self.hk_status = ttk.Label(f, foreground="#57606a", wraplength=620, justify="left")
        self.hk_status.pack(fill="x", pady=(2, 0))
        self._hint()
        return f

    def _hint(self, text: str | None = None, error: bool = False) -> None:
        self.hk_status.configure(
            foreground="#cf222e" if error else "#57606a",
            text=text or ("Bấm “Đặt…” rồi nhấn tổ hợp phím muốn dùng. Có thể chỉ dùng phím bổ trợ "
                          "như Ctrl + Shift (nhấn rồi thả). Esc để huỷ, Backspace để bỏ phím tắt."))

    def _preset_changed(self) -> None:
        p = self._var("vi_preset").get()
        if p in VI_PRESETS:
            self._set_hotkey("toggle_vi_en", p)

    def _start_capture(self, name: str) -> None:
        self._stop_capture()
        self._capturing = name
        self.hk_vars[name].set("Nhấn tổ hợp phím…")
        self._hint("Đang chờ bạn nhấn phím… (Esc để huỷ, Backspace để bỏ phím tắt)")

        def got(result: str | None) -> None:
            self.host.post(lambda: self._captured(name, result))

        self.ctl.begin_capture(got)

    def _captured(self, name: str, result: str | None) -> None:
        if not self.alive or self._capturing != name:
            return
        self._capturing = None
        if result is None:
            self._set_hotkey(name, self.work["hotkeys"].get(name, ""))
            self._hint()
            return
        if result and parse_hotkey(result) is None:
            self._set_hotkey(name, self.work["hotkeys"].get(name, ""))
            self._hint("Tổ hợp này không dùng được. Hãy dùng ít nhất hai phím bổ trợ "
                       "(vd Ctrl + Shift) hoặc phím bổ trợ + một phím.", error=True)
            return
        self._set_hotkey(name, result)

    def _stop_capture(self) -> None:
        if self._capturing:
            name, self._capturing = self._capturing, None
            self.ctl.cancel_capture()
            if self.alive:
                self._set_hotkey(name, self.work["hotkeys"].get(name, ""))

    def _set_hotkey(self, name: str, text: str) -> None:
        self.work["hotkeys"][name] = text
        self.hk_vars[name].set(pretty(text))
        if name == "toggle_vi_en":
            self._var("vi_preset").set(text if text in VI_PRESETS else "custom")
        dup = self._duplicates()
        if dup:
            self._hint("Trùng phím tắt: " + "; ".join(dup), error=True)
        else:
            self._hint()

    def _duplicates(self) -> list[str]:
        labels = dict(HOTKEY_ROWS, toggle_vi_en="Bật / tắt tiếng Việt")
        seen: dict[str, str] = {}
        out = []
        for name, text in self.work["hotkeys"].items():
            h = parse_hotkey(text)
            if not h:
                continue
            key = h.to_text()
            if key in seen:
                out.append(f"{h.pretty()} dùng cho cả “{labels.get(seen[key], seen[key])}” "
                           f"và “{labels.get(name, name)}”")
            else:
                seen[key] = name
        return out

    # ------------------------------------------------------------ thẻ Tiếng Việt
    def _tab_vietnamese(self, nb) -> ttk.Frame:
        f = ttk.Frame(nb, padding=12)
        g = self._group(f, "Kiểu gõ và bảng mã")
        row = ttk.Frame(g)
        row.pack(fill="x", pady=2)
        ttk.Label(row, text="Kiểu gõ:", width=10).pack(side="left")
        cb = ttk.Combobox(row, values=["Telex"], state="disabled", width=18)
        cb.pack(side="left")
        cb.set("Telex")
        row = ttk.Frame(g)
        row.pack(fill="x", pady=2)
        ttk.Label(row, text="Bảng mã:", width=10).pack(side="left")
        cb = ttk.Combobox(row, values=["Unicode dựng sẵn"], state="disabled", width=18)
        cb.pack(side="left")
        cb.set("Unicode dựng sẵn")

        g = self._group(f, "Đặt dấu thanh")
        ttk.Radiobutton(g, text="Kiểu cũ:  òa, úy   (hòa, thúy, khỏe)", value="old",
                        variable=self._var("tone_style")).pack(anchor="w", pady=1)
        ttk.Radiobutton(g, text="Kiểu mới:  oà, uý   (hoà, thuý, khoẻ)", value="new",
                        variable=self._var("tone_style")).pack(anchor="w", pady=1)

        g = self._group(f, "Tuỳ chọn")
        self._check(g, "Gõ w đứng riêng thành ư  (w → ư, ww → w)", "w_as_u")
        self._check(g, "Tự khôi phục từ không phải tiếng Việt  (class, windows, google…)",
                    "vi_auto_restore")
        ttk.Label(g, foreground="#57606a", wraplength=620,
                  text="Luôn cho phép đặt dấu tự do: tieengs, tieesng, tiengse đều ra “tiếng”.").pack(
            anchor="w", pady=(4, 0))
        return f

    # ------------------------------------------------------------ thẻ Tiếng Trung
    def _tab_chinese(self, nb) -> ttk.Frame:
        f = ttk.Frame(nb, padding=12)
        g = self._group(f, "Bộ chữ")
        ttk.Radiobutton(g, text="Giản thể  简体中文", value="simp",
                        variable=self._var("zh_script")).pack(anchor="w", pady=1)
        ttk.Radiobutton(g, text="Phồn thể  繁體中文", value="trad",
                        variable=self._var("zh_script")).pack(anchor="w", pady=1)

        g = self._group(f, "Cửa sổ chọn chữ")
        row = ttk.Frame(g)
        row.pack(fill="x", pady=2)
        ttk.Label(row, text="Số chữ mỗi trang:", width=20).pack(side="left")
        ttk.Spinbox(row, from_=3, to=9, width=5, state="readonly",
                    textvariable=self._var("zh_page_size", tk.IntVar)).pack(side="left")
        row = ttk.Frame(g)
        row.pack(fill="x", pady=2)
        ttk.Label(row, text="Cỡ chữ:", width=20).pack(side="left")
        ttk.Spinbox(row, from_=10, to=28, width=5, state="readonly",
                    textvariable=self._var("zh_font_size", tk.IntVar)).pack(side="left")

        g = self._group(f, "Tuỳ chọn")
        self._check(g, "Dấu câu kiểu Trung Quốc  ( , → ，  . → 。  ? → ？ )", "zh_fullwidth_punct")
        return f

    # ------------------------------------------------------------ thẻ Ứng dụng
    @staticmethod
    def _tree(parent) -> ttk.Treeview:
        frame = ttk.Frame(parent)
        frame.pack(fill="x")
        t = ttk.Treeview(frame, columns=("app", "mode"), show="headings", height=5,
                         selectmode="extended")
        t.heading("app", text="Ứng dụng")
        t.heading("mode", text="Ngôn ngữ")
        t.column("app", width=300)
        t.column("mode", width=130)
        sb = ttk.Scrollbar(frame, orient="vertical", command=t.yview)
        t.configure(yscrollcommand=sb.set)
        t.pack(side="left", fill="x", expand=True)
        sb.pack(side="right", fill="y")
        return t

    def _tab_apps(self, nb) -> ttk.Frame:
        f = ttk.Frame(nb, padding=12)
        g = self._group(f, "Luôn dùng ngôn ngữ cố định")
        self.rules_tree = self._tree(g)
        row = ttk.Frame(g)
        row.pack(fill="x", pady=(6, 0))
        self.rule_app = tk.StringVar(master=self.win)
        self.rule_mode = tk.StringVar(master=self.win, value=MODE_LABELS["en"])
        ttk.Entry(row, textvariable=self.rule_app, width=24).pack(side="left")
        ttk.Combobox(row, textvariable=self.rule_mode, values=list(MODE_LABELS.values()),
                     state="readonly", width=12).pack(side="left", padx=6)
        ttk.Button(row, text="Thêm", command=self._add_rule).pack(side="left")
        ttk.Button(row, text="Xoá", command=self._remove_rules).pack(side="left", padx=4)
        ttk.Label(g, foreground="#57606a", text="Gõ tên file chạy, vd: valorant.exe, wechat.exe").pack(
            anchor="w", pady=(4, 0))

        g = self._group(f, "Đã tự ghi nhớ")
        self.mem_tree = self._tree(g)
        row = ttk.Frame(g)
        row.pack(fill="x", pady=(6, 0))
        ttk.Button(row, text="Quên mục đã chọn", command=self._forget_selected).pack(side="left")
        ttk.Button(row, text="Quên tất cả", command=self._forget_all).pack(side="left", padx=4)
        ttk.Button(row, text="Chuyển thành cố định", command=self._memory_to_rule).pack(side="left")
        return f

    # ------------------------------------------------------------ thẻ Ô nhập liệu
    FIELD_CHOICES = ["Giữ nguyên", *MODE_LABELS.values()]

    def _tab_fields(self, nb) -> ttk.Frame:
        f = ttk.Frame(nb, padding=12)
        ttk.Label(f, wraplength=620, justify="left", text=(
            "Đổi ngôn ngữ theo ô đang nhập trong cùng một cửa sổ. Ví dụ soạn thư Thunderbird: "
            "ô To, Cc, Subject dùng English để gõ địa chỉ email; phần nội dung dùng Tiếng Việt.")
        ).pack(anchor="w", pady=(0, 8))

        g = self._group(f, "Ứng dụng theo dõi ô nhập")
        frame = ttk.Frame(g)
        frame.pack(fill="x")
        t = ttk.Treeview(frame, columns=("app", "single", "multi"), show="headings", height=5)
        t.heading("app", text="Ứng dụng")
        t.heading("single", text="Ô một dòng (To, Subject…)")
        t.heading("multi", text="Vùng soạn thảo (nội dung)")
        t.column("app", width=170)
        t.column("single", width=200)
        t.column("multi", width=200)
        t.pack(fill="x")
        self.fields_tree = t

        row = ttk.Frame(g)
        row.pack(fill="x", pady=(6, 0))
        self.field_app = tk.StringVar(master=self.win)
        self.field_single = tk.StringVar(master=self.win, value=MODE_LABELS["en"])
        self.field_multi = tk.StringVar(master=self.win, value=MODE_LABELS["vi"])
        ttk.Entry(row, textvariable=self.field_app, width=18).pack(side="left")
        ttk.Combobox(row, textvariable=self.field_single, values=self.FIELD_CHOICES,
                     state="readonly", width=12).pack(side="left", padx=4)
        ttk.Combobox(row, textvariable=self.field_multi, values=self.FIELD_CHOICES,
                     state="readonly", width=12).pack(side="left", padx=4)
        ttk.Button(row, text="Thêm / Sửa", command=self._add_field_app).pack(side="left", padx=4)
        ttk.Button(row, text="Xoá", command=self._remove_field_apps).pack(side="left")
        t.bind("<<TreeviewSelect>>", self._field_selected)

        g = self._group(f, "Ghi nhớ từng ô")
        ttk.Label(g, wraplength=620, justify="left", foreground="#57606a", text=(
            "Khi đang ở một ô mà bạn đổi ngôn ngữ bằng phím tắt, bộ gõ nhớ riêng cho ô đó "
            "(vd muốn Subject gõ tiếng Việt). Lần đầu mở ứng dụng, hãy bấm vào ô một lần "
            "để bộ gõ bắt đầu nhận diện.")).pack(anchor="w")
        row = ttk.Frame(g)
        row.pack(fill="x", pady=(6, 0))
        self.field_mem_label = ttk.Label(row)
        self.field_mem_label.pack(side="left")
        ttk.Button(row, text="Quên các ô đã nhớ", command=self._forget_fields).pack(side="right")
        return f

    @staticmethod
    def _choice_to_mode(label: str) -> str:
        return LABEL_MODES.get(label, "")

    @staticmethod
    def _mode_to_choice(mode: str) -> str:
        return MODE_LABELS.get(mode, "Giữ nguyên")

    def _fill_fields(self) -> None:
        t = self.fields_tree
        t.delete(*t.get_children())
        for app, rule in sorted(self.work.get("field_apps", {}).items()):
            t.insert("", "end", iid=app, values=(app, self._mode_to_choice(rule.get("single", "")),
                                                  self._mode_to_choice(rule.get("multi", ""))))
        n = sum(len(m) for m in self.field_memory.values())
        self.field_mem_label.configure(text=f"Đang nhớ riêng {n} ô." if n else "Chưa nhớ riêng ô nào.")

    def _field_selected(self, _event=None) -> None:
        sel = self.fields_tree.selection()
        if not sel:
            return
        rule = self.work.get("field_apps", {}).get(sel[0], {})
        self.field_app.set(sel[0])
        self.field_single.set(self._mode_to_choice(rule.get("single", "")))
        self.field_multi.set(self._mode_to_choice(rule.get("multi", "")))

    def _add_field_app(self) -> None:
        app = normalize_app(self.field_app.get())
        if not app:
            return
        self.work.setdefault("field_apps", {})[app] = {
            "single": self._choice_to_mode(self.field_single.get()),
            "multi": self._choice_to_mode(self.field_multi.get()),
        }
        self.field_app.set("")
        self._fill_fields()

    def _remove_field_apps(self) -> None:
        for iid in self.fields_tree.selection():
            self.work.get("field_apps", {}).pop(iid, None)
            self.field_memory.pop(iid, None)
        self._fill_fields()

    def _forget_fields(self) -> None:
        self.field_memory.clear()
        self._fill_fields()

    def _fill_tree(self, tree: ttk.Treeview, data: dict[str, str]) -> None:
        tree.delete(*tree.get_children())
        for app in sorted(data):
            tree.insert("", "end", iid=app, values=(app, MODE_LABELS.get(data[app], data[app])))

    def _add_rule(self) -> None:
        app = normalize_app(self.rule_app.get())
        if not app:
            return
        self.work.setdefault("app_rules", {})[app] = LABEL_MODES[self.rule_mode.get()]
        self.rule_app.set("")
        self._fill_tree(self.rules_tree, self.work["app_rules"])

    def _remove_rules(self) -> None:
        for iid in self.rules_tree.selection():
            self.work.get("app_rules", {}).pop(iid, None)
        self._fill_tree(self.rules_tree, self.work.get("app_rules", {}))

    def _forget_selected(self) -> None:
        for iid in self.mem_tree.selection():
            self.memory.pop(iid, None)
        self._fill_tree(self.mem_tree, self.memory)

    def _forget_all(self) -> None:
        self.memory.clear()
        self._fill_tree(self.mem_tree, self.memory)

    def _memory_to_rule(self) -> None:
        rules = self.work.setdefault("app_rules", {})
        for iid in self.mem_tree.selection():
            rules[iid] = self.memory.pop(iid)
        self._fill_tree(self.rules_tree, rules)
        self._fill_tree(self.mem_tree, self.memory)

    # ------------------------------------------------------------ nạp / lưu
    def load_values(self, cfg: dict) -> None:
        self._var("start").set(START_LAST if cfg.get("remember_mode")
                               else MODE_LABELS.get(cfg.get("start_mode"), MODE_LABELS["vi"]))
        for key in ("show_settings_on_start", "show_osd", "osd_on_focus", "w_as_u",
                    "vi_auto_restore", "zh_fullwidth_punct"):
            self._var(key, tk.BooleanVar).set(bool(cfg.get(key)))
        self._var("remember_per").set(cfg.get("remember_per", "app"))
        self._var("tone_style").set(cfg.get("tone_style", "old"))
        self._var("zh_script").set("trad" if cfg.get("zh_traditional") else "simp")
        self._var("zh_page_size", tk.IntVar).set(int(cfg.get("zh_page_size", 7)))
        self._var("zh_font_size", tk.IntVar).set(int(cfg.get("zh_font_size", 14)))
        for name in self.hk_vars:
            self._set_hotkey(name, cfg["hotkeys"].get(name, ""))
        self._fill_tree(self.rules_tree, cfg.get("app_rules", {}))
        self._fill_tree(self.mem_tree, self.memory)
        self._fill_fields()

    def collect(self) -> dict:
        cfg = self.work
        start = self._var("start").get()
        cfg["remember_mode"] = start == START_LAST
        if start != START_LAST:
            cfg["start_mode"] = LABEL_MODES[start]
        for key in ("show_settings_on_start", "show_osd", "osd_on_focus", "w_as_u",
                    "vi_auto_restore", "zh_fullwidth_punct"):
            cfg[key] = bool(self._var(key, tk.BooleanVar).get())
        cfg["remember_per"] = self._var("remember_per").get()
        cfg["tone_style"] = self._var("tone_style").get()
        cfg["zh_traditional"] = self._var("zh_script").get() == "trad"
        cfg["zh_page_size"] = int(self._var("zh_page_size", tk.IntVar).get())
        cfg["zh_font_size"] = int(self._var("zh_font_size", tk.IntVar).get())
        return cfg

    def reset_defaults(self) -> None:
        if not messagebox.askyesno("Mặc định", "Đưa mọi tuỳ chọn và phím tắt về mặc định?\n"
                                   "(Danh sách ứng dụng không bị xoá.)", parent=self.win):
            return
        self._stop_capture()
        rules = self.work.get("app_rules", {})
        self.work = copy.deepcopy(config.DEFAULTS)
        self.work["app_rules"] = rules  # danh sách ứng dụng cố định giữ nguyên
        self.work["last_mode"] = self.host.cfg.get("last_mode", "vi")
        self.load_values(self.work)

    def apply(self) -> bool:
        self._stop_capture()
        dup = self._duplicates()
        if dup:
            messagebox.showwarning("Trùng phím tắt", "\n".join(dup), parent=self.win)
            return False
        cfg = self.collect()
        cfg["last_mode"] = self.host.cfg.get("last_mode", cfg.get("last_mode"))
        self.host.apply_settings(copy.deepcopy(cfg), dict(self.memory), bool(self.autostart.get()),
                                 copy.deepcopy(self.field_memory))
        return True

    def ok(self) -> None:
        if self.apply():
            self.close()
