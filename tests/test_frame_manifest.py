"""Source approval, release checks and caption comparison use the same retained frames."""

import sys

from PIL import Image
import pytest

from studio import caption_parity, frame_manifest, renderer
from studio.finish import cut
from studio.project import digest, read, write
from studio.provenance import check_release
from test_provenance import ep as ep
from test_package_guards import studio as studio


def test_new_render_indexes_only_written_frames(studio):
    from dataclasses import replace

    episode, shot, calls = studio
    shot = replace(shot, end=2)
    stage = renderer.render(episode, shot, frames="2")
    manifest = stage / frame_manifest.NAME
    assert read(manifest)["frames"] == {"2": [digest(stage / "0002.png"), None, "rendered"]}
    renderer.render(episode, shot)
    assert calls[-1]["frames"] == [1]
    assert set(read(manifest)["frames"]) == {"1", "2"}


def test_unapproved_proof_and_explicit_legacy_approval(ep, monkeypatch):
    shot = ep.shots[0]
    stage = renderer.folder(ep, shot, 100)
    manifest = stage / frame_manifest.NAME
    manifest.unlink()
    movie = cut(ep, ep.shots, 100, None)
    with pytest.raises(ValueError, match="Unapproved"):
        check_release(ep, movie, "captioned", ep.size(100))
    missing = stage / "0001.png"
    raw = missing.read_bytes()
    missing.unlink()
    with pytest.raises(ValueError, match="Missing or damaged"):
        frame_manifest.approve_existing(ep, shot)
    assert not manifest.exists()
    missing.write_bytes(raw)
    monkeypatch.setattr(
        sys, "argv", ["frame_manifest", "--episode", ep.name, "--shots", shot.id, "--approve-existing"]
    )
    frame_manifest.main()
    before = manifest.read_bytes()
    frame_manifest.main()
    assert manifest.read_bytes() == before
    with pytest.raises(ValueError, match="Unapproved"):
        check_release(ep, movie, "captioned", ep.size(100))
    cut(ep, ep.shots, 100, None)
    assert check_release(ep, movie, "captioned", ep.size(100), True) == digest(movie)


def test_changed_cache_cannot_be_reapproved_or_recut(ep):
    shot = ep.shots[-1]
    stage = renderer.folder(ep, shot, 100)
    manifest = stage / frame_manifest.NAME
    original = digest(manifest)
    (stage / "0002.png").write_bytes((stage / "0001.png").read_bytes())
    with pytest.raises(ValueError, match="Changed approved frame"):
        frame_manifest.approve_existing(ep, shot)
    assert digest(manifest) == original
    with pytest.raises(ValueError, match="PNG changed"):
        cut(ep, ep.shots, 100, None)
    (stage / "recipe.json").unlink()
    with pytest.raises(ValueError, match="Render recipe mismatch"):
        cut(ep, ep.shots, 100, None)


def test_sidecar_drift_even_outside_measurement(ep):
    stage = renderer.folder(ep, ep.shots[0], 100)
    path = stage / "0016.projection.json"
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="sidecar changed"):
        cut(ep, ep.shots, 100, None, clean=True)


def test_parity_requires_matched_releases(ep):
    caps = cut(ep, ep.shots, 100, None)
    plain = cut(ep, ep.shots, 100, None, graphics_only=True)
    report = caption_parity.check(ep, caps, plain, require_receipts=True)
    assert report["cut_receipts_sha256"] == [digest(p.with_suffix(".cut.json")) for p in (caps, plain)]
    stage = renderer.folder(ep, ep.shots[-1], 100)
    Image.new("RGB", ep.size(100), (42, 44, 55)).save(stage / "0001.png")
    frame_manifest.record(stage, ep.shots[-1], read(stage / "recipe.json"), [1])
    cut(ep, ep.shots, 100, None, graphics_only=True)
    with pytest.raises(ValueError, match="matched source frames"):
        caption_parity.check(ep, caps, plain, require_receipts=True)
    write(ep.home / "episode.json", ep.data | {"title": "Changed"})
    with pytest.raises(ValueError, match="episode_file"):
        caption_parity.check(ep, caps, plain, require_receipts=True)


def test_retry_with_broken_edit_removes_only_its_old_report(tmp_path, monkeypatch):
    out = tmp_path / "demo/edits/short/parity.json"
    write(out, dict(status="pass", episode="demo@short", captioned_sha256="a" * 64))
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "caption_parity",
            "first.mp4",
            "second.mp4",
            "--episode",
            "demo@short",
            "--build-root",
            str(tmp_path),
            "--out",
            str(out),
        ],
    )
    with pytest.raises(SystemExit):
        caption_parity.main()
    assert not out.exists()
