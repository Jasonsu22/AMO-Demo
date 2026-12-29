"""Nature and places. What is far away is shaped noise; what is near is made of thousands of single small
sounds (drops, bubbles, crackles, wing strokes), each with its own pitch, life, loudness and place.

    ../../.venv/bin/python nature.py            all pieces
    ../../.venv/bin/python nature.py rain fire  only these
"""
from synth import *


# ------------------------------------------------------------------ levels
def level(x: np.ndarray) -> float:
    return float(np.sqrt(np.mean(x**2)))


def loud(x: np.ndarray, db: float) -> np.ndarray:
    """A steady layer, set to this level."""
    return x / level(x) * 10 ** (db / 20)


def touch(x: np.ndarray, db: float, window: float = 0.12) -> np.ndarray:
    """A layer of single events, set so that its loudest moment has this level."""
    k, p = int(window * SR), np.cumsum((x**2).mean(1))
    return x / np.sqrt((p[k:] - p[:-k]).max() / k) * 10 ** (db / 20)


def ride(x: np.ndarray, share: float) -> np.ndarray:
    """A hand on the fader: slow swings of the loudness keep their shape, but lose this share of their size. The hand
    listens above 400 Hz, like someone with a phone beside the pillow."""
    power = np.maximum(lowpass((highpass(x, 400, 1) ** 2).mean(1), .15, 1), 1e-9)
    return x * ((power / np.median(power)) ** (-share / 2))[:, None]


# ------------------------------------------------------------------ far away: noise
def air(n: int, levels: dict[float, float], rng: np.random.Generator, wide: float = 1.0) -> np.ndarray:
    """Stereo noise with the given strength per octave, {Hz: dB}. Lows are the same in both ears and highs
    are not, as outdoors; wide 0..1 is how far apart the highs are."""
    f = np.maximum(np.fft.rfftfreq(n, 1 / SR), 10)
    mag = np.sqrt(1000 / f) * 10 ** (np.interp(np.log2(f), np.log2(list(levels)), list(levels.values())) / 20)
    mag[0] = 0
    same = 1 - wide * 0.85 / (1 + (500 / f) ** 2)
    both, left, right = (mag * np.exp(1j * rng.uniform(0, TAU, len(f))) for _ in range(3))
    x = np.stack([np.fft.irfft(np.sqrt(same) * both + np.sqrt(1 - same) * own, n) for own in (left, right)], 1)
    return x / level(x)


def hiss(n: int, gain, rng: np.random.Generator) -> np.ndarray:
    """One channel of noise with any colour: gain(f) -> factor."""
    m = gain(np.maximum(np.fft.rfftfreq(n, 1 / SR), 10))
    m[0] = 0
    x = np.fft.irfft(m * np.exp(1j * rng.uniform(0, TAU, len(m))), n)
    return x / level(x)


def band(n: int, low: float, high: float, rng: np.random.Generator, wide: float = 1.0) -> np.ndarray:
    """One slice of noise with soft edges, for sounds whose colour changes as they swell and fade."""
    return air(n, {low / 4: -40, low / 2: -16, low: -3, (low * high) ** 0.5: 0, high: -3, high * 2: -16, high * 4: -40}, rng, wide)


# ------------------------------------------------------------------ slow movements, 100 values a second
SLOW = 100


def slowly(seconds: int, every: float, rng: np.random.Generator, low: float = 0.0, high: float = 1.0) -> np.ndarray:
    """drift(), cheaply: a random movement between low and high, `every` seconds from peak to peak."""
    return drift(seconds * SLOW, every * SLOW / SR, rng, low, high)


def fully(v: np.ndarray) -> np.ndarray:
    """A slow movement at the full sample rate."""
    n = len(v) * SR // SLOW
    return np.interp(np.arange(n) * SLOW / SR, np.arange(len(v) + 1), np.append(v, v[0]))


def places(pan: float) -> np.ndarray:
    """How strong a sound at `pan` is on the left and on the right."""
    return np.array([np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)]) * np.sqrt(2)


# ------------------------------------------------------------------ near: grains
def moments(tape: Loop, per_second: float, density: np.ndarray | None = None) -> np.ndarray:
    """Random moments on the tape; density (0..1 over the loop) thins them out."""
    at = np.sort(tape.rng.uniform(0, tape.seconds, tape.rng.poisson(per_second * tape.seconds)))
    return at if density is None else at[tape.rng.random(len(at)) < density[(at * SR).astype(int) % tape.n]]


