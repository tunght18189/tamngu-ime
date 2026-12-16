"""Khởi động bộ gõ: nối hook bàn phím, bộ điều khiển, giao diện và khay hệ thống."""

from __future__ import annotations

import gc
import logging
import os
import sys
import threading

from . import config, win32
from .controller import Controller
from .pinyin import PinyinDict, default_dict_path
from .tray import Tray
from .ui import UI

log = logging.getLogger("tamngu")

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "TamNguIME"


class App:
    def __init__(self) -> None:
        self.cfg = config.load()
        self.ui = UI(font_size=int(self.cfg.get("zh_font_size", 14)))
        self.sender = win32.Sender()
        self.controller = Controller(
            self.cfg,
            self.sender,
            on_candidates=lambda st: self.ui.post(lambda: self.ui.cands.update(st)),
            on_mode=self._on_mode,
            user_freq_path=os.path.join(config.app_dir(), "user_freq.json"),
            app_modes=config.load_memory(),
            on_memory_changed=lambda: self.ui.post(self._save_memory),
            field_modes=config.load_field_memory(),
        )
        self.controller.on_open_settings = lambda: self.post(self.open_settings)
        self.hook = win32.InputHook(self.controller.handle_key, self.controller.reset,
                                    on_focus=self.controller.on_focus,
                                    on_key_up=self.controller.handle_key_up,
                                    on_field=self.controller.on_field,
                                    field_filter=self.controller.is_field_app)
        self.tray = Tray(self)
        self._settings = None

    # -------------------------------------------------- vòng đời
    def run(self) -> None:
        threading.Thread(target=self._load_dict, name="load-dict", daemon=True).start()
        self.hook.start()
        self.tray.start()
        log.info("Đã khởi động, chế độ %s", self.controller.mode)
        if self.cfg.get("show_settings_on_start"):
            self.post(self.open_settings)
        self.ui.run()
        # sau khi giao diện đóng
        self.hook.stop()
        self.tray.stop()
        self.save_config()
        self._save_memory()

    def quit(self) -> None:
        self.ui.quit()

    def _load_dict(self) -> None:
        try:
            d = PinyinDict(default_dict_path())
            self.controller.set_dictionary(d)
            log.info("Đã nạp từ điển pinyin: %d mục", len(d.keys))
        except Exception:
            log.exception("Không nạp được từ điển pinyin")
        freeze_memory()

    def _save_memory(self) -> None:
        with self.controller.lock:
            modes = dict(self.controller.app_modes)
            fields = {a: dict(m) for a, m in self.controller.field_modes.items() if m}
        config.save_memory(modes)
        config.save_field_memory(fields)

    def _on_mode(self, mode: str, traditional: bool, source: str = "user") -> None:
        # Gọi từ luồng hook: đẩy việc chậm sang luồng giao diện để bàn phím không bị trễ
        def work() -> None:
            self.save_config()
            try:
                self.tray.refresh()
            except Exception:
                log.exception("Không cập nhật được biểu tượng khay")
            show = self.cfg.get("show_osd", True)
            if source == "focus":
                show = show and self.cfg.get("osd_on_focus", True)
            if show:
                self.ui.toast.flash(mode, traditional)

        self.ui.post(work)

    # -------------------------------------------------- bảng điều khiển
    def post(self, fn) -> None:
        """Chạy `fn` trên luồng giao diện."""
        self.ui.post(fn)

    def open_settings(self) -> None:
        from .settings import SettingsWindow

        if self._settings is not None and self._settings.alive:
            self._settings.show()
            return
        self._settings = SettingsWindow(self.ui.root, self)

    def apply_settings(self, cfg: dict, app_modes: dict[str, str], autostart: bool,
                       field_modes: dict[str, dict[str, str]] | None = None) -> None:
        with self.controller.lock:
            cfg["last_mode"] = self.cfg.get("last_mode", cfg.get("last_mode"))
            self.cfg.clear()
            self.cfg.update(cfg)
            self.controller.app_modes.clear()
            self.controller.app_modes.update(app_modes)
            if field_modes is not None:
                self.controller.field_modes.clear()
                self.controller.field_modes.update(field_modes)
            self.controller.apply_config()
        if self.controller.zh:
            self.controller.set_traditional(bool(cfg.get("zh_traditional")))
        self.ui.cands.set_font(int(cfg.get("zh_font_size", 14)))
        self.save_config()
        self._save_memory()
        try:
            if autostart != self.autostart_enabled():
                self.set_autostart(autostart)
        except OSError:
            log.exception("Không đổi được tuỳ chọn khởi động cùng Windows")
        self.tray.refresh()

    # -------------------------------------------------- cấu hình
    def save_config(self) -> None:
        config.save(self.cfg)

    def open_config(self) -> None:
        self.save_config()
        os.startfile(config.config_path())  # type: ignore[attr-defined]

    def reload_config(self) -> None:
        new = config.load()
        self.cfg.clear()
        self.cfg.update(new)
        self.controller.apply_config()
        self.tray.refresh()

    # -------------------------------------------------- khởi động cùng Windows
    @staticmethod
    def _command() -> str:
        if getattr(sys, "frozen", False):
            return f'"{sys.executable}"'
        pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        main = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "main.py"))
        return f'"{pyw}" "{main}"'

    def autostart_enabled(self) -> bool:
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
                winreg.QueryValueEx(k, RUN_NAME)
                return True
        except OSError:
            return False

    def set_autostart(self, enable: bool) -> None:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            if enable:
                winreg.SetValueEx(k, RUN_NAME, 0, winreg.REG_SZ, self._command())
            else:
                try:
                    winreg.DeleteValue(k, RUN_NAME)
                except OSError:
                    pass


def freeze_memory() -> None:
    """Từ điển có hàng trăm nghìn đối tượng sống suốt chương trình. Nếu để bộ dọn rác
    của Python quét chúng, mỗi lần quét làm treo mọi luồng vài chục mili giây – đủ để
    phím bị trễ hoặc Windows bỏ qua bộ gõ. gc.freeze() loại chúng khỏi các lần quét."""
    gc.collect()
    gc.freeze()


def main() -> None:
    if sys.platform != "win32":
        print("Tam Ngữ IME chỉ chạy trên Windows.")
        sys.exit(1)
    os.makedirs(config.app_dir(), exist_ok=True)
    logging.basicConfig(
        filename=os.path.join(config.app_dir(), "tamngu.log"),
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        encoding="utf-8",
    )
    if not win32.single_instance():
        win32.message_box("Tam Ngữ IME đang chạy rồi (xem biểu tượng ở khay hệ thống).")
        return
    win32.set_dpi_aware()
    win32.boost_process_priority()
    # luồng xử lý phím được nhận GIL nhanh hơn (mặc định chờ tới 5 ms)
    sys.setswitchinterval(0.001)
    app = App()
    freeze_memory()
    app.run()
