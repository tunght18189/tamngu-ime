"""Mô phỏng một ô soạn thảo để kiểm tra Controller mà không cần Windows."""
import copy

import pytest

from tamngu import config
from tamngu import keys as K
from tamngu.controller import Controller
from tamngu.keys import KeyEvent
from tamngu.pinyin import PinyinDict, default_dict_path


class FakeApp:
    def __init__(self):
        self.text = ""
        self.menu_suppressed = 0

    # --- Sender
    def replace(self, backspaces, text):
        if backspaces:
            self.text = self.text[:-backspaces]
        self.text += text

    def suppress_menu(self):
        self.menu_suppressed += 1

    def caret_pos(self):
        return (100, 100)

    # --- phím đi qua tới ứng dụng
    def receive(self, ev: KeyEvent):
        if ev.is_letter and ev.plain:
            self.text += ev.letter
        elif ev.vk == K.VK_SPACE:
            self.text += " "
        elif ev.vk == K.VK_BACK:
            self.text = self.text[:-1]
        elif 0x30 <= ev.vk <= 0x39:
            self.text += chr(ev.vk)


@pytest.fixture(scope="module")
def dic():
    return PinyinDict(default_dict_path())


def make(mode="vi", dic=None, **over):
    cfg = copy.deepcopy(config.DEFAULTS)
    cfg.update(over)
    cfg["last_mode"] = mode
    app = FakeApp()
    ctl = Controller(cfg, app)
    if dic:
        ctl.set_dictionary(dic)
    return ctl, app


def press(ctl, app, ev):
    if not ctl.handle_key(ev):
        app.receive(ev)


def type_text(ctl, app, s):
    for ch in s:
        if ch == " ":
            ev = KeyEvent(K.VK_SPACE)
        elif ch == "\b":
            ev = KeyEvent(K.VK_BACK)
        elif ch.isdigit():
            ev = KeyEvent(ord(ch))
        else:
            ev = KeyEvent(ord(ch.upper()), shift=ch.isupper())
        press(ctl, app, ev)


def test_vietnamese_sentence():
    ctl, app = make("vi")
    type_text(ctl, app, "Tooi yeeu tieengs Vieetj Nam")
    assert app.text == "Tôi yêu tiếng Việt Nam"


def test_vietnamese_backspace():
    ctl, app = make("vi")
    type_text(ctl, app, "tieesng\bg")
    assert app.text == "tiếng"
    type_text(ctl, app, "\b\bng")
    assert app.text == "tiếng"
    ctl2, app2 = make("vi")
    type_text(ctl2, app2, "vieet\bj")
    assert app2.text == "việ"


def test_vietnamese_english_word():
    ctl, app = make("vi")
    type_text(ctl, app, "class windows")
    assert app.text == "class windows"


def test_english_mode():
    ctl, app = make("en")
    type_text(ctl, app, "Vieetj")
    assert app.text == "Vieetj"


def test_hotkey_cycle():
    ctl, app = make("en")
    sp = KeyEvent(K.VK_SPACE, ctrl=True, shift=True)
    assert ctl.handle_key(sp) and ctl.mode == "vi"
    assert ctl.handle_key(sp) and ctl.mode == "zh"
    assert ctl.handle_key(sp) and ctl.mode == "en"


def test_alt_z_toggle():
    ctl, app = make("vi")
    assert ctl.handle_key(KeyEvent(ord("Z"), alt=True))
    assert ctl.mode == "en" and app.menu_suppressed == 1


def test_chinese(dic):
    ctl, app = make("zh", dic)
    type_text(ctl, app, "nihao ")
    assert app.text == "你好"
    type_text(ctl, app, "shijie1")
    assert app.text == "你好世界"


def test_chinese_punct_and_traditional(dic):
    ctl, app = make("zh", dic)
    ctl.set_traditional(True)
    type_text(ctl, app, "zhongguo ")
    press(ctl, app, KeyEvent(K.VK_OEM_PERIOD))
    assert app.text == "中國。"


def test_chinese_enter_commits_raw(dic):
    ctl, app = make("zh", dic)
    type_text(ctl, app, "abc")
    press(ctl, app, KeyEvent(K.VK_RETURN))
    assert app.text == "abc"