def strew(tape: Loop, at: np.ndarray, make, send: float = 0.0, ear: float = 0.0003) -> None:
    """Small sounds by the thousand. make(i) -> (grains, gain, pan) for the sounds number i: one row of samples,
    one loudness and one place for each. The far ear hears a sound a little later (`ear` seconds at most)."""
    order = np.argsort(at)
    for k in range(0, len(at), 2048):
        i = order[k : k + 2048]
        grains, gain, pan = make(i)
        start = np.round(at[i] * SR).astype(int)
        base, late, m = start.min(), int(ear * SR) + 1, grains.shape[1]
        span = int(start.max() - base) + m + late
        y, angle = np.empty((span, 2)), (np.clip(pan, -1, 1) + 1) * np.pi / 4
        for c, (w, far) in enumerate(((np.cos(angle), pan), (np.sin(angle), -pan))):
            where = (start - base + np.round(ear * SR * np.clip(far, 0, 1)).astype(int))[:, None] + np.arange(m)
            y[:, c] = np.bincount(where.ravel(), (grains * (w * gain)[:, None]).ravel(), minlength=span)[:span]
        tape.add(y * np.sqrt(2), base / SR, send=send)


def _finish(x: np.ndarray, t: np.ndarray) -> np.ndarray:
    """Close the last quarter of every row softly and give each the same energy."""
    x = x * (0.5 + 0.5 * np.cos(np.pi * np.clip(4 * t / t[-1] - 3, 0, 1)))
    return x / np.sqrt((x**2).sum(1, keepdims=True) + 1e-20)


def puffs(rng: np.random.Generator, centre, width, life, m: int = 256, attack: float = 0.0002) -> np.ndarray:
    """Tiny bursts of noise: centre (Hz), width (octaves), life (seconds)."""
    centre = np.asarray(centre, float)
    width, life = (np.broadcast_to(v, centre.shape)[:, None] for v in (width, life))
    f, t = np.maximum(np.fft.rfftfreq(m, 1 / SR), 20), np.arange(m) / SR
    spec = np.exp(-0.5 * (np.log2(f / centre[:, None]) / (width / 2)) ** 2) * np.exp(1j * rng.uniform(0, TAU, (len(centre), len(f))))
    return _finish(np.fft.irfft(spec, m, axis=1) * np.exp(-t / life) * (1 - np.exp(-(t + 1 / SR) / attack)), t)


def bubbles(radius_mm, rise, m: int = 2048) -> np.ndarray:
    """Air caught under water rings like a bell: small bubbles are high and short, large ones low and longer,
    and the pitch climbs a little as they come up."""
    r = np.asarray(radius_mm, float)[:, None] / 1000
    rise, t = np.broadcast_to(rise, len(r))[:, None], np.arange(m) / SR
    dying = 0.13 / r + 0.0072 * r**-1.5
    return _finish(np.sin(TAU * 3.0 / r * (t + 0.5 * rise * dying * t * t)) * np.exp(-dying * t) * (1 - np.exp(-t / 0.0004)), t)


def spread(rng: np.random.Generator, n: int, power: float = 2.0, most: float = 8.0) -> np.ndarray:
    """Loudness of sounds scattered over the ground around you: many far and faint, few near (at most `most`)."""
    return np.minimum(rng.uniform(1e-9, 1, n) ** (-1 / power), most)


def octaves(rng: np.random.Generator, middle: float, sigma: float, n: int, low: float = 60, high: float = 9000) -> np.ndarray:
    return np.clip(middle * 2 ** rng.normal(0, sigma, n), low, high)


# ------------------------------------------------------------------ rain
def _falling(seconds: int, seed: int, breath: np.ndarray) -> np.ndarray:
    """Rain in the open: countless drops on leaves and ground over a far hush. What makes it rain and not a brook:
    every drop is a tiny broad tick, never a tone, and the low middle stays perfectly smooth. What makes it rain and
    not applause: it is bright."""
    tape = Loop(seconds, seed=seed)
    rng = tape.rng
    far = air(tape.n, {40: -46, 90: -30, 180: -20, 350: -10, 700: -5, 1400: -4.5, 2800: -7.5, 5600: -13, 9000: -21, 15000: -36}, rng)

    def drop(i):
        m = len(i)
        return puffs(rng, octaves(rng, 2080, .78, m, 450, 8500), rng.uniform(1.1, 2.6, m), rng.uniform(.0008, .0038, m), 512, .0003), spread(rng, m, 3.1, 9), rng.uniform(-1, 1, m)

    strew(tape, moments(tape, 3300, breath**1.5), drop, send=.05)
    return loud(highpass(tape.mix(hall(.9, .4, .012, seed=4), .6), 700), 0) + loud(far * breath[:, None], -5.5)


def _breath(n: int, rng: np.random.Generator) -> np.ndarray:
    """Rain never falls quite evenly."""
    return drift(n, 24, rng, .78, 1) * drift(n, 6, rng, .94, 1)


