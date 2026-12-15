"""Patricia Lake • original chamber cue for the 45 s reconstruction.
See ../assets/sound/CREDITS.md for the individual CC0 instrument samples.
"""
import json
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy import signal

_BANK = Path(__file__).resolve().parents[1] / "assets/sound"
# Sounding MIDI pitch and measured tuning, in cents relative to equal temperament.
_INSTRUMENTS = {
    "piano": {49: 1, 61: 3, 73: 4},
    "harp": {52: -6, 62: -12, 69: -12, 72: -11},
    "cello": {40: -2, 47: -2, 50: 0, 57: -3},
    "viola": {59: -2, 62: -2, 69: 1},
    "violin": {69: -4, 72: 3, 76: 0},
}


def _hall(x, sr, rng):
    """A shared early chamber with diffuse, faster-decaying high frequencies."""
    t = np.arange(round(sr*3.7))/sr
    mid = x.mean(axis=1)
    for ch in range(2):
        source = .66*mid + .34*x[:, ch]
        h = rng.normal(size=t.size)
        warm = signal.sosfilt(signal.butter(2, min(2500, sr*.4), fs=sr, output='sos'), h)
        tail = (.45*h*np.exp(-5.2*t)+warm*np.exp(-2.1*t))*np.clip((t-.029)/.07, 0, 1)
        tail *= .27/np.linalg.norm(tail)
        for ms, k in [(20, .16), (35, -.12), (43, .11), (55, .07), (72, -.075)]:
            tail[round(sr*.001*(ms+rng.uniform(-3, 3)))] += k
        x[:, ch] += signal.oaconvolve(source, tail)[:len(x)]


