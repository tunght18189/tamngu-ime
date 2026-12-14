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
    # Phím tắt: tổ hợp ctrl / shift / alt / win + một phím
    # Tên phím: a-z, 0-9, space, f1-f12, `, tab, ...  Để "" nếu không dùng.
    "hotkeys": {
        "cycle": "ctrl+shift+space",  # xoay vòng EN -> VI -> ZH
        "english": "",
        "vietnamese": "",
        "chinese": "",
        "toggle_vi_en": "alt+z",  # bật/tắt nhanh tiếng Việt
        "toggle_traditional": "ctrl+shift+f",  # giản thể <-> phồn thể
    },
}


def app_dir() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, "TamNgu")


def config_path() -> str:
    return os.path.join(app_dir(), "config.json")


def _merge(dst: dict, src: dict) -> dict:
    for k, v in src.items():
        if k in dst and isinstance(dst[k], dict) and isinstance(v, dict):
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
