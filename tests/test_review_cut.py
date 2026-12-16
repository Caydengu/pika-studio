"""Audience and mix pages must distinguish a graphics master from a checked clean-topped cut."""

from pathlib import Path

import pytest

from studio import checked_picture, evidence, mixroom, screening
from studio.project import Episode, digest, fingerprint, write


@pytest.fixture
def case(tmp_path, monkeypatch):
    ep = Episode("habakkuk@breath")
    movie = tmp_path / "cut.mp4"
    movie.write_bytes(b"fixture")
    source = evidence.build(ep)["inputs"]
    job = dict(
        mode="captions-only",
        captions=True,
        graphics=False,
        variant=None,
        episode=ep.name,
        edit_sha256=fingerprint(ep.data),
        claims_sha256=source["source/claims.json"],
        episode_file_sha256=source["episode.json"],
        captions_sha256=source["edit/captions.json"],
        source_episode_file_sha256=source["parent/episode.json"],
    )
    write(movie.with_suffix(".cut.json"), dict(inputs=job))
    for suffix in ("checks", "picture"):
        write(movie.with_suffix("." + suffix + ".json"), {"fixture": suffix})
    receipts = {
        s + "_sha256": digest(movie.with_suffix("." + s + ".json")) for s in ("cut", "checks", "picture")
    }
    receipts.update(movie_sha256=digest(movie), frames=ep.total, captions=34)
    meta = dict(
        episode=ep.name,
        mode=job["mode"],
        sha256=digest(movie),
        size=[1080, 1920],
        picture_receipts=receipts,
    )
    monkeypatch.setattr(screening.retention, "snapshot", lambda _: meta)
    return ep, movie, meta, job


def test_screening_binds_to_picture_report_and_original_claims(case):
    ep, movie, meta, job = case
    data = screening.snapshot(movie)
    assert len(data["shots"]) == 19
    assert len(data["lines"]) == 13
    assert data["picture_receipts"] == meta["picture_receipts"]
    assert data["movie"] == digest(movie)
    assert "Navy" in data["copy"]["credit"]
    # A new report between reading the retention metadata and preparing the programme.
    movie.with_suffix(".picture.json").write_text("changed")
    with pytest.raises(ValueError, match="changed"):
        screening.snapshot(movie)


@pytest.mark.parametrize("bad", ["missing", "graphics", "hash", "mode", "caption"])
def test_screening_rejects_crossed_deliveries(case, bad):
    ep, movie, meta, job = case
    if bad == "missing":
        meta.pop("picture_receipts")
    if bad == "graphics":
        job["graphics"] = True
    if bad == "hash":
        meta["picture_receipts"]["movie_sha256"] = "0" * 64
    if bad == "mode":
        job["mode"] = "clean"
    if bad == "caption":
        job["captions"] = False
    write(movie.with_suffix(".cut.json"), dict(inputs=job))
    if "picture_receipts" in meta:
        meta["picture_receipts"]["cut_sha256"] = digest(movie.with_suffix(".cut.json"))
    with pytest.raises(ValueError):
        screening.snapshot(movie)


def test_mixroom_only_accepts_current_captions_only_mix(case, monkeypatch):
    ep, movie, meta, job = case
    identity = dict(sha256=meta["sha256"], picture_receipts=meta["picture_receipts"])

    def checked(path, *, allow_captions=False):
        assert Path(path) == movie and allow_captions
        return None, identity, None, False

    monkeypatch.setattr(mixroom.compare_edits, "_checked", checked)
    monkeypatch.setattr(mixroom, "check_release", lambda *args: pytest.fail("wrong path"))
    monkeypatch.setattr(mixroom.archive, "stems", lambda e: {"master.json": movie})

    def fresh(path, ep=None):
        assert ep.name == "habakkuk@breath" and Path(path) == movie
        return identity["picture_receipts"]

    monkeypatch.setattr(checked_picture, "snapshot", fresh)
    plan, _ = mixroom.inputs(ep, movie)
    assert plan["picture_receipts"] == meta["picture_receipts"]
    assert plan["frames"] == ep.total
    monkeypatch.setattr(
        checked_picture, "snapshot", lambda *args, **kwargs: {"movie_sha256": "different"}
    )
    with pytest.raises(ValueError, match="changed"):
        mixroom.inputs(ep, movie)


def test_mixroom_retains_graphics_release_checks(case, monkeypatch):
    ep, movie, meta, _ = case
    monkeypatch.setattr(
        mixroom.compare_edits,
        "_checked",
        lambda *args, **kwargs: (None, dict(sha256=meta["sha256"]), None, True),
    )
    monkeypatch.setattr(mixroom.archive, "stems", lambda e: {"master.json": movie})
    calls = []
    monkeypatch.setattr(mixroom, "check_release", lambda *args: calls.append(args))
    plan, _ = mixroom.inputs(ep, movie)
    assert calls == [(ep, movie, "captioned", (1080, 1920))]
    assert "picture_receipts" not in plan
