"""Original procedural atmosphere and effects for Patricia Lake.
All events are synthesized, with no recorded archival or third-party sounds.
"""
import json
from pathlib import Path

import numpy as np
from scipy import signal


def render(sr=48000):
    """45 s × sample rate, stereo float32. Output is intentionally unmastered."""
    episode = json.loads((Path(__file__).resolve().parents[1] / "episode.json").read_text(encoding="utf-8"))
    # Global, zero-based frame events. Keep fractional seconds until sample placement.
    at = {name: frame / episode["fps"] for name, frame in episode["events"].items()}
    crack, pulp, runway, roof = (at[name] for name in ("ice_break", "pulp_reveal", "runway", "roof"))
    ledger, aircraft, lake, dive = (at[name] for name in ("ledger", "aircraft", "lake_return", "dive"))
    rng = np.random.default_rng(20643)
    n = round(sr*episode["frames"]/episode["fps"])
    out = np.zeros((n, 2))
    tau = 2*np.pi

    def clock(length):
        return np.arange(round(sr*length))/sr

    def shape(t, points):
        return np.interp(t, *zip(*points))

    def noise(t, lo, hi, order=2):
        sos = signal.butter(order, [lo,min(hi,.46*sr)], btype='bandpass', fs=sr, output='sos')
        y = signal.sosfilt(sos, rng.standard_normal(t.size))
        return y/(np.sqrt(np.mean(y*y))+1e-9)

    def gust(t, hz):
        # Small variation of a slow random contour. Each layer moves independently.
        u = np.arange(0, t[-1]+2/hz, 1/hz)
        return np.interp(t, u, rng.random(len(u)))

    def add(start, y, pan=0., fade=.012):
        i = round(start*sr)
        count = min(len(y),n-i)
        if count < 2:
            return
        v = y[:count].copy()
        p = np.clip(pan,-.995,.995)
        if np.ndim(p):
            p = p[:count]
        m = min(count//2, max(1,round(fade*sr)))
        edge = np.sin(np.linspace(0,np.pi*.5,m))**2
        v[:m] *= edge
        v[-m:] *= edge[::-1]
        out[i:i+count,0] += v*np.sqrt(1-p)
        out[i:i+count,1] += v*np.sqrt(1+p)

    def knock(start, freq, amp, decay, pan, sharp=1.):
        # Tensioned wood and brittle ice share a short excitation but have
        # different damping and partial spacing.
        t = clock(5*decay)
        y = np.zeros_like(t)
        for ratio,gain in [(1,1),(1.64,.42),(2.73,.32),(4.42,.24),(6.04,.15)]:
            f = freq*ratio*rng.uniform(.985,1.015)
            if f < sr*.43:
                y += gain*np.sin(tau*f*t)*np.exp(-(ratio**.53)*t/decay)
        y += sharp*noise(t,420,8200)*np.exp(-t/.0023)
        add(start, y*amp, pan, .00026)

    def air(start, length, curve, base=1.):
        t = clock(length)
        env = shape(t,curve)*base
        for pan in [-.88,.88,0]:
            rumble = noise(t,57,234)*(.36+.7*gust(t,2.2))
            breath = noise(t,186,942)*(.23+.5*gust(t,1.55))
            high = noise(t,1100,4300)*(.08+.13*gust(t,3.7))
            add(start, env*(rumble+breath+high)*(.41+.45*gust(t,.87)), pan, .12)
        # Broad, shifting hollow resonance from wind crossing a distant edge.
        add(start,noise(t,452,526,3)*env*gust(t,1.3)*.22,-.28,.15)

    def spray(start, length, gain, pan, lake=False):
        t = clock(length)
        for offset in (0.,.044):
            field = np.clip(pan + ( .37 if offset else -.37),-.98,.98)
            surge = shape(t/length,[(0,0),(.18,.63),(.29,1),(.5,.54),(.8,.16),(1,0)])
            rush = shape(t/length,[(0,0),(.2,.1),(.31,1),(.58,.74),(.79,.44),(1,0)])
            low = noise(t,99 if lake else 41,314 if lake else 183)
            wash = noise(t,275,1090)*(.32+.7*gust(t,10))
            foam = noise(t,1220,5850)*(.37+.7*gust(t,21))
            if lake:
                # The boathouse is close enough for the slap of a single lap.
                wash *= .42
                foam *= .41
                low *= .51
                surge *= .42 + .9*gust(t,8)**2
            add(start+offset, gain*(low*surge*.67+wash*rush*.84+foam*rush*.39), field)
        # Short-lived bubbles rise in pitch as their radius decreases.
        for _ in range(int(length*(165 if lake else 76))):
            u = rng.triangular(.19,.36,.96)
            f = np.exp(rng.uniform(np.log(265 if lake else 470),np.log(3900)))
            d = rng.uniform(.004,.017)*(840/f)**.6
            if lake:
                d *= .52
            b = clock(d*5)
            y = np.sin(tau*f*b*(1+.037*b/d))*np.exp(-b/d)
            add(start+length*u, y*gain*rng.uniform(.1,.96)*(1-u)*(1.31 if lake else 1.24),pan+rng.uniform(-.55,.55),.0008)

    def flyby(start, duration, gain, speed, direction):
        t = clock(duration)
        u = t/duration
        distance = np.sqrt(1+((u-.54)*5)**2)
        env = np.sin(np.pi*u)**1.12/distance
        for motor in [-1,1]:
            # Shared pass with two slightly drifting fundamentals and harmonics.
            hz = speed*(1+.011*motor+.005*gust(t,4)-.085*np.tanh((u-.54)*6))
            phase = np.cumsum(tau*hz/sr)
            y = np.zeros_like(t)
            for h,k in [(1,.33),(2,.53),(3,.86),(4,.34),(6,.53),(8,.19),(9,.27),(12,.22),(15,.067),(18,.039)]:
                y += k*np.sin(phase*h+rng.uniform(-3,3))
            y += noise(t,82,490)*(.37+.29*np.sin(phase*3))
            y += noise(t,420,1600)*(.13+.09*np.sin(phase*6))
            add(start, y*env*gain, direction*(1.54*u-.76)+motor*.12, .17)

    # Low North Atlantic perspective and the airy gap.
    air(0,12.4,[(0,.47),(2,.44),(5,.68),(6.2,.42),(8.3,.32),(11.3,.5),(12.35,0)])
    for args in [(0,2.42,.62,-.22),(.95,4.7,.66,.38),(3.75,3.38,.44,-.35),
                 (6.5,5.4,.21,.2),(runway-1.08,4.6,.42,-.45),(runway+1.2,4.78,.57,.35),
                 (aircraft-.55,4.22,.32,-.24),(lake-2.4,4.6,.41,.49)]:
        spray(*args)
    # Low hull strain at the opening, with one short sympathetic return.
    knock(.22,72,.81,.32,-.15,.045)
    knock(.37,119,.31,.14,.45,.1)
    flyby(4.14,7.4,.34,33.5,-1)

    # A hairline fracture branches away from its point of origin.
    air(11.8,7.45,[(0,.03),(1.2,.1),(5.2,.07),(7.4,.025)])
    for dt,f,g,d,p in [(0,155,1.02,.106,-.23),(.008,648,.75,.027,-.24),
                       (.044,1060,.5,.019,-.05),(.064,430,.78,.054,.1),
                       (.11,2106,.29,.025,.47),(.188,784,.53,.04,.68),
                       (.32,356,.29,.06,.72),(.626,1194,.12,.011,.4),
                       (1.19,650,.16,.014,-.34)]:
        knock(crack+dt,f,g*.87,d*.48,p,1.4)
    t = clock(1.65)
    x = noise(t,170,2200)*np.exp(-t/.15)*(.18+gust(t,141)**2)
    add(crack, x*1.31,-.14,.001)
    # A flexural, dispersive tail under the bright granular attacks.
    y = np.sin(tau*(167*t+68*(1-np.exp(-t/.23))))*np.exp(-t/.23)
    add(crack+.037,y*.19,.15,.012)
    for _ in range(155):
        dt = rng.exponential(.36)
        knock(crack+dt,rng.uniform(870,4780),rng.uniform(.05,.34)*np.exp(-dt),
              rng.uniform(.002,.009),rng.uniform(-.6,.6),1.7)

    # Fibrous movement and damp pulp on a work surface.
    for start,duration,pan in [(pulp+.08,.47,-.33),(pulp+.43,1.24,.24),(pulp+1.61,.38,-.16),(pulp+2.37,.98,.19)]:
        t = clock(duration)
        env = np.sin(np.pi*t/duration)**1.3*(.19+gust(t,65)**2)
        y = noise(t,510,1700)*.37 + noise(t,1920,6450)*.27
        add(start,env*y*.64,pan)
        for _ in range(56):
            u = rng.triangular(.05,.43,.91)
            knock(start+u*duration,rng.uniform(260,2700),rng.uniform(.026,.14),
                  rng.uniform(.002,.008),pan+rng.uniform(-.33,.33))
    air(runway-.78,7.15,[(0,0),(.92,.47),(2.4,.52),(5.6,.61),(7.08,0)])
    flyby(runway-.23,6.75,.5,36.45,1)

    # Drop the wide ocean and engines to a distant tail across the roof
    # match. New lake detail is laid down separately below, in close perspective.
    k = round(roof*sr)
    m = round(.075*sr)
    out[k-m:k] *= np.cos(np.linspace(0,1.37,m))[:,None]
    out[k:round(ledger*sr)] *= np.cos(1.37)

    # The Canadian lake. Shorter laps, less energy down low, close timber creak.
    air(roof-.2,6.8,[(0,.02),(.8,.27),(2.4,.22),(5.6,.15),(6.75,0)])
    for item in [(roof-.1,1.73,.32,-.44),(roof+1.2,2.4,.31,.26),(roof+3.25,1.33,.28,-.29),
                 (roof+4.15,1.88,.26,.49),(lake+.36,1.98,.32,-.52)]:
        spray(*item,lake=True)

    def creak(start, duration, freq, pan):
        t = clock(duration)
        u = t/duration
        phase = np.cumsum(tau*freq*(1+.19*np.sin(np.pi*u)+.03*gust(t,29))/sr)
        gate = np.sin(np.pi*u)**1.6*(.16+gust(t,41)**2)
        tone = .42*np.sin(phase)+.24*np.sin(phase*2.03)+.13*np.sin(phase*3)
        add(start, gate*(tone+.24*noise(t,180,790))*1.63,pan)
        for k in np.arange(.19,.86,.036):
            knock(start+k*duration, freq*rng.uniform(.8,1.3),rng.uniform(.06,.21),.008,pan,.46)
    creak(roof+1.33,.92,227,-.47)
    creak(roof+4.18,.58,179,.32)
    knock(ledger-.13,181,.52,.077,.1,.35)

    # Enclosed, warm workshop. A compressor, shifted papers and wood contact.
    t = clock(4.55)
    hum = .18*np.sin(tau*59.94*t)+.11*np.sin(tau*119.88*t)+.068*np.sin(tau*180.2*t)
    add(ledger-.23,(hum+noise(t,89,645)*.13)*(.71+.3*gust(t,1.55)),.07,.28)
    for pos,duration in [(ledger+.49,.36),(ledger+1.46,.84),(ledger+2.71,.26)]:
        t = clock(duration)
        add(pos,(noise(t,439,1430)*.32+noise(t,1600,5420)*.18)*
            np.sin(np.pi*t/duration)**1.5*(.24+gust(t,22))*.56,.23)
    knock(ledger+1.28,150,.62,.063,-.22,.27)
    knock(ledger+1.36,284,.31,.028,.13,.41)
    knock(aircraft-.60,116,.56,.11,.38,.24)
    air(aircraft-.54,10.54,[(0,0),(.82,.47),(3.4,.51),(5.7,.29),(7.2,.19),(9.95,.13),(10.54,0)])
    flyby(aircraft-.67,6.84,.58,31.6,-1)
    # At the submerged wreck, replace air and slap with distant underwater
    # turbulence, a handful of small bubbles and a low bending timber.
    # The 9 ms fade ends right at the picture cut, without a sample step.
    k = round(dive*sr)
    m = round(.009*sr)
    out[k-m:k] *= np.cos(np.linspace(0,np.pi/2,m))[:,None]
    out[k:] = 0.
    t = np.arange(n-k)/sr
    if len(t) < sr//10:
        raise ValueError("The dive cue needs at least 0.1 s before the end.")
    for pan in (-.71,.71):
        pressure = noise(t,48,154,3)*.126 + noise(t,150,475,3)*.057
        motion = .65+.48*gust(t,2.6)+.85*np.exp(-t/.17)
        add(dive,pressure*motion,pan,.012)
    add(dive,noise(t,119,1190)*np.exp(-t/.115)*.27,-.12,.004)
    for delay, count, scale, side in [(0.,38,1.,-.41),(.69,12,.55,.59),(2.04,9,.42,-.24)]:
        for _ in range(count):
            offset = rng.exponential(.11)
            f = rng.uniform(230,1080)
            d = rng.uniform(.006,.021)*(620/f)**.55
            b = clock(d*6)
            wave = np.sin(tau*f*b*(1+.021*b/d))*np.exp(-b/d)
            add(dive+delay+offset, wave*scale*rng.uniform(.08,.33), side+rng.uniform(-.18,.18),.0012)
    # A single strain at the wreck, with two weak irregular stick-slip
    # contacts. Avoid the rhythmic ratchet of the dry boathouse above.
    b = clock(1.68)
    tension = shape(b, [(0,0),(.43,.6),(.71,1),(.88,.55),(1.17,.43),(1.68,0)])
    hz = 96 + 11*tension - 8*b + 2.5*gust(b,8)
    phase = tau*np.cumsum(hz)/sr
    timber = (.31*np.sin(phase)+.16*np.sin(phase*2.12)+.095*np.sin(phase*3.23))
    add(dive+.96, tension*(timber*(.74+.28*gust(b,11))+.081*noise(b,135,455)),.3)
    knock(dive+1.37,147,.25,.071,.18,.04)
    knock(dive+1.63,114,.32,.095,.34,.06)
    # A short diffuse return from below the surface. The late energy is dark
    # and spatially decorrelated. Keep the direct bubble attack intelligible.
    mono = out[k:].mean(axis=1)
    room_t = clock(1.17)
    for ch in range(2):
        ir = noise(room_t,120,710)*np.exp(-room_t*4.8)*np.clip((room_t-.025)/.055,0,1)
        ir *= .092/np.linalg.norm(ir)
        out[k:,ch] += signal.oaconvolve(mono,ir)[:len(t)]
    out[k:] = signal.sosfilt(signal.butter(3,1230,fs=sr,output='sos'),out[k:],axis=0)

    out = signal.sosfilt(signal.butter(2,39,btype='highpass',fs=sr,output='sos'),out,axis=0)
    # Broad, low-level returns add space without placing the lake in a room.
    for ms, gain in [(77,.053),(131,.034),(228,.022)]:
        d = round(sr*ms*.001)
        # The surface echo stops at the dive. Keep the underwater response separate.
        out[d:k] += gain*out[:k-d,::-1]
    out[k-m:k] *= np.cos(np.linspace(0,np.pi/2,m))[:,None]
    out[-sr:] *= np.linspace(1,0,sr)[:,None]
    out *= min(.043/np.sqrt(np.mean(out*out)),.81/np.max(abs(out)))
    return out.astype(np.float32)
