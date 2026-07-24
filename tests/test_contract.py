"""The shared manager glue: arg→Post, exception→failure, exit codes. No network."""
from __future__ import annotations

import argparse

from social_publisher.contract import add_post_args, post_from_args, run_post
from social_publisher.model import Post, PostResult


def _parse(argv):
    p = argparse.ArgumentParser()
    add_post_args(p)
    return p.parse_args(argv)


def test_post_from_args_builds_post():
    args = _parse(["--text", "hi", "--media", "/a.png", "--tag", "x", "--link", "http://u"])
    post = post_from_args(args)
    assert post.text == "hi" and post.media == ["/a.png"]
    assert post.tags == ["x"] and post.link == "http://u"


def test_run_post_emits_json_and_returns_zero_on_ok(capsys):
    args = _parse(["--text", "hi", "--json"])
    rc = run_post("bluesky", args, lambda post, dry: PostResult.ok_result("bluesky", "1"))
    out = capsys.readouterr().out.strip()
    assert rc == 0 and '"ok": true' in out and '"id": "1"' in out


def test_run_post_converts_exception_to_failure(capsys):
    args = _parse(["--text", "hi", "--json"])

    def boom(post: Post, dry: bool) -> PostResult:
        raise RuntimeError("creds missing")

    rc = run_post("x", args, boom)
    out = capsys.readouterr().out.strip()
    assert rc == 1 and '"ok": false' in out and "creds missing" in out


def test_run_post_passes_dry_run_flag():
    args = _parse(["--text", "hi", "--dry-run"])
    seen = {}

    def record(post: Post, dry: bool) -> PostResult:
        seen["dry"] = dry
        return PostResult.skip("reddit", "dry-run")

    run_post("reddit", args, record)
    assert seen["dry"] is True