def _drop(r: np.random.Generator, size: float) -> np.ndarray:
    """One drop off the edge of a roof or a window. Into the puddle: a splash, mostly some air pulled under (size in mm),
    a few droplets thrown up; no two alike. Size 0: a dull spat on stone."""
    y, hard = np.zeros(int(.42 * SR)), r.uniform(.5, 1)

    def put(x, at, gain):
        i = int(at * SR)
        part = x[: len(y) - i]
        y[i : i + len(part)] += part * gain

    fleck = lambda: puffs(r, [octaves(r, 3300, .4, 1)[0]], 1.6, .0009, 256)[0]
    if not size:
        put(puffs(r, [octaves(r, 1500, .35, 1)[0]], 2.4, r.uniform(.0018, .0035), 1024, .0003)[0], 0, .75 * hard)
        put(puffs(r, [octaves(r, 480, .25, 1)[0]], 1.0, .007, 2048, .001)[0], .0005, .35 * hard)
        for _ in range(r.poisson(2.5)):
            put(fleck(), r.uniform(.02, .16), r.uniform(.04, .16))
        return y
    put(puffs(r, [octaves(r, 2300, .45, 1)[0]], 2.4, r.uniform(.0012, .003), 1024, .0005)[0], 0, .45 * hard)
    put(puffs(r, [octaves(r, 900, .3, 1)[0]], 1.4, .006, 2048, .001)[0], .001, .3 * hard)
    if r.random() < .72:
        caught, t = size * 2 ** r.normal(0, .2), r.uniform(.005, .022)
        put(bubbles([caught], r.uniform(.03, .3), 4096)[0], t, r.uniform(.35, 1) * hard)
        if r.random() < .3:
            put(bubbles([caught * r.uniform(.6, .9)], r.uniform(.05, .2), 2048)[0], t + r.uniform(.008, .03), r.uniform(.2, .5) * hard)
    for _ in range(r.poisson(2.2)):
        put(bubbles([r.uniform(.7, 1.5)], .15, 1024)[0] if r.random() < .6 else fleck(), r.uniform(.03, .22), r.uniform(.03, .16))
    return y


def rain():
    """Soft rain in a garden, heard from an open window: countless fine drops outside, a soft patter on the leaves close
    by, and drops off the window frame. These fall from three places, each in its own unhurried time: that is what tells
    the ear that this is rain. Scattered here and there at random, the same drops would be a brook."""
    leaves, frame = Loop(116, seed=22), Loop(116, seed=23)
    n, rng, r = leaves.n, leaves.rng, frame.rng
    breath = _breath(n, rng)

    def pat(i):
        m = len(i)
        return puffs(rng, octaves(rng, 2000, .8, m, 350, 6500), rng.uniform(1.1, 2.4, m), rng.uniform(.0008, .004, m), 512, .0005), spread(rng, m, 3, 8), rng.uniform(-1, 1, m)

    strew(leaves, moments(leaves, 2900, breath**1.5), pat, send=.2)
    patter = curve(highpass(leaves.mix(hall(.5, .35, .008, seed=8), .6), 600), lambda f: 1 / np.sqrt(1 + (f / 2600) ** 4))  # soft, without sharp edges
    ground = air(n, {50: -34, 90: -14, 150: -2, 260: 0, 500: -4, 900: -13, 3000: -38}, rng, .8) * breath[:, None]
    for pan, every, size, near in ((-.45, 3.4, 0, .8), (.2, 4.6, 3.2, 1), (.7, 6.3, 0, .65)):  # size as in _drop
        t = r.uniform(0, every)
        while t < 116 - .3 * every:
            frame.add(_drop(r, size), t, near * r.uniform(.45, 1), pan + r.normal(0, .02), send=.4)
            t += every * np.exp(r.normal(0, .2))
    x = loud(_falling(116, 21, breath), 0) + loud(patter, -3) + loud(ground, -12) + touch(frame.mix(hall(1.1, .45, .02, seed=9), .5), 5.5)
    save("rain", master(x, high=7300, tilt=-.8), dict(kind="nature", zh="夜雨", en="Night rain", note="平稳的雨，一直下着", scene="rain"))