# ------------------------------------------------ ghi nhớ theo ứng dụng / cửa sổ

def make_mem(scope="app", start="vi", **over):
    ctl, app = make(start, remember_per=scope, **over)
    events = []
    ctl.on_mode = lambda m, t, src: events.append((m, src))
    saved = []
    ctl.on_memory_changed = lambda: saved.append(dict(ctl.app_modes))
    return ctl, app, events, saved


def test_remember_per_app():
    ctl, app, events, saved = make_mem("app")
    ctl.on_focus(1, "Zalo.exe")
    ctl.set_mode("vi")
    ctl.on_focus(2, "Code.exe")
    ctl.set_mode("en")
    ctl.on_focus(3, "zalo.exe")  # cửa sổ khác của Zalo
    assert ctl.mode == "vi"
    ctl.on_focus(4, "code.exe")
    assert ctl.mode == "en"
    assert ("vi", "focus") in events and ("en", "focus") in events
    assert saved[-1] == {"zalo.exe": "vi", "code.exe": "en"}


def test_unknown_app_keeps_mode():
    ctl, app, events, _ = make_mem("app")
    ctl.on_focus(1, "a.exe")
    ctl.set_mode("zh")
    ctl.on_focus(2, "new.exe")
    assert ctl.mode == "zh"


def test_remember_per_window():
    ctl, app, events, _ = make_mem("window")
    ctl.on_focus(1, "chrome.exe")
    ctl.set_mode("vi")
    ctl.on_focus(2, "chrome.exe")  # cửa sổ Chrome thứ hai: lấy theo ứng dụng
    assert ctl.mode == "vi"
    ctl.set_mode("en")
    ctl.on_focus(1, "chrome.exe")
    assert ctl.mode == "vi"
    ctl.on_focus(2, "chrome.exe")
    assert ctl.mode == "en"
    ctl.on_focus(3, "chrome.exe")  # cửa sổ mới: lấy lần gần nhất của Chrome
    assert ctl.mode == "en"


def test_memory_off():
    ctl, app, events, _ = make_mem("off")
    ctl.on_focus(1, "a.exe")
    ctl.set_mode("en")
    ctl.on_focus(2, "b.exe")
    ctl.set_mode("vi")
    ctl.on_focus(1, "a.exe")
    assert ctl.mode == "vi"


def test_app_rules_fixed():
    ctl, app, events, _ = make_mem("app", app_rules={"Game.exe": "en"})
    ctl.on_focus(1, "game.exe")
    assert ctl.mode == "en"
    ctl.set_mode("vi")  # đổi tạm trong game không bị ghi nhớ
    ctl.on_focus(2, "x.exe")
    ctl.on_focus(1, "game.exe")
    assert ctl.mode == "en"
    assert "game.exe" not in ctl.app_modes


def test_focus_resets_typing():
    ctl, app, events, _ = make_mem("app")
    ctl.on_focus(1, "a.exe")
    type_text(ctl, app, "vieet")
    ctl.on_focus(2, "b.exe")
    type_text(ctl, app, "j")
    assert app.text == "viêtj"  # từ đang gõ dở không bị nối sang cửa sổ mới


def test_loaded_memory():
    cfg = copy.deepcopy(config.DEFAULTS)
    cfg["last_mode"] = "vi"
    ctl = Controller(cfg, FakeApp(), app_modes={"WeChat.exe": "zh", "bad.exe": "xx"})
    assert ctl.app_modes == {"wechat.exe": "zh"}
    ctl.on_focus(9, "wechat.exe")
    assert ctl.mode == "zh"


def test_forget_all():
    ctl, app, events, saved = make_mem("window")
    ctl.on_focus(1, "a.exe")
    ctl.set_mode("en")
    ctl.forget_all()
    assert not ctl.app_modes and not ctl.window_modes and saved[-1] == {}


