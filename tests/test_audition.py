"""Transport is always mocked. These tests never contact a provider."""

import hashlib
import io
import json
from datetime import datetime, timezone
from unittest.mock import Mock

import numpy as np
import pytest
import soundfile as sf

from studio import audition


@pytest.fixture(autouse=True)
def transport(monkeypatch):
    factory = Mock()
    monkeypatch.setattr(audition.http.client, "HTTPSConnection", factory)
    for key in ["OPENAI_API_KEY", "ELEVENLABS_API_KEY", "ELEVENLABS_VOICE_ID"]:
        monkeypatch.delenv(key, raising=False)
    clock = Mock()
    clock.now.return_value = datetime(2026, 12, 14, tzinfo=timezone.utc)
    monkeypatch.setattr(audition, "datetime", clock)
    return factory


def clip(fmt="WAV", silent=False, rate=44100):
    data = io.BytesIO()
    signal = np.sin(2 * np.pi * 247 * np.arange(rate // 4) / rate) * (0.0 if silent else 0.2)
    sf.write(data, signal, rate, format=fmt)
    return data.getvalue()


def respond(factory, data, mime, status=200, length=None):
    response = factory.return_value.getresponse.return_value
    response.status = status
    headers = {"Content-Type": mime, "Content-Length": str(len(data) if length is None else length)}
    response.getheader.side_effect = headers.get
    response.read.return_value = data
    return response


def test_offline_default(tmp_path, transport, capsys, monkeypatch):
    monkeypatch.setenv("ELEVENLABS_API_KEY", "mock-credential")
    monkeypatch.setenv("ELEVENLABS_VOICE_ID", "private-voice")
    for name, cue in [("eleven", "names"), ("sfx", "roof"), ("openai", "hook")]:
        assert audition.main([name, cue, "--out", str(tmp_path / "unused")]) == 0
        out = capsys.readouterr().out
        assert json.loads(out)["offline"] is True
        assert "mock-credential" not in out and "private-voice" not in out
    transport.assert_not_called()
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize(
    "name,cue,model,fmt",
    [
        ("openai", "names", "gpt-4o-mini-tts", "wav"),
        ("eleven", "ending", "eleven_v4", "mp3"),
        ("sfx", "dive", "eleven_text_to_sound_v3", "mp3"),
    ],
)
def test_one_request_only(name, cue, model, fmt, transport, monkeypatch, tmp_path, capsys):
    key = "OPENAI_API_KEY" if name == "openai" else "ELEVENLABS_API_KEY"
    monkeypatch.setenv(key, "mock-credential")
    if name == "eleven":
        monkeypatch.setenv("ELEVENLABS_VOICE_ID", "private-voice")
    data = clip(fmt.upper())
    respond(transport, data, "audio/wav; codec=pcm" if name == "openai" else "audio/mpeg")
    dest = tmp_path / "trial"
    cmd = [name, cue, "--submit", "--out", str(dest)]
    if name == "openai":
        cmd.extend(["--voice", "cedar"])
    assert audition.main(cmd) == 0
    transport.assert_called_once_with(
        "api.openai.com" if name == "openai" else "api.elevenlabs.io", timeout=75
    )
    req = transport.return_value.request
    req.assert_called_once()
    method, path = req.call_args.args
    assert method == "POST"
    headers = req.call_args.kwargs["headers"]
    assert headers["Content-Type"] == "application/json"
    body = json.loads(req.call_args.kwargs["body"])
    if name == "openai":
        assert path == "/v1/audio/speech"
        assert headers["Authorization"] == "Bearer mock-credential"
        assert body == {
            "model": model,
            "input": audition.READS[cue],
            "voice": "cedar",
            "response_format": "wav",
            "instructions": audition.DIRECTION,
        }
    else:
        assert headers["xi-api-key"] == "mock-credential"
        if name == "eleven":
            assert path == "/v1/text-to-speech/private-voice?output_format=mp3_44100_128"
            assert body == {"model_id": model, "text": audition.READS[cue]}
        else:
            assert path == "/v1/sound-generation?output_format=mp3_44100_128"
            assert body == {"model_id": model, "text": audition.EFFECTS[cue][1], "duration_seconds": 3.5}
    transport.return_value.close.assert_called_once()
    assert (dest / f"preview.{fmt}").read_bytes() == data
    receipt = (dest / "receipt.json").read_text()
    assert json.loads(receipt)["sha256"] == hashlib.sha256(data).hexdigest()
    assert 0.1 <= json.loads(receipt)["seconds"] < 1
    logs = receipt + str(capsys.readouterr())
    assert "mock-credential" not in logs and "private-voice" not in logs
    assert audition.main(cmd) == 1
    req.assert_called_once()


def test_no_send_on_incomplete_or_invalid_inputs(tmp_path, transport, monkeypatch):
    opts = ["--submit", "--out", str(tmp_path / "trial")]
    for args in [
        ["openai", "hook"],
        ["sfx", "crack"],
        ["eleven", "names"],
        ["eleven", "dive"],
        ["sfx", "roof", "--voice", "marin"],
    ]:
        assert audition.main(args + opts) == 1
    monkeypatch.setenv("ELEVENLABS_API_KEY", "mock")
    for voice in ["", "../unknown", "raw?query", "voice\nheader"]:
        monkeypatch.setenv("ELEVENLABS_VOICE_ID", voice)
        assert audition.main(["eleven", "hook", *opts]) == 1
    assert audition.main(["sfx", "roof", "--submit"]) == 1
    with pytest.raises(SystemExit):
        audition.main(["sfx", "roof", "--sub"])
    assert not list(tmp_path.iterdir())
    transport.assert_not_called()


@pytest.mark.parametrize(
    "status,mime,contents,size",
    [
        (307, "audio/wav", b"never follow", None),
        (401, "application/json", b"mock-secret", None),
        (200, "text/plain", b"unexpected", None),
        (200, "audio/wav", b"not audio", None),
        (200, "audio/wav", b"", None),
        (200, "audio/wav", b"short", 30),
        (200, "audio/wav", b"long", audition.MAX_BYTES + 1),
        (200, "audio/wav", clip(silent=True), None),
        (200, "audio/wav", clip("MP3"), None),
    ],
)
def test_bad_responses(status, mime, contents, size, monkeypatch, transport, tmp_path, capsys):
    monkeypatch.setenv("OPENAI_API_KEY", "mock-secret")
    response = respond(transport, contents, mime, status, size)
    assert audition.main(["openai", "hook", "--submit", "--out", str(tmp_path / "test")]) == 1
    assert not list((tmp_path / "test").iterdir())
    assert "mock-secret" not in str(capsys.readouterr())
    transport.assert_called_once()
    transport.return_value.request.assert_called_once()
    transport.return_value.close.assert_called_once()
    if status != 200:
        response.read.assert_not_called()


def test_connection_exception_never_logged(transport, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("ELEVENLABS_API_KEY", "mock-secret")
    transport.return_value.request.side_effect = OSError("mock-secret")
    assert audition.main(["sfx", "crack", "--submit", "--out", str(tmp_path / "try")]) == 1
    assert "mock-secret" not in str(capsys.readouterr())
    transport.return_value.close.assert_called_once()


def test_retired_endpoint_blocked(transport, tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "mock-secret")
    audition.datetime.now.return_value = datetime(2027, 1, 6, tzinfo=timezone.utc)
    assert audition.main(["openai", "hook", "--submit", "--out", str(tmp_path / "try")]) == 1
    transport.assert_not_called()
    assert not list(tmp_path.iterdir())


def test_auditions_quote_current_reading():
    from studio.project import ROOT, read

    text = read(ROOT / "episodes/habakkuk/voice/take.json")["text"]
    assert all(phrase in text for phrase in audition.READS.values())
