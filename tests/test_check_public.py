import pytest
from check_public import problems


@pytest.mark.parametrize("name,body", [
    ("a.md", "see C:" + "\\Users\\someone\\x"), ("a.json", '"C:' + '\\\\\\\\Users\\\\\\\\someone"'), ("a.md", "me" + "@example.com"),
    ("a.py", "hf_" + "a" * 30), ("a.py", "AQ" + ".Ab-" + "a" * 30), ("a.py", "21st" + "_sk_" + "a" * 30), ("data/raw/x.json", "{}"), ("big", "x" * 2_000_001)])
def test_blocks_private_content(name, body):
    assert problems(name, body.encode())


def test_allows_normal_files():
    assert not problems("data/manifest.json", b"{}") and not problems("a.md", b"D:\\Nina and 1+a@users.noreply.github.com")