def render(sr=48000):
    """Return 45 seconds of stereo music as float32, with unmastered headroom."""
    episode = json.loads((Path(__file__).resolve().parents[1] / "episode.json").read_text(encoding="utf-8"))
    # Global, zero-based frame events. Keep fractional seconds until sample placement.
    at = {name: frame / episode["fps"] for name, frame in episode["events"].items()}
    crack, pulp, runway, roof = (at[name] for name in ("ice_break", "pulp_reveal", "runway", "roof"))
    ledger, aircraft, lake, dive = (at[name] for name in ("ledger", "aircraft", "lake_return", "dive"))
    rng = np.random.default_rng(194308)
    n = round(sr*episode["frames"]/episode["fps"])
    out = np.zeros((n, 2))
    cache = {}

    def note(family, start, pitch, gain, length=3.6, attack=.012, release=.58):
        tuning = _INSTRUMENTS[family]
        root = min(tuning, key=lambda p: abs(p-pitch))
        if (family, root) not in cache:
            cache[family, root] = sf.read(_BANK / f"{family}{root}.flac", always_2d=True)
        audio, rate = cache[family, root]
        step = rate/sr*2**((pitch-root+(rng.normal(0,1.2)-tuning[root])*.01)/12)
        bowed = family in ("cello", "viola", "violin")
        offset = rng.uniform(.025,.115)*rate if bowed else 0
        i = round(start*sr)
        count = min(n-i, round(length*sr), int((len(audio)-offset-1)/step))
        if count <= 0:
            return
        t = np.arange(count)/sr
        read = offset+t*(step*sr)
        a = np.column_stack([np.interp(read, np.arange(len(channel)), channel)
                             for channel in audio.T])
        a = signal.sosfilt(signal.butter(2, min(.43*sr, {
            'piano': 1580, 'harp': 3400, 'cello': 2100, 'viola': 2400, 'violin': 3000
        }[family]), fs=sr, output="sos"), a, axis=0)
        reference = a if bowed else a[:round(sr*.42)]
        a /= np.sqrt(np.mean(reference**2)+1e-10)
        env = np.sin(np.minimum(t/attack,1)*np.pi/2)**2
        env *= np.sin(np.minimum((t[-1]-t)/release,1)*np.pi/2)**2
        if bowed:
            env *= .8+.2*np.sin(np.pi*t/t[-1])
        pan = {'piano': .015*(pitch-60), 'harp': .27, 'cello': .22,
               'viola': -.09, 'violin': -.31}[family]
        a = .55*a + .45*a.mean(axis=1, keepdims=True)
        out[i:i+count] += a*(env*gain)[:, None]*np.sqrt([1-pan, 1+pan])

    # D minor with open ninths. Enter quietly before the pulse, leaving room
    # for the breaking ice. Hand-timed releases allow one bow to overlap another.
    def strings(start, duration, levels, swell=.9, fall=.8):
        for family, pitch, level in levels:
            note(family, start+rng.uniform(0,.085), pitch, level, duration,
                 swell*rng.uniform(.86,1.08), fall)

    strings(0, 4.9, [('cello',38,.67),('cello',57,.39),('viola',64,.35)], .36, 1.3)
    strings(1.45, 5.1, [('violin',69,.29),('viola',65,.29)], 1.15, 1.3)
    strings(3.85,4.45,[('cello',46,.63),('viola',62,.35),('violin',72,.28)],1.0,1.2)
    strings(7.35,4.8,[('cello',43,.55),('viola',58,.4),('violin',69,.25)],1.05,1.35)
    strings(9.2,2.85,[('viola',64,.28),('cello',45,.39)],.94,1.1)

    # A narrow window of acoustic detail. The scene gets larger as the
    # voicing opens out into F major and a suspended fourth over C.
    strings(pulp-0.55,5.2,[('cello',50,.36),('viola',57,.21)],1.8,1.0)
    strings(pulp+1.52,5.55,[('viola',65,.39),('violin',72,.32)],1.87,1.15)
    strings(runway-1,4.7,[('cello',41,.7),('cello',48,.36),('viola',69,.32),
                       ('violin',76,.26)],1.42,1.14)
    strings(runway+2.05,roof-runway-2.01,[('cello',46,.69),('viola',62,.41),('violin',77,.32)],1.2,1.22)
    strings(runway+3.65,roof-runway-3.61,[('cello',48,.44),('viola',67,.29),('violin',74,.18)],.8,1.02)
    strings(roof+0.1,5.55,[('cello',50,.26),('viola',58,.21)],1.6,1.5)
    strings(ledger-1.2,5.65,[('cello',43,.46),('viola',57,.24),('viola',62,.18)],1.43,1.2)
    strings(ledger+1.28,3.45,[('cello',45,.33),('viola',61,.2)],.76,.98)
    strings(aircraft-0.9,4.0,[('cello',46,.52),('viola',62,.36),('violin',69,.33)],1.05,.95)
    strings(aircraft+1.86,4.25,[('cello',48,.51),('viola',64,.29),('violin',67,.27)],1.15,1.15)
    strings(lake+0.33,5.05,[('cello',38,.39),('cello',57,.23),('viola',64,.18)],.82,2.36)

    # The opening fifth returns in fragments, changing its harmony each time.
    piano = [
        (.085,50,.84),(.142,69,.9),(.91,74,.7),(2.38,72,.55),(3.21,64,.46),
        (4.36,58,.6),(4.45,65,.47),(5.78,69,.51),(6.14,72,.4),
        (7.89,55,.47),(8.31,62,.4),(9.6,64,.43),(10.32,57,.4),
        (pulp+0.25,50,.52),(pulp+1.9,57,.47),(pulp+2.78,62,.48),(runway-0.34,65,.56),
        (runway+0.04,53,.68),(runway+0.1,69,.85),(runway+1.02,76,.62),(runway+2.52,74,.55),
        (runway+3.2,58,.61),(runway+3.27,65,.47),(runway+4.53,67,.4),
        (roof+0.26,62,.49),(roof+1.15,69,.46),(roof+2.45,70,.53),(roof+4.3,65,.31),
        (ledger-0.05,55,.51),(ledger+0.86,62,.34),(ledger+2.26,57,.37),(ledger+2.98,61,.35),
        (aircraft+0.08,58,.62),(aircraft+0.16,69,.65),(aircraft+0.98,74,.5),(aircraft+2.43,72,.48),
        (aircraft+3.34,64,.46),(aircraft+4.03,67,.32),(lake+0.74,50,.67),(lake+0.82,62,.53),
        (lake+1.51,69,.49)
    ]
    for start, pitch, gain in piano:
        note("piano", start, pitch, gain, attack=.0045)
    harp = [
        (.21,57,.41),(1.78,65,.33),(4.98,62,.42),(7.08,69,.31),
        (8.92,58,.29),(crack+.57,74,.26),(crack+1.27,69,.24),(pulp+1.15,64,.42),
        (pulp+2.31,65,.33),(runway-0.78,69,.41),(runway-0.33,72,.4),(runway+0.08,77,.51),
        (runway+1.98,69,.37),(runway+2.88,62,.41),(runway+4.03,72,.35),(runway+5.08,65,.26),
        (roof+3.22,62,.33),(ledger+0.46,58,.33),(ledger+1.38,64,.28),(aircraft-0.46,64,.31),
        (aircraft+0.61,65,.35),(aircraft+1.78,72,.3),(aircraft+2.94,67,.36),(lake+0.93,57,.31)
    ]
    for start, pitch, gain in harp:
        note("harp", start, pitch, gain, attack=.01)
    _hall(out,sr,rng)
    out = signal.sosfilt(signal.butter(2, 44, btype='highpass', fs=sr, output='sos'), out, axis=0)
    # Let the open chord lose its scale over the roof cut. The next solitary
    # piano attack arrives in the gap. At the dive the chord recedes into a
    # dark, increasingly distant reflection with no new pitched attacks.
    i = round(roof*sr)
    left, right = round(.12*sr), round(.25*sr)
    out[i-left:i] *= np.cos(np.linspace(0,.87,left))[:,None]
    out[i:i+right] *= np.linspace(np.cos(.87),1,right)[:,None]
    k = round(dive*sr)
    tail = out[k:]
    t = np.arange(len(tail))/sr
    low = signal.sosfilt(signal.butter(2,230,fs=sr,output="sos"), tail, axis=0)
    wet = np.sin(np.minimum(t/.039,1)*np.pi/2)**2
    tail[:] = tail*(1-wet[:,None]) + low*(wet*.21*np.exp(-t/.85))[:,None]
    out[-sr:] *= np.linspace(1,0,sr)[:,None]**1.4
    out *= min(.062/np.sqrt(np.mean(out**2)), .77/np.max(abs(out)))
    return out.astype(np.float32)