def eaves():
    """Under a tiled roof on a wet evening: rain outside, its muffled patter overhead, and along the eaves drops fall, most
    of them into a puddle, some on stone, each of five places in its own unhurried time."""
    seconds = 118
    roof, yard = Loop(seconds, seed=31), Loop(seconds, seed=32)
    n, rng, r = roof.n, roof.rng, yard.rng
    breath = _breath(n, rng)

    def tile(i):
        m = len(i)
        return puffs(rng, octaves(rng, 2100, .8, m, 350, 6500), rng.uniform(1.1, 2.4, m), rng.uniform(.0008, .004, m), 512, .0005), spread(rng, m, 3, 8), rng.uniform(-1, 1, m)

    strew(roof, moments(roof, 2900, breath**1.5), tile, send=.25)
    above = curve(highpass(roof.mix(hall(.45, .3, .006, seed=8), .6), 600), lambda f: 1 / np.sqrt(1 + (f / 2200) ** 4))  # through tiles and boards
    boards = air(n, {50: -30, 90: -10, 150: 0, 260: -1, 450: -4, 900: -14, 3000: -40}, rng, .6) * breath[:, None]
    for pan, every, size, near in ((-.5, 2.9, 3.0, .85), (.15, 3.8, 3.6, 1), (.55, 5.2, 0, .75), (-.8, 6.7, 4.0, .6), (.8, 7.9, 0, .55)):
        pace, t = drift(n, 19, r, .8, 1.25), r.uniform(0, every)
        while t < seconds - .3 * every:
            yard.add(_drop(r, size), t, near * r.uniform(.45, 1), pan + r.normal(0, .02), send=.4)
            if r.random() < .1:  # sometimes a second, smaller one lets go right after
                yard.add(_drop(r, .8 * size), t + r.uniform(.12, .3), near * r.uniform(.2, .5), pan, send=.4)
            t += every * pace[int(t * SR) % n] * np.exp(r.normal(0, .17))
    x = loud(_falling(seconds, 33, breath), 0) + loud(above, -3) + loud(boards, -12) + touch(yard.mix(hall(1.1, .45, .02, seed=9), .5), 6.5)
    save("eaves", master(x, high=7000, tilt=-.8), dict(kind="nature", zh="屋檐雨", en="Rain on the eaves", note="雨打瓦片，檐下水滴一声一声", scene="rain"))


# ------------------------------------------------------------------ water
def waves():
    """A gentle beach at night. Every wave builds, breaks softly from one side to the other, runs up and draws back
    over the sand; the next comes when it comes."""
    seconds = 118
    tape = Loop(seconds, seed=41)
    n, rng = tape.n, tape.rng
    t = np.arange(seconds * SLOW) / SLOW
    #            Hz            swells  fades  strength  drawing back (thin and bright)
    colours = (((90, 240),     1.7,    2.1,   .38,      .00),
               ((240, 600),    1.8,    2.9,   .84,      .03),
               ((600, 1500),   2.0,    3.8,   1.00,     .28),
               ((1500, 3800),  2.3,    4.6,   .56,      .58),
               ((3800, 8000),  2.6,    5.0,   .23,      .30))
    crests = ((2.0, .76), (16.0, .9), (28.2, 1), (39.6, .70), (53.6, .96), (66.2, .82), (76.4, .66), (91.0, 1), (106.0, .8))
    ripples = ((10.2, .26), (47.4, .3), (85.0, .27), (112.6, .24))  # small ones that hardly break
    swells = np.zeros((len(colours), len(t), 2))
    for at, size in crests + ripples:
        side, tempo = rng.choice([-1, 1]), rng.uniform(.9, 1.15) * (.7 + .3 * size)
        for k in range(7):  # the crest falls over piece by piece along the shore
            pan, gain, own = side * (-.75 + 1.5 * k / 6), size * rng.uniform(.55, 1), tempo * rng.uniform(.85, 1.2)
            u = ((t - at - (.5 * k + rng.uniform(-.2, .3)) * tempo + 5) % seconds - 5) / own
            v = np.maximum(u, 0)
            coming = np.where(u < 0, np.clip((u + 4) / 4, 0, 1) ** 2, np.exp(-v / 1.2))
            going = np.sin(np.pi * np.clip((u - 3.3) / 5.6, 0, 1) ** .75) ** 2
            for b, (_, swell_, fades, strength, back) in enumerate(colours):
                breaking = 1.9 * (1 - np.exp(-((v / swell_) ** 1.7))) * np.exp(-((v / fades) ** 1.3))
                swells[b] += (gain * (strength * (breaking + .24 * coming * (b < 3)) + back * going))[:, None] * places(pan)
    x = np.zeros((n, 2))
    for b, ((low, high), *_) in enumerate(colours):
        water = band(n, low, high, rng)
        for c in (0, 1):  # foam boils: it is never smooth
            x[:, c] += water[:, c] * fully(swells[b, :, c] * slowly(seconds, .5, rng, .62, 1.28) * slowly(seconds, .2, rng, .85, 1.1))
    foam = swells[3].mean(1) / swells[3].mean(1).max()
    strew(tape, moments(tape, 2600, fully(np.roll(foam, 80)) ** 1.3), lambda i: (puffs(rng, octaves(rng, 3400, .5, len(i), 1500, 7000), 1.3, rng.uniform(.0005, .0015, len(i))), spread(rng, len(i), 2.6, 4), rng.uniform(-1, 1, len(i))))
    far = air(n, {50: -26, 100: -11, 200: -4, 400: -4, 800: -8.5, 1600: -15, 3200: -23, 8000: -40}, rng) * fully(slowly(seconds, 9, rng, .72, 1))[:, None]
    x = ride(loud(x, 0) + loud(tape.dry, -19) + loud(far, -3.6), .5)
    save("waves", master(x, high=6500, tilt=-.8), dict(kind="nature", zh="海浪", en="Slow waves", note="慢慢上来，又慢慢退回去", scene="sea"))


