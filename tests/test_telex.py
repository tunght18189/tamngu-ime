import pytest

from tamngu.telex import TelexEngine, is_valid_syllable, to_telex


def type_word(keys, **kw):
    eng = TelexEngine(**kw)
    for k in keys:
        eng.feed(k)
    return eng.output


@pytest.mark.parametrize(
    "keys,expected",
    [
        ("xin", "xin"),
        ("chaof", "chào"),
        ("Vieetj", "Việt"),
        ("Nam", "Nam"),
        ("tieengs", "tiếng"),
        ("nguowif", "người"),
        ("dduowngf", "đường"),
        ("dduwowngf", "đường"),
        ("truwowngf", "trường"),
        ("hocj", "học"),
        ("ddi", "đi"),
        ("DDaau", "Đâu"),
        ("toans", "toán"),
        ("hoaf", "hòa"),
        ("thuys", "thúy"),
        ("quas", "quá"),
        ("gias", "giá"),
        ("gif", "gì"),
        ("giuwax", "giữa"),
        ("muwa", "mưa"),
        ("muaw", "mưa"),
        ("khoer", "khỏe"),
        ("hoawcj", "hoặc"),
        ("khuyeens", "khuyến"),
        ("nghieeng", "nghiêng"),
        ("ow", "ơ"),
        ("w", "ư"),
        ("ww", "w"),
        ("uw", "ư"),
        ("tuw", "tư"),
        ("thuowr", "thuở"),
        ("huowu", "hươu"),
        ("ruouwj", "rượu"),
        ("xooong", "xoong"),
        ("caan", "cân"),
        ("tieesng", "tiếng"),
        ("tiengse", "tiếng"),  # gõ dấu tự do ở cuối
        ("Hanoij", "Hanoij"),  # không phải âm tiết -> giữ nguyên
        ("ass", "as"),
        ("aaa", "aa"),
        ("ddd", "dd"),
        ("asz", "a"),
        ("class", "class"),
        ("windows", "windows"),
        ("string", "string"),
        ("hello", "hello"),
        ("KHOONG", "KHÔNG"),
        ("Nguyeenx", "Nguyễn"),
        ("uyeenr", "uyển"),
        ("khuyr", "khủy"),
        ("dduwocj", "được"),
        ("cuar", "của"),
        ("ddaay", "đây"),
        ("gioongs", "giống"),
        ("nuwowcs", "nước"),
        ("giwx", "giữ"),
        ("giwax", "giữa"),
        ("Giwx", "Giữ"),
        ("giww", "giw"),
        ("giwf", "giừ"),
        ("iw", "iw"),
        ("kiw", "kiw"),
    ],
)
def test_words(keys, expected):
    assert type_word(keys) == expected


@pytest.mark.parametrize(
    "keys,old,new",
    [("hoaf", "hòa", "hoà"), ("thuys", "thúy", "thuý"), ("khoer", "khỏe", "khoẻ"), ("toans", "toán", "toán")],
)
def test_tone_style(keys, old, new):
    assert type_word(keys, modern_tone=False) == old
    assert type_word(keys, modern_tone=True) == new


def test_w_as_u_off():
    assert type_word("w", w_as_u=False) == "w"


WORDS = (
    "người đường trường việt nam tiếng hòa thúy quá giá gì giữa mưa khỏe hoặc khuyến "
    "nghiêng thuở hươu rượu xoong cân của được đây giống nước Nguyễn KHÔNG Đâu "
    "chuyện huyền khuya ngoằn quyển thưởng bưởi ưu ư ơ ạ ối ứng"
).split()


@pytest.mark.parametrize("word", WORDS)
def test_roundtrip(word):
    assert type_word(to_telex(word)) == word


def test_backspace():
    eng = TelexEngine()
    for k in "tieesng":
        eng.feed(k)
    assert eng.output == "tiếng"
    assert eng.backspace() == "tiến"
    eng.feed("g")
    assert eng.output == "tiếng"
    assert eng.backspace() == "tiến"
    assert eng.backspace() == "tiế"
    eng.feed("n")
    eng.feed("g")
    assert eng.output == "tiếng"


def test_validity():
    assert is_valid_syllable("ngh")
    assert is_valid_syllable("nghiêng")
    assert not is_valid_syllable("clas")
    assert not is_valid_syllable("win")
