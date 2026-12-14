"""Engine gõ tiếng Trung bằng Pinyin (giản thể / phồn thể).

Không phụ thuộc Windows. Từ điển nằm trong data/pinyin.tsv.gz
(tạo bằng tools/build_dict.py).
"""

from __future__ import annotations

import bisect
import gzip
import json
import os
import threading
from dataclasses import dataclass

ZH_INITIALS2 = ("zh", "ch", "sh")


@dataclass
class Entry:
    simp: str
    trad: str
    freq: int
    py: str  # pinyin có dấu ' giữa các âm tiết, vd "xi'an"


@dataclass
class Candidate:
    text: str
    consumed: int  # số chữ cái pinyin (không tính dấu ') mà ứng viên này dùng


class PinyinDict:
    def __init__(self, path: str) -> None:
        self.by_key: dict[str, list[Entry]] = {}
        self.by_abbr: dict[str, list[Entry]] = {}
        with gzip.open(path, "rt", encoding="utf-8") as f:
            for line in f:
                py, simp, trad, freq = line.rstrip("\n").split("\t")
                e = Entry(simp, trad, int(freq), py)
                syl = py.split("'")
                self.by_key.setdefault("".join(syl), []).append(e)
                if len(syl) > 1:
                    abbr = "".join(s[:2] if s[:2] in ZH_INITIALS2 else s[0] for s in syl)
                    self.by_abbr.setdefault(abbr, []).append(e)
                    first = "".join(s[0] for s in syl)
                    if first != abbr:
                        self.by_abbr.setdefault(first, []).append(e)
        for d in (self.by_key, self.by_abbr):
            for lst in d.values():
                lst.sort(key=lambda e: -e.freq)
        self.keys = sorted(self.by_key)

    def prefixed(self, prefix: str) -> list[Entry]:
        """Các mục có pinyin bắt đầu bằng `prefix` (không gồm khớp chính xác)."""
        i = bisect.bisect_right(self.keys, prefix)
        out: list[Entry] = []
        while i < len(self.keys) and self.keys[i].startswith(prefix):
            out.extend(self.by_key[self.keys[i]])
            i += 1
        return out


class UserFreq:
    """Ghi nhớ các từ bạn hay chọn để đưa lên đầu danh sách."""

    def __init__(self, path: str | None) -> None:
        self.path = path
        self.counts: dict[str, int] = {}
        self._lock = threading.Lock()
        if path and os.path.exists(path):
            try:
                with open(path, encoding="utf-8") as f:
                    self.counts = {k: int(v) for k, v in json.load(f).items()}
            except (OSError, ValueError):
                self.counts = {}

    def get(self, word: str) -> int:
        return self.counts.get(word, 0)

    def bump(self, word: str) -> None:
        with self._lock:
            self.counts[word] = self.counts.get(word, 0) + 1
            if not self.path:
                return
            try:
                os.makedirs(os.path.dirname(self.path), exist_ok=True)
                tmp = self.path + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(self.counts, f, ensure_ascii=False)
                os.replace(tmp, self.path)
            except OSError:
                pass


