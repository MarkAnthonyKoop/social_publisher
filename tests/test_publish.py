"""Fan-out behavior: argv shape, result parsing, failure isolation. No network.

We stub subprocess.run so no real manager is invoked — the contract under test
is "whatever the subprocess prints/returns, fan_out turns into PostResults
without ever raising."
"""
from __future__ import annotations

import subprocess
import types

import pytest

from social_publisher import Post, fan_out, post_one
from social_publisher.model import PostResult
from social_publisher.publish import _build_argv, _last_json_line
from social_publisher.registry import resolve


def _fake_proc(stdout="", stderr="", returncode=0):
    return types.SimpleNamespace(stdout=stdout, stderr=stderr, returncode=returncode)


def test_build_argv_includes_text_media_link(monkeypatch):
    post = Post(text="body", media=["/a.png", "/b.png"], link="http://x",
                title="T", tags=["t1"])
    argv = _build_argv(resolve("bluesky"), post, dry_run=True)
    assert "--text" in argv and "body" in argv
    assert argv.count("--media") == 2
    assert "--link" in argv and "--dry-run" in argv and "--tag" in argv


def test_build_argv_uses_platform_override():
    post = Post(text="long", overrides={"x": "short"})
    argv = _build_argv(resolve("x"), post, dry_run=False)
    assert "short" in argv and "long" not in argv


def test_last_json_line_picks_trailing_object():
    out = "log noise\nmore noise\n" + PostResult.ok_result("x", "1").to_json()
    assert _last_json_line(out)["id"] == "1"


def test_last_json_line_none_when_absent():
    assert _last_json_line("just logs\nno json here") is None


def test_post_one_parses_manager_result(monkeypatch):
    payload = PostResult.ok_result("bluesky", "abc", "http://b/abc").to_json()
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: _fake_proc(stdout=payload))
    r = post_one("bluesky", Post(text="hi"))
    assert r.ok and r.id == "abc" and r.url == "http://b/abc"


def test_post_one_unknown_platform_fails_cleanly():
    r = post_one("nope", Post(text="hi"))
    assert not r.ok and "unknown platform" in r.error


def test_post_one_nonzero_exit_becomes_failure(monkeypatch):
    monkeypatch.setattr(subprocess, "run",
                        lambda *a, **k: _fake_proc(stderr="kaboom", returncode=1))
    r = post_one("bluesky", Post(text="hi"))
    assert not r.ok and "kaboom" in r.error


def test_post_one_timeout_is_caught(monkeypatch):
    def boom(*a, **k):
        raise subprocess.TimeoutExpired(cmd="x", timeout=1)
    monkeypatch.setattr(subprocess, "run", boom)
    r = post_one("bluesky", Post(text="hi"), timeout=1)
    assert not r.ok and "timed out" in r.error


def test_fan_out_preserves_order_and_isolates_failure(monkeypatch):
    def fake_run(argv, *a, **k):
        # bluesky succeeds, x exits non-zero — one bad platform must not sink the batch
        if "bluesky_manager" in argv:
            return _fake_proc(stdout=PostResult.ok_result("bluesky", "1").to_json())
        return _fake_proc(stderr="denied", returncode=1)
    monkeypatch.setattr(subprocess, "run", fake_run)
    results = fan_out(Post(text="hi"), ["bluesky", "x"])
    assert [r.platform for r in results] == ["bluesky", "x"]
    assert results[0].ok and not results[1].ok


def test_fan_out_empty_targets_returns_empty():
    assert fan_out(Post(text="hi"), []) == []
