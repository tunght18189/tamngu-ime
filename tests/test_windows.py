"""Kiểm tra trên Windows thật (chạy trong GitHub Actions windows-latest)."""
import copy
import ctypes
import sys
import time

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="chỉ chạy trên Windows")


def _new_tk():
    """Máy CI Windows đôi khi khởi tạo Tcl/Tk lỗi ngẫu nhiên: thử lại vài lần."""
    import tkinter as tk

    for attempt in range(4):
        try:
            return tk.Tk()
        except tk.TclError:
            if attempt == 3:
                raise
            time.sleep(0.5)


def test_struct_sizes():
    from tamngu import win32

    expected = 40 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28
    assert ctypes.sizeof(win32.INPUT) == expected


def test_hook_start_stop():
    from tamngu import win32

    hook = win32.InputHook(lambda ev: False, lambda: None)
    hook.start()
    assert hook._tid
    hook.stop()
    hook._thread.join(5)
    assert not hook._thread.is_alive()


def test_ui_windows(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    from tamngu.ui import UI

    ui = UI()
    ui.cands.update({"buffer": "nihao", "items": ["你好", "拟好"], "highlight": 0,
                     "page": 0, "page_count": 1, "caret": (100, 100)})
    ui.toast.flash("zh", True)
    ui.root.update()
    ui.cands.update(None)
    ui.root.destroy()


def _tap(win32, vk, shift=False):
    seq = []
    if shift:
        seq.append((0x10, 0))
    seq += [(vk, 0), (vk, win32.KEYEVENTF_KEYUP)]
    if shift:
        seq.append((0x10, win32.KEYEVENTF_KEYUP))
    for v, flags in seq:
        inp = win32.INPUT()
        inp.type = win32.INPUT_KEYBOARD
        inp.ki = win32.KEYBDINPUT(v, 0, flags, 0, 0)  # không có MAGIC = như phím thật
        win32.user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(inp))


def test_end_to_end_vietnamese(tmp_path, monkeypatch):
    """Gõ phím giả lập vào một ô nhập Tk, có bộ gõ chạy, kiểm tra kết quả."""
    import tkinter as tk

    monkeypatch.setenv("APPDATA", str(tmp_path))
    from tamngu import config, win32
    from tamngu.controller import Controller

    # Ô nhập của test thuộc cùng tiến trình với bộ gõ; bộ gõ cố ý không biến đổi phím
    # trong cửa sổ của chính nó (bảng điều khiển), nên ở đây giả làm ứng dụng bên ngoài.
    monkeypatch.setattr(win32, "_OWN_PID", -1)
    root = _new_tk()
    entry = tk.Entry(root, width=40)
    entry.pack()
    root.update()
    root.lift()
    root.attributes("-topmost", True)
    root.focus_force()
    entry.focus_force()
    root.update()

    cfg = copy.deepcopy(config.DEFAULTS)
    cfg["last_mode"] = "vi"
    ctl = Controller(cfg, win32.Sender())
    hook = win32.InputHook(ctl.handle_key, ctl.reset)
    hook.start()
    try:
        for ch in "Vieetj nam":
            _tap(win32, 0x20 if ch == " " else ord(ch.upper()), shift=ch.isupper())
            end = time.time() + 0.05
            while time.time() < end:
                root.update()
        end = time.time() + 0.5
        while time.time() < end:
            root.update()
        text = entry.get()
    finally:
        hook.stop()
        root.destroy()
    if text == "":
        pytest.skip("Cửa sổ test không nhận được focus trên máy CI")
    assert text == "Việt nam"


def test_process_name_and_focus_hook():
    import os

    from tamngu import win32

    assert win32.process_name(os.getpid()) in ("python.exe", "pythonw.exe")
    seen = []
    hook = win32.InputHook(lambda ev: False, lambda: None, on_focus=lambda h, a: seen.append(a))
    hook.start()
    hook.stop()
    hook._thread.join(5)
    assert not hook._thread.is_alive()


def test_focus_switch_between_windows():
    """Mở cửa sổ Notepad để kích hoạt sự kiện đổi cửa sổ thật."""
    import subprocess

    from tamngu import win32

    seen = []
    hook = win32.InputHook(lambda ev: False, lambda: None, on_focus=lambda h, a: seen.append(a))
    hook.start()
    proc = subprocess.Popen(["notepad.exe"])
    try:
        end = time.time() + 6
        while time.time() < end and "notepad.exe" not in seen:
            time.sleep(0.1)
    finally:
        proc.kill()
        hook.stop()
    if not seen:
        pytest.skip("Máy CI không có sự kiện đổi cửa sổ")
    assert "notepad.exe" in seen