def stream():
    """A small brook over stones: several little falls, each murmuring in its own voice."""
    tape = Loop(114, seed=51)
    n, rng = tape.n, tape.rng
    when, size, gain, pan = [], [], [], []
    # (pan, nearness, bubble size in mm, gulps per second)
    for side, near, mm, rate in ((-.8, .6, 2.0, 3.1), (-.5, .9, 2.8, 2.3), (-.2, .8, 1.7, 4.0), (.05, 1, 3.4, 1.7), (.35, .85, 2.3, 2.9), (.6, .7, 1.5, 4.4), (.85, .6, 2.6, 2.5)):
        for c in moments(tape, 1.3 * rate, drift(n, 6, rng, .2, 1)):
            k = 2 + rng.poisson(5)  # air goes under in small gulps
            when.append(c + np.cumsum(rng.exponential(.028, k)))
            size.append(mm * 2 ** (rng.normal(0, .3) + np.cumsum(rng.normal(-.04, .22, k))))
            gain.append(near * rng.uniform(.3, 1) * spread(rng, k, 2.5, 2.6))
            pan.append(side + rng.normal(0, .06, k))
    m = rng.poisson(1100 * tape.seconds)  # the fine, even sparkle of small bubbles everywhere
    when.append(rng.uniform(0, tape.seconds, m)), size.append(1.15 * 2 ** rng.normal(0, .5, m))
    gain.append(.16 * spread(rng, m, 2.2, 6)), pan.append(rng.uniform(-1, 1, m))
    when, size, gain, pan = np.concatenate(when) % tape.seconds, np.clip(np.concatenate(size), .55, 7), np.concatenate(gain), np.concatenate(pan)
    strew(tape, when, lambda i: (bubbles(size[i], rng.uniform(0, .12, len(i))), gain[i] * (size[i] / 2) ** .5, pan[i]), send=.12)
    rush = air(n, {90: -34, 180: -22, 350: -12, 700: -6, 1400: -4, 2800: -6, 5600: -10, 11000: -22}, rng) * drift(n, 7, rng, .8, 1)[:, None]
    x = loud(tape.mix(hall(.7, .4, .01, seed=5), .6), 0) + loud(rush, -6)
    save("stream", master(x, high=7000, tilt=-1.2), dict(kind="nature", zh="溪水", en="Stream", note="浅浅的，绕过石头", scene="stream"))


# ------------------------------------------------------------------ night
# eddies in the air: (how deep the speed falls, seconds from one to the next)
STILL = ((.30, 23), (.22, 8.0), (.20, 3.2), (.16, 1.4), (.10, .6))


def _turbulence(seconds: int, rng: np.random.Generator, eddies) -> np.ndarray:
    """The speed of the wind: eddies of every size on top of each other, so that it never swings in a rhythm like waves."""
    v = 1.0
    for deep, size in eddies:
        v = v * slowly(seconds, size, rng, 1 - deep, 1)
    return v / np.percentile(v, 99)


def _passing(gust: np.ndarray, pan: float) -> np.ndarray:
    """A gust comes from the left and takes a while to cross."""
    return np.roll(gust, int((pan + 1) * .7 * SLOW))


def _sough(seconds: int, rng: np.random.Generator, gust: np.ndarray, eddies, height: float, wide: float, blur: float, force: float) -> np.ndarray:
    """A light breeze: air that whispers around twigs, at a pitch that climbs and sinks with its speed. Five places from
    left to right, each around its own height (Hz). wide, blur (octaves): how vague its pitch is; force: how much louder
    it gets with the speed."""
    n, tones = seconds * SR, 140 * 2 ** (np.arange(11) / 2.5)
    power, x = np.zeros((len(tones), len(gust), 2)), np.zeros((n, 2))
    for pan in np.linspace(-.8, .8, 5):
        v, own = .3 * _passing(gust, pan) + .7 * _turbulence(seconds, rng, eddies), height * 2 ** rng.uniform(-.35, .35)
        v = v / np.median(v)
        power += (np.exp(-.5 * (np.log2(tones[:, None] / (own * v**1.2)) / wide) ** 2) * v**force)[:, :, None] ** 2 * places(pan) ** 2
    for k, tone in enumerate(tones):
        colour = lambda f: np.sqrt(1000 / f) * np.exp(-.5 * (np.log2(f / tone) / blur) ** 2)
        both = hiss(n, colour, rng)
        for c in (0, 1):
            x[:, c] += (.6 * both + .8 * hiss(n, colour, rng)) * fully(np.sqrt(power[k, :, c]))
    return x


