"""Post/PostResult round-trip + override behavior. No network."""
from __future__ import annotations

from social_publisher.model import Post, PostResult


def test_post_roundtrips_through_dict():
    p = Post(text="hi", media=["/a.png"], link="http://x", title="T",
             tags=["one"], overrides={"x": "short"})
    assert Post.from_dict(p.to_dict()) == p


def test_post_from_dict_ignores_unknown_keys():
    p = Post.from_dict({"text": "hi", "bogus": 1})
    assert p.text == "hi"


def test_text_for_uses_override_then_falls_back():
    p = Post(text="long version", overrides={"x": "280 version"})
    assert p.text_for("x") == "280 version"
    assert p.text_for("bluesky") == "long version"


def test_postresult_helpers_set_flags():
    ok = PostResult.ok_result("bluesky", "id1", "http://u")
    assert ok.ok and not ok.skipped and ok.url == "http://u"

    fail = PostResult.fail("x", "boom")
    assert not fail.ok and fail.error == "boom"

    skip = PostResult.skip("reddit", "no creds")
    assert skip.ok and skip.skipped and skip.error == "no creds"


def test_postresult_json_roundtrip():
    r = PostResult.ok_result("mastodon", "123", "http://m/123")
    assert PostResult.from_dict(__import__("json").loads(r.to_json())) == r
