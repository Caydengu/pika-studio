from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from studio import voice_design as vd
from studio.project import read, write, digest


@pytest.fixture
def samples(tmp_path, monkeypatch):
    root = tmp_path / "model"
    root.mkdir()
    p = root / "model.safetensors"
    p.write_bytes(b"fixture")
    sums = tmp_path / "manifest.json"
    write(sums, dict(model=vd.MODEL, revision=vd.REVISION, sha256={p.name: digest(p)}))
    monkeypatch.setattr(vd, "MANIFEST", sums)
    stub = np.linspace(-0.5, 0.5, 2000, dtype=np.float32)
    monkeypatch.setattr(vd, "_voice", lambda *_: (stub, 8000, {"voice": "fixture"}))
    return root


def profile(**changes):
    data = read(vd.ROOT / "episodes/habakkuk/voice/take.json")
    return vd.performance({**data, **changes})


def test_overrides_and_export(samples, tmp_path):
    assert "seconds" not in profile()
    p = vd.performance(profile(), text=" One test. ", seed=5, instruction="A fictional adult voice")
    out = vd.generate(samples, p, tmp_path / "test")
    meta = read(out / "take.json")
    assert meta["seconds"] == 0.25 and meta["text"] == "One test." and meta["seed"] == 5
    assert (out / "spoken.txt").read_text() == "One test.\n"
    assert sf.info(out / "take.flac").subtype == "PCM_24"
    ref = read(out / "audition.json")
    assert ref["status"] == "unreviewed"
    assert ref["files"] == {k: digest(out / k) for k in ("take.flac", "take.json", "spoken.txt")}
    with pytest.raises(ValueError, match="fresh"):
        vd.generate(samples, p, out)
    with pytest.raises(ValueError, match="outside"):
        vd.generate(samples, p, samples / "test")


def test_incomplete_directory_or_variant_weights(samples):
    checksum = vd.verify_model(samples)
    extra = samples / "adapter_config.json"
    extra.write_text("{}")
    with pytest.raises(ValueError, match="Unexpected"):
        vd.verify_model(samples)
    extra.unlink()
    assert checksum == digest(samples / "model.safetensors")
    (samples / "model.safetensors").write_bytes(b"different")
    with pytest.raises(ValueError, match="different"):
        vd.verify_model(samples)


@pytest.mark.parametrize(
    "change",
    [
        {"seed": False},
        {"seed": -1},
        {"instruct": " "},
        {"name": "../../"},
        {"max_new_tokens": 0},
        {"temperature": float("nan")},
        {"model": "other"},
    ],
)
def test_invalid_request(change):
    with pytest.raises(ValueError):
        profile(**change)


@pytest.mark.parametrize("data", [[0, 0], [1.4, 0.1], [float("nan")], [[0.1, 0.4]]])
def test_reject_unusable_audio_before_writing(monkeypatch, samples, tmp_path, data):
    monkeypatch.setattr(vd, "_voice", lambda *_: (np.asarray(data), 8000, {}))
    dest = tmp_path / "unusable"
    with pytest.raises(ValueError, match="unclipped"):
        vd.generate(samples, profile(), dest)
    assert not dest.exists()


def test_check_without_torch(samples, capsys):
    vd.main(["--model-dir", str(samples), "--check"])
    assert capsys.readouterr().out.strip() == digest(Path(samples) / "model.safetensors")