def _strokes(rng: np.random.Generator, pitch: np.ndarray, wing: float, m: int = 1024) -> np.ndarray:
    """Strokes of a cricket's wings: short pure tones that open quickly, close slowly and sink a little."""
    t = np.arange(m) / SR
    u = np.clip(t / wing, 0, 1)
    shape = np.where(u < .3, np.sin(np.pi / 2 * u / .3) ** 2, np.cos(np.pi / 2 * (u - .3) / .7) ** 1.5)
    return shape * np.sin(TAU * pitch[:, None] * (1.01 * t - .01 * t * t / wing) + rng.uniform(0, TAU, (len(pitch), 1)))


def _chirps(tape: Loop, spans, pitch: float, strokes: tuple[int, int], fast: float, often: float, gain: float, pan: float, send: float, wing: float = .017) -> None:
    """One cricket: `strokes` wing beats (`fast` per second) make a chirp, `often` chirps come per second, at a pace that
    wanders a little, so that two crickets never tick together like clocks. It sings during the spans (from, seconds)
    and begins and ends each of them shyly."""
    r, when, loudness = tape.rng, [], []
    for at, long in spans:
        t = 0.0
        while t < long:
            k = np.arange(r.integers(strokes[0], strokes[1] + 1))
            when.append(at + t + k / fast * (1 + r.normal(0, .01)))
            loudness.append(r.uniform(.8, 1) * (.5 + .5 * np.minimum(1, (k + 1) / 2.5)) * np.clip(min(t, long - t) / 4 + .12, 0, 1))
            t += 1 / often * (1 + .12 * np.sin(TAU * t / 11 + pan * 9) + r.normal(0, .07))
    when, loudness = np.concatenate(when) % tape.seconds, np.concatenate(loudness) * gain
    strew(tape, when, lambda i: (_strokes(r, pitch * (1 + r.normal(0, .002, len(i))), wing), loudness[i], np.full(len(i), pan)), send=send)


def _hoot(rng: np.random.Generator, f0: float, seconds: float = .49) -> np.ndarray:
    """One call of a far owl: short, round and hollow, a little higher in the middle, dying away softly."""
    n = int(seconds * SR)
    u = np.arange(n) / n
    f = f0 * (1 + .077 * np.sin(np.pi * np.minimum(1, 1.4 * u)) ** 2 - .02 * np.clip((u - .6) / .4, 0, 1) ** 2) * (1 + .003 * drift(n, .08, rng, -1, 1))
    p = TAU * np.cumsum(f) / SR
    breath = curve(noise(n, -3, rng, 1), lambda q: np.exp(-.5 * (np.log2(q / f0) / .6) ** 2))
    return (np.sin(p) + .1 * np.sin(2 * p + .4) + .05 * np.sin(3 * p) + .057 * breath / level(breath)) * swell(n, .04, .24)


def _croak(rng: np.random.Generator, seconds: float, pulses: float = 42) -> np.ndarray:
    """A pond frog: a row of soft pulses in a throat."""
    n, m = int(seconds * SR), 1500
    x, s = np.zeros(n + m), np.arange(m) / SR
    grain = np.sin(TAU * 850 * s) * np.exp(-s / .006) + .3 * np.sin(TAU * 1900 * s) * np.exp(-s / .004)
    for at in np.cumsum(rng.normal(1 / pulses, .0007, int(seconds * pulses) - 1)):
        x[int(at * SR) : int(at * SR) + m] += grain * rng.uniform(.8, 1.1)
    return x[:n] * swell(n, .05, .1)


