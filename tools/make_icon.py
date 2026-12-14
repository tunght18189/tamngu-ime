"""Tạo file icon .ico cho bản build .exe (cần Pillow, chạy trên Windows để có font)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from tamngu.tray import make_icon  # noqa: E402

out = sys.argv[1] if len(sys.argv) > 1 else "tamngu.ico"
make_icon("vi", False).save(out, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64)])
print("Đã tạo", out)
