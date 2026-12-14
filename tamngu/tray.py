"""Biểu tượng ở khay hệ thống (góc phải thanh taskbar)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pystray
from PIL import Image, ImageDraw, ImageFont

if TYPE_CHECKING:
    from .app import App

COLORS = {"en": "#57606a", "vi": "#cf222e", "zh": "#1a7f37"}


def _font(text: str, size: int):
    names = ["msyhbd.ttc", "msyh.ttc", "simhei.ttf"] if not text.isascii() else ["segoeuib.ttf", "arialbd.ttf"]
    for n in names:
        try:
            return ImageFont.truetype(n, size)
        except OSError:
            continue
    return ImageFont.load_default()


def make_icon(mode: str, traditional: bool) -> Image.Image:
    text = {"en": "EN", "vi": "VI", "zh": "繁" if traditional else "中"}[mode]
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, 63, 63), radius=14, fill=COLORS[mode])
    font = _font(text, 34 if text.isascii() else 44)
    box = d.textbbox((0, 0), text, font=font)
    w, h = box[2] - box[0], box[3] - box[1]
    d.text(((64 - w) / 2 - box[0], (64 - h) / 2 - box[1]), text, font=font, fill="white")
    return img


class Tray:
    def __init__(self, app: "App") -> None:
        self.app = app
        ctl = app.controller
        cfg = app.cfg

        def mode_item(label: str, mode: str) -> pystray.MenuItem:
            return pystray.MenuItem(label, lambda: ctl.set_mode(mode),
                                    checked=lambda _: ctl.mode == mode, radio=True)

        def memory_item(label: str, scope: str) -> pystray.MenuItem:
            def choose() -> None:
                cfg["remember_per"] = scope
                ctl.apply_config()
                app.save_config()

            return pystray.MenuItem(label, choose, radio=True,
                                    checked=lambda _: cfg.get("remember_per", "app") == scope)

        menu = pystray.Menu(
            pystray.MenuItem("Đổi chế độ", lambda: ctl.cycle_mode(), default=True, visible=False),
            pystray.MenuItem("Bảng điều khiển…", lambda: app.post(app.open_settings)),
            pystray.Menu.SEPARATOR,
            mode_item("English", "en"),
            mode_item("Tiếng Việt (Telex)", "vi"),
            mode_item("中文 Pinyin", "zh"),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Giản thể 简体", lambda: ctl.set_traditional(False),
                             checked=lambda _: not cfg.get("zh_traditional"), radio=True),
            pystray.MenuItem("Phồn thể 繁體", lambda: ctl.set_traditional(True),
                             checked=lambda _: bool(cfg.get("zh_traditional")), radio=True),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Ghi nhớ ngôn ngữ", pystray.Menu(
                memory_item("Theo từng ứng dụng", "app"),
                memory_item("Theo từng cửa sổ", "window"),
                memory_item("Tắt (dùng chung một chế độ)", "off"),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Quên tất cả đã ghi nhớ", lambda: ctl.forget_all()),
            )),
            pystray.MenuItem("Đặt dấu kiểu mới (hoà, thuý)", self._toggle_tone,
                             checked=lambda _: cfg.get("tone_style") == "new"),
            pystray.MenuItem("Khởi động cùng Windows", self._toggle_autostart,
                             checked=lambda _: app.autostart_enabled()),
            pystray.MenuItem("Mở file cấu hình (nâng cao)", lambda: app.open_config()),
            pystray.MenuItem("Tải lại cấu hình", lambda: app.reload_config()),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Thoát", lambda: app.quit()),
        )
        self.icon = pystray.Icon("TamNgu", make_icon(ctl.mode, bool(cfg.get("zh_traditional"))),
                                 self._title(), menu)

    def _title(self) -> str:
        from .controller import MODE_NAMES

        return f"Tam Ngữ IME – {MODE_NAMES[self.app.controller.mode]}"

    def _toggle_tone(self) -> None:
        cfg = self.app.cfg
        cfg["tone_style"] = "old" if cfg.get("tone_style") == "new" else "new"
        self.app.controller.apply_config()
        self.app.save_config()

    def _toggle_autostart(self) -> None:
        self.app.set_autostart(not self.app.autostart_enabled())
        self.icon.update_menu()

    def refresh(self) -> None:
        self.icon.icon = make_icon(self.app.controller.mode, bool(self.app.cfg.get("zh_traditional")))
        self.icon.title = self._title()
        self.icon.update_menu()

    def start(self) -> None:
        self.icon.run_detached()

    def stop(self) -> None:
        self.icon.stop()
