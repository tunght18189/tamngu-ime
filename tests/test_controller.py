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
