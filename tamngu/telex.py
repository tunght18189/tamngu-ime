"""Engine gõ tiếng Việt kiểu Telex.

Engine không phụ thuộc Windows nên có thể test trên mọi hệ điều hành.
Nguyên tắc: lưu lại chuỗi phím thô (raw) của từ đang gõ, mỗi lần có phím mới
thì tính lại toàn bộ từ từ đầu. Nếu kết quả không phải một âm tiết tiếng Việt
hợp lệ thì trả lại đúng các phím đã gõ (tự khôi phục từ tiếng Anh).
"""

from __future__ import annotations

import unicodedata

# ---------------------------------------------------------------- bảng dữ liệu

TONE_KEYS = {"s": 1, "f": 2, "r": 3, "x": 4, "j": 5}
COMBINING = {1: "́", 2: "̀", 3: "̉", 4: "̃", 5: "̣"}
TONE_OF_COMBINING = {v: k for k, v in COMBINING.items()}
KEY_OF_TONE = {v: k for k, v in TONE_KEYS.items()}

VOWELS = set("aăâeêioôơuưy")
MARKED = set("ăâêôơư")


INITIALS = sorted(
    [
        "", "b", "c", "ch", "d", "đ", "g", "gh", "gi", "h", "k", "kh", "l", "m",
        "n", "ng", "ngh", "nh", "p", "ph", "qu", "r", "s", "t", "th", "tr", "v", "x",
    ],
    key=len,
    reverse=True,
)
# Tiền tố của phụ âm đầu (khi từ chưa có nguyên âm), ví dụ "q", "ng".
INITIAL_PREFIXES = {i[:n] for i in INITIALS for n in range(1, len(i) + 1)}

# Vần (nguyên âm) không nhận phụ âm cuối.
OPEN_NUCLEI = {
    "ai", "ao", "au", "ay", "âu", "ây", "eo", "êu", "ia", "iu", "oi", "ôi", "ơi",
    "ui", "ưi", "ưu", "ua", "ưa", "oai", "oay", "oeo", "uây", "uôi", "iêu", "yêu",
    "ươi", "ươu", "uyu", "uya", "ueo",
}
# Vần nhận (hoặc bắt buộc) phụ âm cuối.
CLOSED_NUCLEI = {
    "a", "ă", "â", "e", "ê", "i", "o", "ô", "ơ", "u", "ư", "y", "iê", "yê", "oa",
    "oă", "oe", "oo", "uâ", "uê", "uô", "ươ", "uy", "uyê", "uơ",
}
# Trạng thái trung gian khi đang gõ (chưa kịp thêm dấu mũ/móc).
INTERMEDIATE_NUCLEI = {
    "ie", "ye", "uo", "ưo", "uye", "ieu", "yeu", "uoi", "ưoi", "uou", "ưou", "ua", "uă",
}
FINALS = {"", "c", "ch", "m", "n", "ng", "nh", "p", "t"}


# ---------------------------------------------------------------- tiện ích

def _apply_case(ch: str, upper: bool) -> str:
    return ch.upper() if upper else ch


def _add_tone(ch: str, tone: int) -> str:
    if not tone:
        return ch
    return unicodedata.normalize("NFC", ch + COMBINING[tone])


def _split(bases: list[str]) -> tuple[int, int]:
    """Trả về (đầu, cuối) của cụm nguyên âm chính trong từ.

    Xử lý "qu" và "gi": chữ u/i thuộc phụ âm đầu khi theo sau là nguyên âm.
    Trả về (-1, -1) nếu không có nguyên âm.
    """
    n = len(bases)
    i = 0
    while i < n and bases[i] not in VOWELS:
        i += 1
    if i == n:
        return -1, -1
    if i == 1 and i + 1 < n and bases[i + 1] in VOWELS:
        if (bases[0] == "q" and bases[1] == "u") or (bases[0] == "g" and bases[1] == "i"):
            i += 1
    j = i
    while j < n and bases[j] in VOWELS:
        j += 1
    return i, j


def is_valid_syllable(word: str) -> bool:
    """Kiểm tra `word` (chưa có dấu thanh) có thể là âm tiết tiếng Việt
    (hoàn chỉnh hoặc đang gõ dở) hay không."""
    w = word.lower()
    if not w:
        return True
    if not any(c in VOWELS for c in w):
        return w in INITIAL_PREFIXES
    for init in INITIALS:
        if not w.startswith(init):
            continue
        rest = w[len(init):]
        k = 0
        while k < len(rest) and rest[k] in VOWELS:
            k += 1
        nucleus, final = rest[:k], rest[k:]
        if not nucleus or any(c in VOWELS for c in final):
            continue
        if final not in FINALS:
            continue
        if nucleus in OPEN_NUCLEI or nucleus in INTERMEDIATE_NUCLEI:
            if final == "" or nucleus in INTERMEDIATE_NUCLEI:
                return True
        if nucleus in CLOSED_NUCLEI:
            return True
    return False


