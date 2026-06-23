from scripts.audit_helpers import format_location, make_excerpt, merge_locations


def test_make_excerpt_short_text():
    assert make_excerpt("投标有效期90天") == "投标有效期90天"


def test_make_excerpt_truncates_long_text():
    text = "这是一段很长的招标文件原文描述，用于测试截断逻辑是否按二十到四十字输出"
    excerpt = make_excerpt(text)
    assert 20 <= len(excerpt) <= 41


def test_format_location_prefers_location():
    chunk = {"location": "第一部分 > 投标人须知", "page": 3}
    assert format_location(chunk) == "第一部分 > 投标人须知"


def test_format_location_falls_back_to_page():
    chunk = {"page": 5}
    assert format_location(chunk, doc_label="招标") == "招标p.5"


def test_merge_locations():
    assert merge_locations("招标：正文", "标书：投标函") == "招标：正文 / 标书：投标函"