def night():
    """A warm summer night in the country: a few crickets in the grass here and there, many more far off, a breath of
    air, now and then frogs from a distant pond, and twice an owl; the second time another one answers."""
    seconds = 120
    grass, field, beyond = Loop(seconds, seed=61), Loop(seconds, seed=62), Loop(seconds, seed=63)
    n, rng, r = grass.n, grass.rng, beyond.rng
    # near: (pan, gain, Hz, strokes per chirp, strokes per second, chirps per second, when it sings)
    for pan, gain, pitch, strokes, fast, often, spans in ((-.6, 1, 4180, (3, 4), 27, 1.75, [(1, 33), (47, 36), (94, 22)]), (.5, .85, 4480, (4, 5), 30, 1.35, [(18, 36), (68, 33), (106, 20)]),
                                                         (.85, .6, 3850, (3, 3), 25, 2.2, [(32, 27), (78, 34)]), (-.2, .45, 3520, (2, 3), 25, 1.1, [(8, 40), (62, 44)])):
        _chirps(grass, spans, pitch, strokes, fast, often, gain, pan, send=.5)
    for k in range(18):  # far: a whole field of them, melted together by the distance
        spans, t = [], rng.uniform(0, 12)
        while t < seconds:
            spans.append((t, long := rng.uniform(14, 34)))
            t += long + rng.uniform(2, 8)
        strokes, often = ((3, 5), rng.uniform(1.2, 2.3)) if k % 3 else ((18, 40), rng.uniform(.4, .7))
        _chirps(field, spans, 4330 * 2 ** rng.normal(0, .09), strokes, rng.uniform(25, 31), often, rng.uniform(.3, 1), rng.uniform(-1, 1), send=.8)
    shimmer = air(n, {1500: -60, 2900: -24, 3600: -6, 4200: 0, 4900: -6, 6000: -24, 12000: -60}, rng) * fully(slowly(seconds, .4, rng, .7, 1) * slowly(seconds, 14, rng, .6, 1))[:, None]
    for at, side, pitch, gain in ((37.0, -.45, 435, 1), (39.8, -.45, 433, .9), (42.8, -.45, 436, .95), (92.0, .4, 437, .9), (94.9, .4, 435, .95), (96.6, -.7, 487, .5), (99.8, .4, 434, .85), (101.7, -.7, 485, .45)):
        beyond.add(_hoot(r, pitch), at, gain, side, send=.5)
    for at, side in ((11, .7), (58, -.75), (112, .6)):
        for k in range(r.integers(4, 7)):
            beyond.add(_croak(r, r.uniform(.22, .34)), at + k * r.uniform(.9, 1.2), .3 * r.uniform(.6, 1), side + r.normal(0, .08), send=.8)
    open_air = hall(1.1, .35, .02, seed=6)
    breeze = highpass(_sough(seconds, rng, _turbulence(seconds, rng, STILL), STILL, 430, .6, .8, .8), 220, 3)
    ground = air(n, {40: -22, 75: -6, 130: 0, 230: -3, 480: -13, 1200: -27, 4000: -50}, rng, .7)
    x = loud(breeze, 0) + loud(ground, -20) + loud(grass.mix(open_air, .7), -8.5) + touch(beyond.mix(hall(.8, .3, .05, seed=7), .25), 1)
    x += loud(field.mix(open_air, .8), -17.5) + loud(shimmer, -20)  # faint: louder, and single crickets drown in it
    save("night", master(x, high=7500, tilt=-.5), dict(kind="nature", zh="夏夜虫鸣", en="Summer night", note="远远近近的虫声，一整夜", scene="night"))


# ------------------------------------------------------------------ indoors
def fire():
    """A low fire in the hearth: the flame flutters quietly, the wood ticks and crackles in small irregular flurries,
    and now and then something gives way inside it, deep and dull."""
    tape, logs = Loop(116, seed=81), Loop(116, seed=82)
    n, rng = tape.n, tape.rng
    flicker = drift(n, .30, rng, .90, 1) * drift(n, .12, rng, .9, 1) * drift(n, 3.5, rng, .75, 1) * drift(n, 15, rng, .8, 1)
    flame = air(n, {18: -30, 38: -17, 72: -5, 130: -1, 340: 0, 680: -7, 1360: -17, 2720: -27, 8000: -54}, rng, .5) * flicker[:, None]
    embers = air(n, {400: -30, 900: -14, 2000: -5, 4000: -1, 7000: -4, 11000: -16}, rng) * (drift(n, 6, rng, .5, 1) * drift(n, .4, rng, .8, 1))[:, None]
    mood = drift(n, 12, rng, .3, 1)  # it falls almost silent for a while, then talks again
    when, gain, pan = [], [], []
    for c in moments(tape, 1.4, mood):  # one crack sets off a few more
        k = 1 + rng.geometric(.15)
        when.append(c + np.cumsum(np.exp(rng.normal(np.log(.058), 1.3, k))))
        gain.append(spread(rng, k, 2.6, 4) * rng.uniform(.3, 1) * np.linspace(1, .5, k))
        pan.append(rng.normal(0, .35) + rng.normal(0, .08, k))
    more = moments(tape, 30, mood)
    when.append(more), gain.append(.35 * spread(rng, len(more), 2.6, 6)), pan.append(rng.normal(0, .4, len(more)))
    when, gain, pan = np.concatenate(when) % tape.seconds, np.concatenate(gain), np.clip(np.concatenate(pan), -.9, .9)
    strew(tape, when, lambda i: (puffs(rng, octaves(rng, 2700, .5, len(i), 600, 7000), rng.uniform(1.2, 2.1, len(i)), rng.uniform(.0011, .003, len(i)), 1024, .0004), gain[i], pan[i]), send=.2)
    strew(logs, moments(logs, .35), lambda i: (puffs(rng, octaves(rng, 260, .4, len(i)), .9, rng.uniform(.010, .022, len(i)), 4096, .002), spread(rng, len(i), 2, 3), rng.normal(0, .3, len(i))), send=.3)
    room = hall(.5, .35, .008, seed=3)
    x = loud(flame, 0) + loud(embers, -22) + touch(tape.mix(room, .6), -3) + touch(logs.mix(room, .6), -5)
    save("fire", master(x, low=50, high=6500, tilt=-.4), dict(kind="nature", zh="炉火", en="Fireplace", note="木柴慢慢烧着，偶尔噼啪一声", scene="fire"))