def test_config_keeps_app_rules(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    cfg = config.load()
    cfg["app_rules"] = {"valorant.exe": "en"}
    config.save(cfg)
    assert config.load()["app_rules"] == {"valorant.exe": "en"}
    config.save_memory({"zalo.exe": "vi"})
    assert config.load_memory() == {"zalo.exe": "vi"}


# ------------------------------------------------ phím tắt kiểu Unikey & ghi phím

def tap_mods(ctl, *vks, between=None):
    for vk in vks:
        ctl.handle_key(KeyEvent(vk))
    if between is not None:
        ctl.handle_key(between)
    for vk in reversed(vks):
        ctl.handle_key_up(vk)


def test_ctrl_shift_toggle():
    ctl, app = make("vi", hotkeys={**config.DEFAULTS["hotkeys"], "toggle_vi_en": "ctrl+shift"})
    tap_mods(ctl, K.VK_LCONTROL, K.VK_LSHIFT)
    assert ctl.mode == "en"
    tap_mods(ctl, K.VK_RSHIFT, K.VK_RCONTROL)  # thứ tự nào cũng được
    assert ctl.mode == "vi"


def test_ctrl_shift_not_fired_with_other_key():
    ctl, app = make("vi", hotkeys={**config.DEFAULTS["hotkeys"], "toggle_vi_en": "ctrl+shift"})
    # Ctrl+Shift+T (mở lại tab) không được đổi chế độ
    tap_mods(ctl, K.VK_LCONTROL, K.VK_LSHIFT, between=KeyEvent(ord("T"), ctrl=True, shift=True))
    assert ctl.mode == "vi"
    # Ctrl+Shift+Space vẫn là phím xoay vòng
    tap_mods(ctl, K.VK_LCONTROL, K.VK_LSHIFT, between=KeyEvent(K.VK_SPACE, ctrl=True, shift=True))
    assert ctl.mode == "zh"


def test_single_modifier_does_nothing():
    ctl, app = make("vi", hotkeys={**config.DEFAULTS["hotkeys"], "toggle_vi_en": "ctrl+shift"})
    tap_mods(ctl, K.VK_LCONTROL)
    tap_mods(ctl, K.VK_LSHIFT)
    assert ctl.mode == "vi"


def test_capture_hotkey():
    ctl, app = make("vi")
    got = []
    ctl.begin_capture(got.append)
    # phím tắt đang có (Alt+Z) bị bắt để ghi, không đổi chế độ
    assert ctl.handle_key(KeyEvent(ord("Z"), alt=True))
    assert got == ["alt+z"] and ctl.mode == "vi"
    ctl.begin_capture(got.append)
    tap_mods(ctl, K.VK_LCONTROL, K.VK_LSHIFT)
    assert got[-1] == "ctrl+shift" and ctl.mode == "vi"
    ctl.begin_capture(got.append)
    ctl.handle_key(KeyEvent(K.VK_ESCAPE))
    assert got[-1] is None
    ctl.begin_capture(got.append)
    ctl.handle_key(KeyEvent(K.VK_BACK))
    assert got[-1] == ""
    ctl.begin_capture(got.append)
    ctl.handle_key(KeyEvent(0x7B, ctrl=True, shift=True))
    assert got[-1] == "ctrl+shift+f12"


def test_own_window_not_transformed():
    ctl, app = make("vi")
    assert not ctl.handle_key(KeyEvent(ord("A"), own_window=True))
    assert not ctl.handle_key(KeyEvent(ord("A"), own_window=True))
    assert not ctl.vi.active


def test_settings_hotkey():
    ctl, app = make("vi", hotkeys={**config.DEFAULTS["hotkeys"], "settings": "ctrl+shift+f12"})
    opened = []
    ctl.on_open_settings = lambda: opened.append(1)
    assert ctl.handle_key(KeyEvent(0x7B, ctrl=True, shift=True))
    assert opened == [1]


def test_auto_restore_off():
    ctl, app = make("vi", vi_auto_restore=False)
    type_text(ctl, app, "class")
    assert app.text != "class"


def test_hotkey_text_roundtrip():
    from tamngu.keys import parse_hotkey

    for t in ["ctrl+shift", "alt+z", "ctrl+shift+space", "ctrl+alt+f5", "win+`", "shift+alt"]:
        assert parse_hotkey(t).to_text() == t
    assert parse_hotkey("ctrl") is None
    assert parse_hotkey("Control + Shift").pretty() == "Ctrl + Shift"


# ------------------------------------------------ ngôn ngữ theo ô nhập liệu (Thunderbird)

TB = "thunderbird.exe"
COMPOSE = 500  # mã cửa sổ soạn thư


def make_tb(start="vi", **over):
    ctl, app, events, saved = make_mem("app", start=start, **over)
    ctl.on_focus(COMPOSE, "Thunderbird.exe")
    return ctl, app, events, saved


def test_thunderbird_compose_fields():
    ctl, app, events, _ = make_tb("vi")
    ctl.on_field(COMPOSE, TB, "combobox", "To")
    assert ctl.mode == "en"
    type_text(ctl, app, "hoangthanhtungs")  # địa chỉ email không bị thành tiếng Việt
    assert app.text == "hoangthanhtungs"
    ctl.on_field(COMPOSE, TB, "text", "Subject")
    assert ctl.mode == "en"
    ctl.on_field(COMPOSE, TB, "document", "Write: (no subject) - Thunderbird")
    assert ctl.mode == "vi"
    app.text = ""
    type_text(ctl, app, "Chaof banj")
    assert app.text == "Chào bạn"
    ctl.on_field(COMPOSE, TB, "text", "Subject")
    assert ctl.mode == "en"


def test_field_learns_manual_change():
    ctl, app, events, saved = make_tb("vi")
    ctl.on_field(COMPOSE, TB, "text", "Subject")
    assert ctl.mode == "en"
    ctl.set_mode("vi")  # người dùng muốn tiêu đề tiếng Việt
    assert saved[-1] is not None and ctl.field_modes[TB] == {"text:Subject": "vi"}
    ctl.on_field(COMPOSE, TB, "document", "x")
    ctl.on_field(COMPOSE, TB, "combobox", "To")
    assert ctl.mode == "en"  # To vẫn English
    ctl.on_field(COMPOSE, TB, "text", "Subject")
    assert ctl.mode == "vi"  # Subject đã nhớ tiếng Việt
    # cửa sổ soạn thư mới vẫn nhớ
    ctl.on_focus(COMPOSE + 1, TB)
    ctl.on_field(COMPOSE + 1, TB, "text", "Subject")
    assert ctl.mode == "vi"


def test_document_ignores_changing_name():
    ctl, app, events, _ = make_tb("en")
    ctl.on_field(COMPOSE, TB, "document", "Write: Hello")
    ctl.set_mode("zh")
    ctl.on_field(COMPOSE, TB, "text", "Subject")
    ctl.on_field(COMPOSE, TB, "document", "Write: Another subject")
    assert ctl.mode == "zh"


def test_other_roles_do_not_switch():
    ctl, app, events, _ = make_tb("vi")
    ctl.on_field(COMPOSE, TB, "pushbutton", "Send")
    assert ctl.mode == "vi"
    ctl.set_mode("en")  # đổi khi đang ở nút bấm: không gắn vào ô nào
    assert TB not in ctl.field_modes


def test_field_resets_typing():
    ctl, app, events, _ = make_tb("vi")
    ctl.on_field(COMPOSE, TB, "document", "x")
    type_text(ctl, app, "vieet")
    ctl.on_field(COMPOSE, TB, "text", "Subject")
    ctl.on_field(COMPOSE, TB, "document", "x")
    type_text(ctl, app, "j")
    assert app.text == "viêtj"


def test_non_field_app_ignored():
    ctl, app, events, _ = make_mem("app", start="vi")
    ctl.on_focus(1, "zalo.exe")
    assert not ctl.is_field_app("zalo.exe")
    ctl.on_field(1, "zalo.exe", "text", "Search")
    assert ctl.mode == "vi"


def test_field_memory_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    config.save_field_memory({TB: {"text:Subject": "vi"}})
    assert config.load_field_memory() == {TB: {"text:Subject": "vi"}}
    cfg = config.load()
    assert cfg["field_apps"][TB] == {"single": "en", "multi": "vi"}