class PinyinComposer:
    """Trạng thái đang gõ pinyin: bộ đệm, danh sách ứng viên, trang hiện tại."""

    MAX_COMPLETIONS = 40

    def __init__(self, dictionary: PinyinDict, user: UserFreq | None = None,
                 traditional: bool = False, page_size: int = 7) -> None:
        self.dict = dictionary
        self.user = user or UserFreq(None)
        self.traditional = traditional
        self.page_size = page_size
        self.buffer = ""
        self.page = 0
        self.highlight = 0
        self._cands: list[Candidate] | None = None

    # -------------------------------------------------- trạng thái
    @property
    def active(self) -> bool:
        return bool(self.buffer)

    def _changed(self) -> None:
        self._cands = None
        self.page = 0
        self.highlight = 0

    def clear(self) -> None:
        self.buffer = ""
        self._changed()

    def add(self, ch: str) -> None:
        if ch == "'" and (not self.buffer or self.buffer.endswith("'")):
            return
        self.buffer += ch.lower()
        self._changed()

    def backspace(self) -> None:
        self.buffer = self.buffer[:-1]
        self._changed()

    def set_traditional(self, value: bool) -> None:
        self.traditional = value
        self._changed()

    # -------------------------------------------------- ứng viên
    def _text(self, e: Entry) -> str:
        return e.trad if self.traditional else e.simp

    def _rank(self, entries: list[Entry]) -> list[Entry]:
        return sorted(entries, key=lambda e: (-self.user.get(self._text(e)), -e.freq))

    @property
    def candidates(self) -> list[Candidate]:
        if self._cands is None:
            self._cands = self._build()
        return self._cands

    def _build(self) -> list[Candidate]:
        s = self.buffer.replace("'", "")
        if not s:
            return []
        out: list[Candidate] = []
        seen: set[str] = set()

        # Người dùng gõ dấu ' để ngắt âm tiết: chỉ giữ từ có ranh giới âm tiết khớp
        user_cuts = _boundaries(self.buffer.strip("'"))

        def push(entries: list[Entry], consumed: int, limit: int | None = None) -> None:
            n = 0
            cuts = {c for c in user_cuts if c < consumed}
            for e in entries:
                if cuts and not cuts <= _boundaries(e.py):
                    continue
                t = self._text(e)
                if t in seen:
                    continue
                seen.add(t)
                out.append(Candidate(t, consumed))
                n += 1
                if limit is not None and n >= limit:
                    break

        exact = self.dict.by_key.get(s, [])
        push(self._rank(exact), len(s))
        push(self._rank(self.dict.prefixed(s)), len(s), self.MAX_COMPLETIONS)
        if len(s) >= 2:
            push(self._rank(self.dict.by_abbr.get(s, [])), len(s), self.MAX_COMPLETIONS)
        for k in range(len(s) - 1, 0, -1):
            part = self.dict.by_key.get(s[:k])
            if part:
                push(self._rank(part), k)
        return out

    # -------------------------------------------------- trang
    @property
    def page_count(self) -> int:
        n = len(self.candidates)
        return max(1, (n + self.page_size - 1) // self.page_size)

    def page_items(self) -> list[Candidate]:
        start = self.page * self.page_size
        return self.candidates[start:start + self.page_size]

    def next_page(self) -> None:
        if self.page + 1 < self.page_count:
            self.page += 1
            self.highlight = 0

    def prev_page(self) -> None:
        if self.page > 0:
            self.page -= 1
            self.highlight = 0

    def move(self, delta: int) -> None:
        n = len(self.page_items())
        if not n:
            return
        h = self.highlight + delta
        if h >= n:
            if self.page + 1 < self.page_count:
                self.next_page()
            return
        if h < 0:
            if self.page > 0:
                self.prev_page()
                self.highlight = len(self.page_items()) - 1
            return
        self.highlight = h

    # -------------------------------------------------- chọn
    def select(self, index_on_page: int | None = None) -> str:
        """Chọn ứng viên; trả về chữ cần gõ ra. Phần pinyin còn lại vẫn ở bộ đệm."""
        items = self.page_items()
        i = self.highlight if index_on_page is None else index_on_page
        if not items or not (0 <= i < len(items)):
            return ""
        c = items[i]
        self.user.bump(c.text)
        # bỏ `consumed` chữ cái đầu tiên (bỏ qua dấu ')
        left = c.consumed
        j = 0
        while j < len(self.buffer) and left > 0:
            if self.buffer[j] != "'":
                left -= 1
            j += 1
        self.buffer = self.buffer[j:].lstrip("'")
        self._changed()
        return c.text

    def commit_raw(self) -> str:
        text = self.buffer.replace("'", "")
        self.clear()
        return text


def _boundaries(py: str) -> set[int]:
    out, pos = set(), 0
    for part in py.split("'")[:-1]:
        pos += len(part)
        out.add(pos)
    return out


def default_dict_path() -> str:
    import sys

    base = getattr(sys, "_MEIPASS", os.path.join(os.path.dirname(__file__), ".."))
    return os.path.normpath(os.path.join(base, "data", "pinyin.tsv.gz"))
