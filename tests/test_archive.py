"""Archive tests exercise the reopened bytes, including opaque binary data."""

import zipfile
import pytest
from studio.archive import publish, inspect_archive
from studio.project import digest


def test_listed_bytes_and_readme_survive_reopening(tmp_path):
    first = tmp_path / "motion.bin"
    first.write_bytes(b"\x00\xff" * 24576)
    package = tmp_path / "film.zip"
    assert publish(package, {"cache/waves.blob": first, "README.md": b"ship\n"}) == package
    receipt = inspect_archive(package)
    assert receipt["cache/waves.blob"] == digest(first)
    assert set(receipt) == {"cache/waves.blob", "README.md"}
    with zipfile.ZipFile(package, "r") as z:
        assert z.read("README.md") == b"ship\n"
    original = digest(package)
    with pytest.raises(ValueError, match="exists"):
        publish(package, {"new.txt": b"different"})
    assert digest(package) == original
    with zipfile.ZipFile(package, "a") as z:
        z.writestr("old-cut.mp4", "movie")
    with pytest.raises(ValueError):
        inspect_archive(package)


@pytest.mark.parametrize(
    "name",
    [
        "/abs",
        "a/../b",
        "./config",
        ".",
        "level/",
        "a//b",
        "X:esc",
        "bad\\name",
        "SHA256SUMS",
        "data\nstr",
    ],
)
def test_paths_cannot_leave_archive_or_replace_checks(tmp_path, name):
    package = tmp_path / "film.zip"
    with pytest.raises(ValueError):
        publish(package, {name: b"no"})
    assert not package.exists()


def test_changing_archive_payload_is_detected(tmp_path):
    package = tmp_path / "film.zip"
    with zipfile.ZipFile(package, "w") as z:
        z.writestr("a.blend", b"replaced")
        z.writestr("SHA256SUMS", "0" * 64 + "  a.blend\n")
    with pytest.raises(ValueError, match="checksum"):
        inspect_archive(package)


def test_no_anonymous_source(tmp_path):
    with pytest.raises(ValueError):
        publish(tmp_path / "film.zip", {})
