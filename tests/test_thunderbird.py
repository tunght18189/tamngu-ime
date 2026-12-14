"""Kiểm tra với Thunderbird thật: mở cửa sổ soạn thư, đi qua các ô bằng Tab,
xem bộ gõ nhận ra ô nào và đổi ngôn ngữ đúng không.

Chỉ chạy trên Windows có cài Thunderbird (CI cài bằng Chocolatey).
"""
import copy
import ctypes
import os
import subprocess
import sys
import time

import pytest

TB_PATHS = [
    os.environ.get("TAMNGU_THUNDERBIRD", ""),
    r"C:\Program Files\Mozilla Thunderbird\thunderbird.exe",
    r"C:\Program Files (x86)\Mozilla Thunderbird\thunderbird.exe",
]
TB = next((p for p in TB_PATHS if p and os.path.exists(p)), None)
pytestmark = pytest.mark.skipif(sys.platform != "win32" or not TB, reason="cần Windows + Thunderbird")

PREFS = """
user_pref("mail.accountmanager.accounts", "account1,account2");
user_pref("mail.accountmanager.defaultaccount", "account1");
user_pref("mail.accountmanager.localfoldersserver", "server2");
user_pref("mail.account.account1.identities", "id1");
user_pref("mail.account.account1.server", "server1");
user_pref("mail.account.account2.server", "server2");
user_pref("mail.identity.id1.fullName", "Test");
user_pref("mail.identity.id1.useremail", "test@example.com");
user_pref("mail.identity.id1.valid", true);
user_pref("mail.server.server1.type", "none");
user_pref("mail.server.server1.hostname", "Local Folders 1");
user_pref("mail.server.server1.userName", "nobody");
user_pref("mail.server.server1.name", "Test");
user_pref("mail.server.server2.type", "none");
user_pref("mail.server.server2.hostname", "Local Folders");
user_pref("mail.server.server2.userName", "nobody");
user_pref("mail.provider.suppress_dialog_on_startup", true);
user_pref("mail.shell.checkDefaultClient", false);
user_pref("mail.spotlight.firstRunDone", true);
user_pref("mail.winsearch.firstRunDone", true);
user_pref("mailnews.start_page.enabled", false);
user_pref("mail.accounthub.enabled", false);
user_pref("datareporting.policy.dataSubmissionPolicyBypassNotification", true);
user_pref("toolkit.telemetry.reportingpolicy.firstRun", false);
user_pref("app.update.auto", false);
user_pref("app.update.disabledForTesting", true);
user_pref("browser.dom.window.dump.enabled", false);
user_pref("mail.compose.default_to_paragraph", false);
"""


def _tap(win32, vk, shift=False):
    seq = ([(0x10, 0)] if shift else []) + [(vk, 0), (vk, win32.KEYEVENTF_KEYUP)]
    if shift:
        seq.append((0x10, win32.KEYEVENTF_KEYUP))
    for v, flags in seq:
        inp = win32.INPUT()
        inp.type = win32.INPUT_KEYBOARD
        inp.ki = win32.KEYBDINPUT(v, 0, flags, 0, 0)
        win32.user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(inp))


def _tap_ctrl(win32, vk):
    for v, flags in [(0x11, 0), (vk, 0), (vk, win32.KEYEVENTF_KEYUP), (0x11, win32.KEYEVENTF_KEYUP)]:
        inp = win32.INPUT()
        inp.type = win32.INPUT_KEYBOARD
        inp.ki = win32.KEYBDINPUT(v, 0, flags, 0, 0)
        win32.user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(inp))


def _title(win32, hwnd):
    buf = ctypes.create_unicode_buffer(512)
    win32.user32.GetWindowTextW(hwnd, buf, 512)
    return buf.value


def test_thunderbird_compose(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    from tamngu import config, win32
    from tamngu.controller import Controller

    win32.user32.GetWindowTextW.argtypes = [win32.wintypes.HWND, win32.wintypes.LPWSTR, ctypes.c_int]

    class Fake:
        def replace(self, *a):
            pass

        def suppress_menu(self):
            pass

        def caret_pos(self):
            return None

    cfg = copy.deepcopy(config.DEFAULTS)
    cfg["last_mode"] = "vi"
    ctl = Controller(cfg, Fake())
    seen = []
    modes = []

    def on_field(hwnd, app, role, name):
        seen.append((app, role, name))
        ctl.on_field(hwnd, app, role, name)
        modes.append((role, name, ctl.mode))
        print(f"  ô nhập: app={app} role={role} name={name!r} -> chế độ {ctl.mode}", flush=True)

    hook = win32.InputHook(lambda ev: False, lambda: None, on_focus=ctl.on_focus,
                           on_field=on_field, field_filter=ctl.is_field_app)
    hook.start()

    profile = tmp_path / "tbprofile"
    profile.mkdir()
    (profile / "prefs.js").write_text(PREFS, encoding="utf-8")
    proc = subprocess.Popen([TB, "-no-remote", "-profile", str(profile)])
    try:
        compose = None
        main = None
        end = time.time() + 90
        while time.time() < end:
            fg = win32.user32.GetForegroundWindow()
            t = _title(win32, fg)
            if fg and win32.window_app(fg) == "thunderbird.exe":
                if main is None and "Mozilla Thunderbird" in t and not t.startswith("Home"):
                    main = fg
                    print("  cửa sổ chính:", repr(t), flush=True)
                    time.sleep(3)
                    _tap_ctrl(win32, ord("N"))  # Thư mới
                    print("  đã bấm Ctrl+N", flush=True)
                elif main is not None and fg != main:
                    print("  cửa sổ mới:", repr(t), flush=True)
                    compose = fg
                    break
            time.sleep(1)
        if not compose:
            pytest.skip("Không mở được cửa sổ soạn thư của Thunderbird trên máy CI")
        time.sleep(4)
        for i in range(12):
            _tap(win32, 0x09)  # Tab
            time.sleep(0.7)
        for i in range(6):
            _tap(win32, 0x09, shift=True)
            time.sleep(0.7)
        time.sleep(1)
    finally:
        hook.stop()
        proc.kill()

    print("Tổng hợp các ô:", sorted(set((r, n) for _, r, n in seen)), flush=True)
    roles = {r for _, r, _ in seen}
    assert seen, "Không nhận được sự kiện ô nhập nào từ Thunderbird"
    assert "document" in roles, f"Không thấy vùng soạn nội dung: {roles}"
    assert roles & {"text", "combobox"}, f"Không thấy ô To/Subject: {roles}"
    for role, name, mode in modes:
        if role == "document":
            assert mode == "vi"
        if role in ("text", "combobox"):
            assert mode == "en"