# ---------------------------------------------------------------- engine

class _State:
    def __init__(self) -> None:
        self.chars: list[list] = []  # mỗi phần tử: [chữ thường, viết hoa?]
        self.tone = 0
        self.literal = False  # sau khi "hoàn tác" (vd: "ss"), phần còn lại gõ thô
        self.w_index = -1  # vị trí chữ "ư" sinh ra từ phím w đứng riêng

    def bases(self) -> list[str]:
        return [c[0] for c in self.chars]

    def append(self, key: str) -> None:
        self.chars.append([key.lower(), key.isupper()])


class TelexEngine:
    """Gõ Telex cho một từ. Gọi `feed(phím)` và đọc `output`."""

    def __init__(self, modern_tone: bool = False, w_as_u: bool = True) -> None:
        self.modern_tone = modern_tone  # True: hoà, thuý  |  False: hòa, thúy
        self.w_as_u = w_as_u  # gõ "w" đứng riêng thành "ư"
        self.auto_restore = True  # trả lại phím gốc khi không phải âm tiết tiếng Việt
        self.raw: list[str] = []
        self.output = ""

    # -------------------------------------------------- API
    def reset(self) -> None:
        self.raw = []
        self.output = ""

    @property
    def active(self) -> bool:
        return bool(self.raw)

    def feed(self, key: str) -> str:
        self.raw.append(key)
        self.output = self.compute(self.raw)
        return self.output

    def load_text(self, text: str) -> None:
        """Đặt lại trạng thái từ một chuỗi đã hiển thị (dùng sau Backspace)."""
        raw = list(to_telex(text))
        if self.compute(raw) != text:
            raw = list(text)
        self.raw = raw
        self.output = self.compute(raw) if raw else ""

    def backspace(self) -> str:
        self.load_text(self.output[:-1])
        return self.output

    # -------------------------------------------------- xử lý
    def compute(self, keys: list[str]) -> str:
        st = _State()
        valid_before_literal = True
        for k in keys:
            was_literal = st.literal
            before = "".join(c[0] for c in st.chars)
            self._step(st, k)
            if st.literal and not was_literal:
                valid_before_literal = is_valid_syllable(before)
        out = self._compose(st)
        if not self.auto_restore:
            return out
        if st.literal:
            # Hoàn tác (vd "ass" -> "as") chỉ có nghĩa nếu trước đó là tiếng Việt
            return out if valid_before_literal else "".join(keys)
        plain = "".join(c[0] for c in st.chars)
        if not is_valid_syllable(plain):
            return "".join(keys)
        return out

    def _step(self, st: _State, key: str) -> None:
        kl = key.lower()
        if st.literal or not ("a" <= kl <= "z"):
            st.append(key)
            return
        bases = st.bases()
        s, e = _split(bases)
        has_vowel = s >= 0

        # --- dấu thanh
        if kl in TONE_KEYS and has_vowel:
            t = TONE_KEYS[kl]
            if st.tone == t:
                st.tone = 0
                st.append(key)
                st.literal = True
            else:
                st.tone = t
            return
        if kl == "z" and st.tone:
            st.tone = 0
            return

        # --- dấu mũ: aa, ee, oo
        if kl in "aeo" and has_vowel:
            target = {"a": "â", "e": "ê", "o": "ô"}[kl]
            for i in range(e - 1, s - 1, -1):
                b = bases[i]
                if b == target:  # gõ lần nữa -> hoàn tác
                    st.chars[i][0] = kl
                    st.append(key)
                    st.literal = True
                    return
                if b == kl or (kl == "a" and b == "ă") or (kl == "o" and b == "ơ"):
                    st.chars[i][0] = target
                    return
            st.append(key)
            return

        # --- dấu móc / trăng: w
        if kl == "w":
            if not has_vowel:
                if self.w_as_u:
                    st.w_index = len(st.chars)
                    st.chars.append(["ư", key.isupper()])
                else:
                    st.append(key)
                return
            nuc = bases[s:e]
            seq = "".join(nuc)
            # "ww" -> "w"
            if st.w_index >= 0 and st.w_index == len(bases) - 1:
                st.chars[-1][0] = "w"
                st.literal = True
                return
            # đã có dấu móc/trăng
            if any(c in ("ư", "ơ", "ă") for c in nuc):
                if "ưo" in seq or "ưô" in seq:
                    i = s + max(seq.find("ưo"), seq.find("ưô")) + 1
                    st.chars[i][0] = "ơ"
                    return
                if "uơ" in seq:
                    st.chars[s + seq.find("uơ")][0] = "ư"
                    return
                for i in range(s, e):
                    st.chars[i][0] = {"ư": "u", "ơ": "o", "ă": "a"}.get(st.chars[i][0], st.chars[i][0])
                st.append(key)
                st.literal = True
                return
            for pat in ("uo", "uô"):
                p = seq.find(pat)
                if p >= 0:
                    st.chars[s + p][0] = "ư"
                    st.chars[s + p + 1][0] = "ơ"
                    return
            if seq.startswith("ua") and not (s == 2 and bases[:2] == ["q", "u"]):
                st.chars[s][0] = "ư"
                return
            for i in range(e - 1, s - 1, -1):
                if bases[i] in ("a", "â"):
                    st.chars[i][0] = "ă"
                    return
            for i in range(e - 1, s - 1, -1):
                if bases[i] in ("o", "ô"):
                    st.chars[i][0] = "ơ"
                    return
            for i in range(e - 1, s - 1, -1):
                if bases[i] == "u":
                    st.chars[i][0] = "ư"
                    return
            # Không có a/o/u để thêm dấu: w thành chữ ư mới, vd "giw" -> "giư" (giữ, giữa)
            if self.w_as_u:
                st.w_index = len(st.chars)
                st.chars.append(["ư", key.isupper()])
            else:
                st.append(key)
            return

        # --- đ: dd
        if kl == "d" and bases:
            if bases[0] == "d":
                st.chars[0][0] = "đ"
                return
            if bases[0] == "đ":
                st.chars[0][0] = "d"
                st.append(key)
                st.literal = True
                return

        st.append(key)

    def _tone_index(self, bases: list[str]) -> int:
        s, e = _split(bases)
        if s < 0:
            return -1
        nuc = bases[s:e]
        has_final = e < len(bases)
        marked = [i for i in range(s, e) if bases[i] in MARKED]
        if marked:
            if "ơ" in nuc:
                return s + nuc.index("ơ")
            return marked[-1]
        if len(nuc) == 1:
            return s
        if has_final:
            return e - 1
        if len(nuc) == 3:
            return s + 1
        if "".join(nuc) in ("oa", "oe", "uy") and self.modern_tone:
            return s + 1
        return s

    def _compose(self, st: _State) -> str:
        bases = st.bases()
        # Chuẩn hoá cặp ươ:
        #   "uơ"/"ưo" + phụ âm cuối hoặc i/u  ->  "ươ"   (được, đường, người)
        #   "ươ" đứng cuối từ                 ->  "uơ"   (thuở, huơ)
        s, e = _split(bases)
        if s >= 0 and not st.literal:
            seq = "".join(bases[s:e])
            for pat in ("uơ", "ưo", "ươ"):
                p = seq.find(pat)
                if p < 0:
                    continue
                closed = e < len(bases) or p + 2 < len(seq)
                if closed:
                    st.chars[s + p][0] = "ư"
                    st.chars[s + p + 1][0] = "ơ"
                elif pat == "ươ":
                    st.chars[s + p][0] = "u"
                break
            bases = st.bases()
        idx = self._tone_index(bases) if st.tone else -1
        out = []
        for i, (b, up) in enumerate(st.chars):
            ch = _add_tone(b, st.tone) if i == idx else b
            out.append(_apply_case(ch, up))
        return "".join(out)


