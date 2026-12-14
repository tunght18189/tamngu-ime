import pytest

from tamngu.pinyin import PinyinComposer, PinyinDict, default_dict_path


@pytest.fixture(scope="module")
def dic():
    return PinyinDict(default_dict_path())


def type_(comp, s):
    for ch in s:
        comp.add(ch)


def texts(comp, n=7):
    return [c.text for c in comp.candidates[:n]]


def test_exact(dic):
    c = PinyinComposer(dic)
    type_(c, "nihao")
    assert texts(c)[0] == "你好"


def test_single_char(dic):
    c = PinyinComposer(dic)
    type_(c, "wo")
    assert "我" in texts(c, 3)


def test_traditional(dic):
    c = PinyinComposer(dic, traditional=True)
    type_(c, "zhongguo")
    assert texts(c)[0] == "中國"


def test_completion(dic):
    c = PinyinComposer(dic)
    type_(c, "nih")
    assert "你好" in texts(c)


def test_abbreviation(dic):
    c = PinyinComposer(dic)
    type_(c, "bjdx")
    assert "北京大学" in texts(c, 20)


def test_partial_select(dic):
    c = PinyinComposer(dic)
    type_(c, "nihaoshijie")
    # chưa có cụm "nihaoshijie" -> chọn từng phần
    out = c.select()
    assert out
    while c.active:
        out += c.select()
    assert out == "你好世界"


def test_user_boost(dic):
    from tamngu.pinyin import UserFreq

    u = UserFreq(None)
    c = PinyinComposer(dic, user=u)
    type_(c, "shi")
    target = c.candidates[5].text
    for _ in range(3):
        u.bump(target)
    c.clear()
    type_(c, "shi")
    assert c.candidates[0].text == target


def test_paging(dic):
    c = PinyinComposer(dic, page_size=5)
    type_(c, "shi")
    p0 = [x.text for x in c.page_items()]
    c.next_page()
    p1 = [x.text for x in c.page_items()]
    assert len(p0) == 5 and set(p0).isdisjoint(p1)
    assert c.select(0) == p1[0]


def test_commit_raw(dic):
    c = PinyinComposer(dic)
    type_(c, "abc")
    assert c.commit_raw() == "abc" and not c.active


def test_apostrophe(dic):
    c = PinyinComposer(dic)
    type_(c, "xi'an")
    assert texts(c)[0] == "西安"