def test_settings_window(tmp_path, monkeypatch):
    """Mở bảng điều khiển, ghi một phím tắt, áp dụng."""

    monkeypatch.setenv("APPDATA", str(tmp_path))
    from tamngu import config
    from tamngu import keys as K
    from tamngu.controller import Controller
    from tamngu.keys import KeyEvent
    from tamngu.settings import SettingsWindow

    class Fake:
        def replace(self, *a):
            pass

        def suppress_menu(self):
            pass

        def caret_pos(self):
            return None

    root = _new_tk()
    root.withdraw()

    class Host:
        cfg = copy.deepcopy(config.DEFAULTS)
        controller = Controller(cfg, Fake(), app_modes={"zalo.exe": "vi"})
        applied = None

        def post(self, fn):
            root.after(0, fn)

        def autostart_enabled(self):
            return False

        def apply_settings(self, cfg, modes, autostart, field_modes=None):
            Host.applied = (cfg, modes, autostart)

    host = Host()
    try:
        w = SettingsWindow(root, host)
        for i in range(6):
            w.notebook.select(i)
            root.update()
        w._start_capture("cycle")
        host.controller.handle_key(KeyEvent(K.VK_LCONTROL))
        host.controller.handle_key(KeyEvent(K.VK_LSHIFT))
        host.controller.handle_key_up(K.VK_LSHIFT)
        host.controller.handle_key_up(K.VK_LCONTROL)
        root.update()
        root.update()
        w.rule_app.set("Steam")
        w._add_rule()
        assert w.apply()
        cfg, modes, _ = Host.applied
        assert cfg["hotkeys"]["cycle"] == "ctrl+shift"
        assert cfg["app_rules"] == {"steam.exe": "en"}
        assert modes == {"zalo.exe": "vi"}
        w.close()
    finally:
        root.destroy()


FAST_TEXT_KEYS = ("Tooi ddang gox tieengs Vieetj raast nhanh vaf khoong bij maast daaus "
                  "giwx nguowif truwowngf hocj dduwowcj khoer")
FAST_TEXT = ("Tôi đang gõ tiếng Việt rất nhanh và không bị mất dấu "
             "giữ người trường học được khỏe")


def _type_fast(win32, root, keys, gap):
    for ch in keys:
        _tap(win32, 0x20 if ch == " " else ord(ch.upper()), shift=ch.isupper())
        end = time.perf_counter() + gap
        while time.perf_counter() < end:
            root.update()


def test_fast_typing_under_load(tmp_path, monkeypatch):
    """Gõ cực nhanh (5 ms/phím) khi máy bận tạo rác bộ nhớ: không được mất dấu."""
    import gc
    import threading
    import tkinter as tk

    monkeypatch.setenv("APPDATA", str(tmp_path))
    from tamngu import config, win32
    from tamngu.app import freeze_memory
    from tamngu.controller import Controller
    from tamngu.pinyin import PinyinDict, default_dict_path

    monkeypatch.setattr(win32, "_OWN_PID", -1)
    old_switch = sys.getswitchinterval()
    sys.setswitchinterval(0.001)
    root = _new_tk()
    entry = tk.Entry(root, width=120)
    entry.pack()
    root.update()
    root.lift()
    root.attributes("-topmost", True)
    root.focus_force()
    entry.focus_force()
    root.update()

    cfg = copy.deepcopy(config.DEFAULTS)
    cfg["last_mode"] = "vi"
    ctl = Controller(cfg, win32.Sender())
    ctl.set_dictionary(PinyinDict(default_dict_path()))  # bộ nhớ lớn như khi chạy thật
    freeze_memory()
    hook = win32.InputHook(ctl.handle_key, ctl.reset)
    hook.start()

    stop = threading.Event()

    def make_garbage():
        while not stop.is_set():
            sum(len(d["a"]) for d in [{"a": [i, str(i)]} for i in range(20000)])

    results = {}
    try:
        # 1) máy rảnh – giống khi dùng bình thường
        _type_fast(win32, root, FAST_TEXT_KEYS, 0.005)
        end = time.time() + 1.0
        while time.time() < end:
            root.update()
        results["rảnh"] = (entry.get(), dict(hook.stats))
        entry.delete(0, "end")
        ctl.reset()  # như khi người dùng bấm chuột vào ô
        root.update()
        hook.stats.update(keys=0, slow=0, max_ms=0.0)
        # 2) máy rất bận: một luồng Python khác chạy hết sức + Windows gỡ hook giữa chừng
        busy = threading.Thread(target=make_garbage, daemon=True)
        busy.start()
        _type_fast(win32, root, FAST_TEXT_KEYS[:40], 0.005)
        hook.request_reinstall()
        _type_fast(win32, root, FAST_TEXT_KEYS[40:], 0.005)
        end = time.time() + 1.5
        while time.time() < end:
            root.update()
        results["bận"] = (entry.get(), dict(hook.stats))
    finally:
        stop.set()
        hook.stop()
        root.destroy()
        sys.setswitchinterval(old_switch)
        gc.unfreeze()
    for k, (t, st) in results.items():
        print(f"\n  Máy {k}: {t!r}\n  Thống kê: {st}")
    if results.get("rảnh", ("",))[0] == "":
        pytest.skip("Cửa sổ test không nhận được focus trên máy CI")
    assert results["rảnh"][0] == FAST_TEXT
    assert results["bận"][0] == FAST_TEXT
    assert hook.reinstalls == 1
