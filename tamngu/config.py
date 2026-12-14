"""Cấu hình, lưu tại %APPDATA%\\TamNgu\\config.json."""

from __future__ import annotations

import copy
import json
import os

DEFAULTS: dict = {
    # Chế độ khi khởi động: "en", "vi" hoặc "zh"
    "start_mode": "vi",
    # Nhớ chế độ dùng lần cuối (bỏ qua start_mode)
    "remember_mode": True,
    "last_mode": "vi",
    # Kiểu đặt dấu: "old" = hòa, thúy   |   "new" = hoà, thuý
    "tone_style": "old",
    # Gõ "w" đứng riêng thành "ư"
    "w_as_u": True,
    # Tự khôi phục từ không phải tiếng Việt (class, windows...) về đúng phím đã gõ
    "vi_auto_restore": True,
    # Tiếng Trung: dùng chữ phồn thể
    "zh_traditional": False,
    # Tiếng Trung: đổi dấu câu sang dạng Trung Quốc (，。？！)
    "zh_fullwidth_punct": True,
    # Số ứng viên mỗi trang (1-9)
    "zh_page_size": 7,
    # Cỡ chữ cửa sổ chọn chữ Hán
    "zh_font_size": 14,
    # Hiện thông báo nhỏ khi đổi chế độ
    "show_osd": True,
    # Mở bảng điều khiển mỗi khi khởi động bộ gõ
    "show_settings_on_start": False,
    # Ghi nhớ ngôn ngữ dùng lần gần nhất:
    #   "app"    = theo từng ứng dụng (vd: Zalo luôn tiếng Việt, VS Code luôn English)
    #   "window" = theo từng cửa sổ (cửa sổ mới lấy theo ứng dụng của nó)
    #   "off"    = không ghi nhớ, dùng chung một chế độ
    "remember_per": "app",
    # Hiện thông báo khi bộ gõ tự đổi chế độ lúc chuyển cửa sổ
    "osd_on_focus": True,
    # Ứng dụng luôn dùng một chế độ cố định, vd: {"valorant.exe": "en", "wechat.exe": "zh"}
    "app_rules": {},
    # Ngôn ngữ theo từng ô nhập liệu trong ứng dụng:
    #   "single" = ô một dòng (To, Cc, Subject, ô tìm kiếm)
    #   "multi"  = vùng soạn thảo (nội dung thư)
    # Giá trị "en" / "vi" / "zh", hoặc "" để giữ nguyên. Đổi tay trong một ô thì bộ gõ nhớ riêng ô đó.
    "field_apps": {
        "thunderbird.exe": {"single": "en", "multi": "vi"},
    },
    # Phím tắt: tổ hợp ctrl / shift / alt / win + một phím, vd "ctrl+shift+space".
    # Có thể chỉ dùng phím bổ trợ (ít nhất 2), vd "ctrl+shift" kiểu Unikey: nhấn rồi thả.
    # Tên phím: a-z, 0-9, space, f1-f12, `, tab, ...  Để "" nếu không dùng.
    "hotkeys": {
        "cycle": "ctrl+shift+space",  # xoay vòng EN -> VI -> ZH
        "english": "",
        "vietnamese": "",
        "chinese": "",
        "toggle_vi_en": "alt+z",  # bật/tắt nhanh tiếng Việt
        "toggle_traditional": "ctrl+shift+f",  # giản thể <-> phồn thể
        "settings": "",  # mở bảng điều khiển
    },
}


def app_dir() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, "TamNgu")


def config_path() -> str:
    return os.path.join(app_dir(), "config.json")


FREE_FORM = {"app_rules", "field_apps"}  # khoá do người dùng tự đặt tên, giữ nguyên toàn bộ


def _merge(dst: dict, src: dict) -> dict:
    for k, v in src.items():
        if k in FREE_FORM and isinstance(v, dict):
            dst[k] = dict(v)
        elif k in dst and isinstance(dst[k], dict) and isinstance(v, dict):
            _merge(dst[k], v)
        elif k in dst:
            dst[k] = v
    return dst


def load() -> dict:
    cfg = copy.deepcopy(DEFAULTS)
    path = config_path()
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                _merge(cfg, json.load(f))
        except (OSError, ValueError):
            pass
    save(cfg)
    return cfg


def save(cfg: dict) -> None:
    try:
        os.makedirs(app_dir(), exist_ok=True)
        tmp = config_path() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
        os.replace(tmp, config_path())
    except OSError:
        pass


def memory_path() -> str:
    return os.path.join(app_dir(), "app_modes.json")


def load_memory() -> dict[str, str]:
    try:
        with open(memory_path(), encoding="utf-8") as f:
            data = json.load(f)
        return {str(k): str(v) for k, v in data.items()} if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_memory(modes: dict[str, str]) -> None:
    try:
        os.makedirs(app_dir(), exist_ok=True)
        tmp = memory_path() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(dict(sorted(modes.items())), f, ensure_ascii=False, indent=2)
        os.replace(tmp, memory_path())
    except OSError:
        pass


def field_memory_path() -> str:
    return os.path.join(app_dir(), "field_modes.json")


def load_field_memory() -> dict[str, dict[str, str]]:
    try:
        with open(field_memory_path(), encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return {}
        return {str(a): {str(k): str(v) for k, v in m.items()}
                for a, m in data.items() if isinstance(m, dict)}
    except (OSError, ValueError):
        return {}


def save_field_memory(modes: dict[str, dict[str, str]]) -> None:
    try:
        os.makedirs(app_dir(), exist_ok=True)
        tmp = field_memory_path() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(modes, f, ensure_ascii=False, indent=2)
        os.replace(tmp, field_memory_path())
    except OSError:
        pass