# ---------------------------------------------------------------- chiều ngược

_MARK_KEYS = {"â": "aa", "ă": "aw", "ê": "ee", "ô": "oo", "ơ": "ow", "ư": "uw", "đ": "dd"}


def to_telex(text: str) -> str:
    """Đổi chữ tiếng Việt có dấu thành chuỗi phím Telex tương đương.

    Ví dụ: "người" -> "nguowif".
    """
    tone = 0
    letters: list[str] = []
    for ch in text:
        decomposed = unicodedata.normalize("NFD", ch)
        base = decomposed[0]
        for m in decomposed[1:]:
            if m in TONE_OF_COMBINING:
                tone = TONE_OF_COMBINING[m]
            else:
                base = unicodedata.normalize("NFC", base + m)
        letters.append(base)
    out: list[str] = []
    i = 0
    while i < len(letters):
        c = letters[i]
        low = c.lower()
        up = c != low
        if low == "ư" and i + 1 < len(letters) and letters[i + 1].lower() == "ơ":
            nxt = letters[i + 1]
            out.append("U" if up else "u")
            out.append("O" if nxt != nxt.lower() else "o")
            out.append("w")
            i += 2
            continue
        if low in "aeo" and i + 1 < len(letters) and letters[i + 1].lower() == low:
            # "oo" (xoong) phải gõ "ooo" để không thành "ô"
            out.append(c + low + letters[i + 1])
            i += 2
            continue
        if low in _MARK_KEYS:
            k = _MARK_KEYS[low]
            out.append(k[0].upper() if up else k[0])
            out.append(k[1])
        else:
            out.append(c)
        i += 1
    if tone:
        out.append(KEY_OF_TONE[tone])
    return "".join(out)