def train():
    """Lying in a sleeping carriage at night. The rolling itself is the sound: a deep, steady hum in which the turning
    wheels can hardly be felt, and it swells for a moment, two and two, where the wheels pass a joint and bounce on the
    track. On some stretches the joints are nearly closed and the beats grow faint."""
    seconds, rail, axles = 120, 25.0, 2.4  # metres
    n, rng = seconds * SR, np.random.default_rng(91)
    knocks = Loop(seconds, seed=92)
    way = np.cumsum(16.8 * fully(slowly(seconds, 40, rng, .95, 1.05))) / SR
    rails = round(way[-1] / rail)
    way *= rails * rail / way[-1]  # a whole number of rails, so that the loop closes
    joint = np.minimum(np.exp(rng.normal(-.05, .3, rails)), 1.2)
    for first, last in ((8, 13), (26, 30), (43, 50), (62, 68)):
        joint[first:last] *= .4
    own = 860 * 2 ** rng.normal(0, .3, rails)  # no two joints sound alike
    hits = np.zeros(n)
    # the wheels under us, those of the next carriage, and the far end of our own
    for behind, near, pan in ((0, 1, -.1), (axles, .85, -.1), (7.6, .42, .25), (7.6 + axles, .36, .25), (-18.2, .28, -.3), (-18.2 + axles, .24, -.3)):
        for k in range(rails):
            at = int(np.searchsorted(way, (k * rail + behind + 7.5) % (rails * rail))) % n  # + 7.5: the loop closes between two joints
            force = near * joint[k] * rng.uniform(.8, 1.15)
            hits[at] += force
            knocks.add(puffs(rng, [own[k]], 1.5, .006, 2048, .0014)[0], at / SR, force, pan, send=1)
    which = np.minimum((way / rail).astype(int), rails - 1)
    rough = np.maximum(.3, lowpass(np.exp(rng.normal(0, .12, rails))[which], 5))  # every rail sounds a little different
    turns = lambda metres, wander, slow: np.sin(TAU * round(way[-1] / metres) * way / way[-1] + wander * fully(slowly(seconds, slow, rng, -1, 1)))
    hum = (1 + .06 * turns(.57, 1.2, .5)) * (1 + .12 * turns(2.87, 1.5, 4) * fully(slowly(seconds, 2.5, rng, .2, 1))) * rough * fully(slowly(seconds, 3, rng, .86, 1))
    x, s, spectrum = 0, np.arange(SR) / SR, np.fft.rfft(hits)
    for b, ((low, high), db) in enumerate((((50, 110), -7), ((110, 260), 0), ((260, 620), -6.5), ((620, 1500), -11), ((1500, 3800), -10.5))):
        bounce = (1 - np.exp(-s / .013)) * np.exp(-s / (.075 * 2 ** (-.2 * (b - 1)))) * (.7 + .3 * (.5 + .5 * np.cos(TAU * 70 * s)) ** 1.5)
        swelling = np.fft.irfft(spectrum * np.fft.rfft(bounce / bounce.max(), n), n)
        x = x + band(n, low, high, rng, .7) * (hum * (1 + .7 * swelling))[:, None] * 10 ** (db / 20)
    sway = np.sin(TAU * round(.6 * seconds) * np.arange(n) / n + 1.5 * fully(slowly(seconds, 9, rng, -1, 1))) * fully(slowly(seconds, 8, rng, .3, 1))
    x = loud(x, 0) * np.stack([1 + .08 * sway, 1 - .08 * sway], 1)
    carriage = hall(.45, .3, .008, seed=2)
    x = x + .35 * in_room(x, carriage) + touch(knocks.mix(carriage, .6), -3.5)
    save("train", master(x, low=48, high=4700, tilt=-.8), dict(kind="nature", zh="夜车", en="Night train", note="躺在卧铺上，车轮轻轻碾过铁轨", scene="train"))


def hush():
    """Nothing happens: one smooth dark breath of air, like the cabin of an aeroplane at night. It falls by an even
    4.5 dB per octave, which reminds the ear of nothing in particular: no sea, no wind."""
    n, rng = 100 * SR, np.random.default_rng(101)
    x = air(n, {35: -32, 63: -12.5, 90: -4.5, 130: -.6, 180: -2.1, 4000: -22.2, 5600: -27, 8000: -35, 14000: -55}, rng, .6)
    save("hush", master(x, high=7000), dict(kind="nature", zh="低沉白噪", en="Low hush", note="平平的一片，什么都不发生", scene=""))


ALL = ["rain", "eaves", "waves", "stream", "night", "fire", "train", "hush"]
if __name__ == "__main__":
    import sys
    for name in sys.argv[1:] or ALL:
        globals()[name]()
