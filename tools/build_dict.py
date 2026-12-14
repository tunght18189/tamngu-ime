"""Tạo từ điển Pinyin cho bộ gõ: data/pinyin.tsv.gz

Nguồn (cài bằng pip, chỉ cần khi tạo lại từ điển):
    pip install jieba pypinyin opencc-python-reimplemented

- jieba:   danh sách từ tiếng Trung kèm tần suất sử dụng
- pypinyin: phiên âm pinyin cho từng từ (có xét từ đa âm)
- opencc:  chuyển giản thể -> phồn thể

Mỗi dòng của file kết quả: pinyin<TAB>giản_thể<TAB>phồn_thể<TAB>tần_suất
pinyin viết liền không dấu, các âm tiết cách nhau bằng dấu ' (vd: ni'hao).

Chạy:  python tools/build_dict.py [--min-freq 10]
"""

from __future__ import annotations

import argparse
import gzip
import os
import re
import sys
import warnings

warnings.filterwarnings("ignore")

import jieba  # noqa: E402
import opencc  # noqa: E402
from pypinyin import Style, lazy_pinyin, pinyin  # noqa: E402

HAN = re.compile(r"^[㐀-鿿]+$")
OUT = os.path.join(os.path.dirname(__file__), "..", "data", "pinyin.tsv.gz")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-freq", type=int, default=10, help="bỏ các từ ghép hiếm hơn ngưỡng này")
    ap.add_argument("--max-len", type=int, default=4)
    args = ap.parse_args()

    path = os.path.join(os.path.dirname(jieba.__file__), "dict.txt")
    words: dict[str, int] = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            parts = line.split()
            if len(parts) < 2:
                continue
            w, freq = parts[0], int(parts[1])
            if not HAN.match(w) or len(w) > args.max_len:
                continue
            if len(w) > 1 and freq < args.min_freq:
                continue
            words[w] = max(words.get(w, 0), freq)

    s2t = opencc.OpenCC("s2t")
    rows: dict[tuple[str, str], int] = {}

    def add(py: list[str], w: str, freq: int) -> None:
        if not all(p.isalpha() and p.isascii() for p in py):
            return
        key = ("'".join(py), w)
        rows[key] = max(rows.get(key, 0), freq)

    for i, (w, freq) in enumerate(words.items()):
        if len(w) == 1:
            readings = pinyin(w, style=Style.NORMAL, heteronym=True)[0]
            for n, r in enumerate(readings):
                # âm đọc phụ của chữ đa âm được xếp thấp hơn
                add([r], w, freq if n == 0 else max(1, freq // 20))
        else:
            add(lazy_pinyin(w, style=Style.NORMAL), w, freq)
        if i % 20000 == 0:
            print(f"  {i}/{len(words)}", file=sys.stderr)

    trad_cache: dict[str, str] = {}
    out_rows = []
    for (py, w), freq in rows.items():
        t = trad_cache.get(w)
        if t is None:
            t = trad_cache[w] = s2t.convert(w)
        out_rows.append((py, w, t, freq))
    out_rows.sort(key=lambda r: (r[0], -r[3]))

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with gzip.open(OUT, "wt", encoding="utf-8", compresslevel=9) as f:
        for r in out_rows:
            f.write(f"{r[0]}\t{r[1]}\t{r[2]}\t{r[3]}\n")
    print(f"Đã ghi {len(out_rows)} mục vào {os.path.normpath(OUT)}")


if __name__ == "__main__":
    main()
