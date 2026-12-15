"""Transport the exact ZIP, even when a host limits individual file size."""

from zipfile import BadZipFile
import pytest
from studio.archive import publish
from studio.parts import split, join
from studio.project import digest


def payload(root):
    path = root / "Long ocean.zip"
    publish(path, {"motion.blend": bytes(range(256)) * 31, "other.txt": b"model\n"})
    return path


def test_round_trip_without_shell_tools(tmp_path):
    original = payload(tmp_path)
    parts = split(original, tmp_path / "pub", 256)
    assert parts[0].name == original.name + ".001"
    assert all(p.stat().st_size == 256 for p in parts[:-1]) and 0 < parts[-1].stat().st_size <= 256
    copy = join(parts[0], digest(original))
    assert copy.read_bytes() == original.read_bytes()
    with pytest.raises(ValueError, match="already"):
        join(parts[0], digest(original))
    with pytest.raises(ValueError, match="already"):
        split(original, parts[0].parent, 256)


@pytest.mark.parametrize("bad", ["hole", "tamper", "wrong", "start", "truncated", "link"])
def test_failed_join_preserves_all_incoming_files(tmp_path, bad):
    original = payload(tmp_path)
    first, *tail = split(original, tmp_path / "pub", 157)
    expected = digest(original)
    if bad == "hole":
        tail[0].unlink()
    elif bad == "tamper":
        tail[1].write_bytes(b"bad")
    elif bad == "wrong":
        expected = "3" * 64
    elif bad == "start":
        first = tail[0]
    elif bad == "link":
        tail[0].unlink()
        tail[0].symlink_to(tail[1])
    else:
        tail[-1].unlink()
    before = {p.name: digest(p) for p in first.parent.iterdir()}
    with pytest.raises(ValueError):
        join(first, expected)
    assert {p.name: digest(p) for p in first.parent.iterdir()} == before
    assert not (first.parent / original.name).exists()


def test_empty_and_bad_metadata(tmp_path):
    original = payload(tmp_path)
    for size in [0, 2**31]:
        with pytest.raises(ValueError):
            split(original, tmp_path / "out", size)
    with pytest.raises(ValueError):
        join(tmp_path / "motion.zip.001", "abc")
    original.write_text("invalid")
    with pytest.raises((ValueError, OSError, BadZipFile)):
        split(original, tmp_path / "out", 2)
