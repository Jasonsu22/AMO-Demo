"""Pieces for piano, electric piano, strings, voices and two without any players.

    python keys.py                 every piece
    python keys.py choir stars     only these

The instruments follow what happens in the real ones: a tine in front of its magnet, a bow on a string
that sits on one particular wooden body, a throat that changes its shape. Strings and singers are
calculated one person at a time and then seated in a room.
"""
from concurrent.futures import ThreadPoolExecutor
from itertools import product

from scipy import fft

from synth import *

CR, STEP = 441, 50  # movements (pitch, bow, breath) are drawn 441 times a second; players sound at 22050 Hz
HALF = CR * STEP


# ------------------------------------------------------------------ tools
def db(x):
    return 10 ** (x / 20)


def spectrum(x):
    return fft.rfft(x, axis=0, workers=2)


def signal(X, n: int):
    return fft.irfft(X, n, axis=0, workers=2)


def ride(x: np.ndarray, ratio: float = 1.6, seconds: float = 1.2, most: float = 5.0) -> np.ndarray:
    """A hand on the fader: brings loud and quiet passages nearer to each other. Slow, looks ahead, circular."""
    n, w = len(x), int(seconds * SR)
    win = np.zeros(n)
    win[:w] = np.hanning(w)
    win = np.roll(win / win.sum(), -w // 2)
    power = np.maximum(signal(spectrum((x**2).sum(1)) * spectrum(win), n), 0)
    move = -10 * (1 - 1 / ratio) * np.log10(power / power.mean() + 1e-4)
    return x * db(most * np.tanh(move / most))[:, None]


def give_way(x: np.ndarray, ratio: float = 2.0, back: float = 5.0) -> np.ndarray:
    """The same for struck notes: the hand goes down in the instant of the stroke and comes back while the notes ring (`back` dB a second at
    most), so that nothing is pulled away before the next stroke. Circular."""
    power = np.maximum(smooth((x**2).sum(1).reshape(-1, SR // CR).mean(1), 0.05), 0)
    loud = 10 * np.log10(power / power.mean() + 1e-5)
    for j in 2 ** np.arange(12):  # how loud it is, or what is left of the last stroke
        loud = np.maximum(loud, np.roll(loud, j) - back * j / CR)
    move = smooth((1 / ratio - 1) * loud, 0.05)
    return x * db(np.interp(np.arange(len(x)) / (SR // CR), np.arange(len(move) + 1), np.append(move, move[0])))[:, None]


def narrow(x: np.ndarray, side: float) -> np.ndarray:
    """Less difference between the channels, so that little is lost on one loudspeaker."""
    mid, s = x.mean(1), (x[:, 0] - x[:, 1]) / 2 * side
    return np.stack([mid + s, mid - s], 1)


def hold_to(x: np.ndarray, seconds: float, lift: float) -> np.ndarray:
    """Lets a note ring for `seconds`, then lays the damper (or a finger) on it."""
    k = int(max(0.0, seconds) * SR)
    x = x[: k + int(8 * lift * SR)].copy()
    if k < len(x):
        g = np.exp(-np.arange(len(x) - k) / SR / lift)
        x[k:] *= g if x.ndim == 1 else g[:, None]
    return x


def wander(n: int, seconds: float, rng: np.random.Generator, low: float = 0.0, high: float = 1.0) -> np.ndarray:
    """Like drift(), but rounder: takes about `seconds` to come and go, and spends most of its time on the way."""
    length = n / SR
    grid = np.arange(int(length * 20)) / 20
    x = sum(rng.standard_normal() / k**0.3 * np.sin(TAU * k / length * grid + rng.uniform(0, TAU)) for k in range(1, int(length / seconds * 1.5) + 3))
    x = 0.5 + 0.5 * np.tanh(0.9 * x / x.std())
    return low + (high - low) * np.interp(np.arange(n) / SR, np.append(grid, length), np.append(x, x[0]))


# ------------------------------------------------------------------ rooms
@lru_cache(maxsize=8)
def space(decay: tuple, build: float = 0.05, delay: float = 0.04, seed: int = 0) -> np.ndarray:
    """A very large diffuse room. decay: ((Hz, seconds until 60 dB down), ...); build: how slowly it fills with sound."""
    rng = np.random.default_rng(seed)
    n = fft.next_fast_len(int((max(s for _, s in decay) * 1.1 + delay) * SR))
    t, f, out = np.arange(n) / SR, np.maximum(fft.rfftfreq(n, 1 / SR), 1), np.zeros((n, 2))
    for centre in 2 ** np.arange(5.2, 13.6, 0.4):
        mask = np.exp(-0.5 * (np.log2(f / centre) / 0.24) ** 2)
        a, b = (signal(spectrum(rng.standard_normal(n)) * mask, n) for _ in range(2))
        alike = 0.85 / (1 + (centre / 260) ** 2)  # long waves reach both ears alike
        env = np.exp(-6.91 * t / np.interp(np.log2(centre), np.log2([h for h, _ in decay]), [s for _, s in decay]))
        out += np.stack([a, alike * a + np.sqrt(1 - alike**2) * b], 1) * env[:, None]
    out *= ((1 - np.exp(-((t / build) ** 1.5))) * swell(n, 0, 0.5))[:, None]
    out = np.roll(out, int(delay * SR), axis=0)
    out[: int(delay * SR)] = 0
    return out / np.sqrt((out**2).sum(0).mean())


def stage(source, size, ears, wall: float = 0.80, reach: float = 0.11, dull: float = 4200, seed: int = 0) -> np.ndarray:
    """What two microphones hear of somebody at `source` (metres): the direct sound and the first echoes of the walls."""
    rng, size, source = np.random.default_rng(seed), np.array(size, float), np.array(source, float)
    cells = np.array(np.meshgrid(*[np.arange(-3, 4)] * 3, indexing="ij")).reshape(3, -1).T
    n, by_hits = int((reach + 0.03) * SR), np.zeros((8, int((reach + 0.03) * SR) + 2, 2))
    first = min(np.linalg.norm(source - np.array(e)) for e in ears)
    look = np.array([[-0.5, 1, 0], [0.5, 1, 0]]) / np.sqrt(1.25)
    for q in product((0, 1), repeat=3):
        hits = (np.abs(cells - q) + np.abs(cells)).sum(1)
        image = (1 - 2 * np.array(q)) * source + 2 * cells * size
        image += rng.normal(0, 0.12, image.shape) * np.minimum(hits, 3)[:, None]  # no wall is a mirror
        for c, ear in enumerate(ears):
            ray = image - np.array(ear)
            far = np.linalg.norm(ray, axis=1)
            gain, when = wall**hits / far * first * (0.62 + 0.38 * (ray @ look[c]) / far), (far - first) / 343 * SR
            ok = (when < reach * SR) & (hits < 8)
            i = when[ok].astype(int)
            np.add.at(by_hits, (hits[ok], i, c), gain[ok] * (1 - when[ok] + i))
            np.add.at(by_hits, (hits[ok], i + 1, c), gain[ok] * (when[ok] - i))
    out = by_hits[0] + sum(lowpass(by_hits[h], dull / h**0.5, 1) for h in range(1, 8))
    return out * np.interp(np.arange(n + 2) / SR, [reach / 3, reach], [1, 0])[:, None]


def place(x: np.ndarray, room: np.ndarray) -> np.ndarray:
    """A player (mono, half rate) heard through a stereo room response, at the full rate."""
    n, X, h = 2 * len(x), np.zeros(len(x) + 1, complex), np.zeros((2 * len(x), 2))
    X[: len(x) // 2] = 2 * spectrum(x)[: len(x) // 2]
    h[: min(n, len(room))] = room[:n]
    return np.stack([signal(X * spectrum(h[:, c]), n) for c in (0, 1)], 1)


# ------------------------------------------------------------------ an upright piano with the felt down
_BOARD = peaks((98, 3, 0.45), (140, -2.5, 0.35), (185, 3, 0.4), (245, -1.5, 0.3), (320, 2, 0.4), (470, -2, 0.4), (640, 1.5, 0.4), (980, -2, 0.5))


@lru_cache(maxsize=None)
def _upright(m: float, bucket: int, seconds: float = 15.0) -> np.ndarray:
    v, f0, t = bucket / 10, hz(m), clock(seconds)
    rng, x = np.random.default_rng(int(m * 13)), np.zeros((len(t), 2))
    stiff = np.exp(0.0926 * m - 13.64) + np.exp(-0.0847 * m - 5.82)
    lean = np.clip((m - 60) / 40, -0.55, 0.6)
    for k in range(1, 40):
        f = k * f0 * np.sqrt((1 + stiff * k * k) / (1 + stiff))
        if f > 5000:
            break
        # where the hammer meets the string, how dull its felt is, what the board lets out
        a = (abs(np.sin(np.pi * k / (8.3 + max(0, m - 60) * 0.12))) + 0.22) / (1 + (f / (280 + 400 * v)) ** 2.5)
        a *= float(_BOARD(np.array(f))) / np.sqrt(1 + (72 / f) ** 4) * db(rng.normal(0, 1.5))
        # first the strings of a note push the board together, then they fall out of step and sing on, quieter and longer
        prompt = min(17, 9.5 * 2 ** (-(m - 58) / 20)) / (1 + ((f - f0) / 1500) ** 1.2) * rng.uniform(0.85, 1.2)
        rise, onset = 0.004 + 0.010 * (1 - v) + 0.35 / f0, int(0.2 * SR)
        pan, turn = np.clip(lean + rng.normal(0, 0.25), -0.9, 0.9), rng.normal(0, 0.15 + 0.35 * min(1, f / 1500)) / 2
        p = rng.uniform(0, TAU)
        for life, loud, pitch, q in ((prompt, a, f, p), (prompt * rng.uniform(2.4, 3.4), a * db(-rng.uniform(7, 11)), f + rng.normal(0, 0.10) * k**0.5, p + rng.normal(0, 0.5))):
            u = t[: int(1.3 * life * SR)]
            env = loud * np.exp(-6.91 * u / life)
            env[:onset] *= 1 - np.exp(-((u[:onset] / rise) ** 1.7))
            for c, s in ((0, -1), (1, 1)):
                x[: len(u), c] += np.sqrt(1 + s * pan * 0.8) * env * np.sin(TAU * pitch * u + q + s * turn)
    x *= swell(len(x), 0, 2.0)[:, None]
    return x / np.sqrt((x[: int(0.5 * SR)] ** 2).sum(1).mean())


def _knock(rng: np.random.Generator) -> np.ndarray:
    """The key reaching its bed and the hammer falling back: a small dull tap in the wood."""
    t = clock(0.35)
    x = sum(a * np.sin(TAU * f * rng.uniform(0.95, 1.05) * t + rng.uniform(0, TAU)) * np.exp(-t / life) for f, a, life in ((112, 0.8, 0.035), (205, 1, 0.026), (345, 0.7, 0.018), (610, 0.3, 0.010)))
    puff = lowpass(np.pad(rng.standard_normal(len(t)) * np.exp(-t / 0.012), (0, 1024)), 900, 1)[: len(t)]
    x = x * (1 - np.exp(-t / 0.003)) + puff * 0.5
    return x / np.sqrt(np.mean(x[: int(0.1 * SR)] ** 2))


def upright(tape: Loop, note, velocity: float, at: float, hold: float, send: float = 0.3, lift: float = 0.16) -> None:
    """One key, held (or pedalled) for `hold` seconds."""
    v = float(np.clip(velocity, 0.05, 1))
    loud, m = 0.1 * db(-17 * (1 - v)), midi(note)
    tape.add(hold_to(_upright(m, int(round(v * 10))), hold, lift), at, loud, send=send)
    tape.add(_knock(tape.rng), at - 0.012, loud * db(-27 + 7 * (1 - v)), pan=float(np.clip((m - 60) / 40, -0.5, 0.5)), send=send)


@lru_cache(maxsize=1)
def _open_strings(seconds: float = 7.0) -> np.ndarray:
    """All the other strings of a piano answering softly while the pedal is down."""
    rng, t = np.random.default_rng(3), clock(seconds)
    x = np.zeros((len(t), 2))
    for m, k in product(range(33, 85), range(1, 6)):
        f = hz(m) * k
        if f < 2600:
            p, turn = rng.uniform(0, TAU), rng.normal(0, 0.35)
            env = k**-0.5 * (f / 200) ** -0.3 * np.exp(-6.91 * t * (1 + f / 1300) / (0.8 * seconds))
            x += np.stack([np.sin(TAU * f * t + p - turn), np.sin(TAU * f * t + p + turn)], 1) * env[:, None]
    x *= (1 - np.exp(-t / 0.03))[:, None]
    return x / np.sqrt((x**2).sum(0).mean())


def moonlight():
    """Felt piano, D flat major, 40 slow bars. The left hand rocks, the right hand says little."""
    left = {"Db": "Db2 Ab2 F3 Ab3", "Db9": "Db2 Ab2 Eb3 F3", "Ab/C": "C2 Ab2 Eb3 Ab3", "Bbm": "Bb1 F2 Db3 Ab3", "Gb": "Gb2 Db3 F3 Bb3", "Db/F": "F2 Db3 Ab3 Db4",
            "Ebm": "Eb2 Bb2 Gb3 Db4", "Absus": "Ab2 Eb3 Gb3 Bb3", "Gbm": "Gb2 Db3 Eb3 A3", "Db/Ab": "Ab2 F3 Ab3 Db4"}
    # chord: right hand as eighth of the bar + note, each "-" a little softer. Four-bar phrases: one speaks, one answers.
    song = """
    Db9: 3Ab4 | Ab/C: 0Eb5 | Bbm: 0Db5 4C5- | Gb: 0Bb4 5F4- | Db/F: 2Ab4 4Bb4- | Ebm: 0Db5 5Bb4- | Absus: 2Bb4 5Ab4- | Db: 1F4
    Db9: 3Ab4 6C5- | Ab/C: 0Eb5 4F5- | Bbm: 0F5 4Db5- | Gb: 1Eb5- 4Db5 | Db/F: 1Ab4 | Ebm: 0Gb4 3Bb4 | Absus: 0Db5 4C5- | Db: 1Ab4
    Gb: 0Bb4- 2Db5 4F5 | Db/F: 1Eb5 5Db5- | Ebm: 0F5 4Db5- | Bbm: 1C5 5Ab4- | Gb: 1Db5 5Bb4- | Gbm: 0Eb5 4Db5- | Db/Ab: 1Ab4 5F4- | Absus: 4Bb4-
    Db9: 3Ab4 3F4- | Ab/C: 0Eb5 0Ab4- | Bbm: 0Db5 0F4- 4C5- | Gb: 0Bb4 0Db4- | Db/F: 3Ab4- | Ebm: 0Db5 0Gb4- 5Bb4- | Absus: 2Bb4 5Ab4- | Db: 1F4
    Gb: 2Db5- 5Bb4- | Db/F: 2Ab4 | Ebm: 1Gb4 5Bb4- | Db9: 1Ab4- | Gb: 2Db5- | Gbm: 2Db5 | Db: 2Ab5-- | Db9:"""
    bars = [bar.split(":") for bar in song.strip().replace("\n", "|").split("|")]
    bars = [(left[name.strip()].split(), tune) for name, tune in bars]
    tape, count = Loop(180, seed=5), len(bars)
    rng = tape.rng
    # time breathes: a little forward in the middle of a phrase, back at its end
    pace = np.array([1, 0.97, 0.97, 1.03, 0.98, 0.97, 1.02, 1.09] * 5) * rng.normal(1, 0.012, count)
    pace[-2:] *= 1.06, 1.12
    pace *= tape.seconds / pace.sum()
    start = np.cumsum(pace) - pace
    rock = [((0, 0, 0.34), (1, 1, 0.22), (2, 2, 0.25), (3, 3, 0.20), (5, 2, 0.18), (6, 1, 0.15)), ((0, 0, 0.33), (1, 1, 0.22), (2, 2, 0.24), (4, 3, 0.19)),
            ((0, 0, 0.32), (2, 1, 0.20), (3, 2, 0.22), (4, 3, 0.17), (6, 2, 0.15)), ((0, 0, 0.30), (2, 1, 0.19), (4, 2, 0.18))]
    which = "0102 0123 0012 0103 0201 0123 1002 1023 2123 1233".replace(" ", "")
    calm = [0.9, 1, 1.04, 0.96, 0.95, 1, 0.96, 0.88]

    def fits(note, chord):
        return all((midi(note) - midi(x)) % 12 not in (1, 2, 10, 11) for x in chord)

    for b, (low, tune) in enumerate(bars):
        eighth, then, extra = pace[b] / 8, bars[(b + 1) % count][0], pace[(b + 1) % count]
        arc = calm[b % 8] * (1.06 if 16 <= b < 22 else 0.9 if b >= 32 else 1)
        pedal = start[b] + pace[b] + 0.10 + rng.normal(0, 0.02)  # changes just after the new bass note; what belongs to the next chord rings on
        for step, i, v in rock[int(which[b])]:
            at = start[b] + step * eighth + rng.normal(0, 0.016) + min(0.012 * step, 0.03)
            on = 0.7 * extra if i and fits(low[i], then) else 0
            upright(tape, low[i], v * arc + rng.normal(0, 0.012), at, pedal - at + on, lift=0.16 + 0.05 * i)
        for step, note, how in re.findall(r"(\d)([A-G]b?\d)(-*)", tune):
            at = start[b] + int(step) * eighth + rng.normal(0.022, 0.014)
            on = 0.8 * extra if fits(note, then) else 0
            upright(tape, note, (0.36 - 0.06 * len(how)) * arc + rng.normal(0, 0.015), at, pedal - at + on, send=0.45, lift=0.22)
    x = tape.dry + in_room(tape.dry, _open_strings()) * 0.022 + 0.85 * in_room(tape.wet, hall(3.0, 0.35, 0.022, seed=5))
    x += lowpass(noise(tape.n, -4.5, rng), 2500) * 0.0003  # the room itself
    x = ride(curve(x, lambda f: db(-2.5 / (1 + (f / 170) ** 3)) / np.sqrt(1 + (75 / f) ** 3)), 2.0)  # light below, for small loudspeakers
    save("moonlight", master(x, high=6500, tilt=-1.0), dict(kind="music", zh="月光钢琴", en="Moonlit piano", note="很慢的琴声，毡子裹着的琴槌", scene="piano"))


# ------------------------------------------------------------------ electric piano, upright bass, tape
@lru_cache(maxsize=None)
def _tine(m: float, bucket: int, seconds: float = 12.0) -> np.ndarray:
    """Hammer, tine, magnet. The tine swings almost as a pure tone; the pickup hears it bent, the more so the wider it swings."""
    v, f, t = bucket / 10, hz(m), clock(seconds)
    rng = np.random.default_rng(int(m * 17))
    life, wide = min(38, 25 * 2 ** (-(m - 60) / 22)) * rng.uniform(0.9, 1.1), (0.16 + 0.62 * v) * 2 ** (-(m - 52) / 44)
    beside = rng.uniform(0.25, 0.32)  # the tine sits a little beside the middle of its magnet
    rise = np.clip(t / (0.005 + 0.005 * (1 - v)), 0, 1)
    trade = 1 + 0.18 * np.exp(-t / 0.35) + 0.15 * np.exp(-t / 0.6) * np.cos(TAU * rng.uniform(0.5, 1.1) * t + 1)  # struck, then tine and tone bar trade what is left
    y = wide * trade * np.exp(-6.91 * t / life) * np.sin(TAU * f * t)
    for ratio, a, die in ((6.9, 0.052, 0.8), (19.2, 0.003, 0.2)):  # the "ting"
        if ratio * f < 9000:
            y += wide * a * (0.25 + 1.6 * v) * np.exp(-6.91 * t / (die * 2 ** (-(m - 60) / 24))) * np.sin(TAU * ratio * f * t)
    x = np.gradient(1 / (1 + (y * rise * rise * (3 - 2 * rise) + beside) ** 2 / 0.42)) * swell(len(t), 0, 1.5)
    return x / np.sqrt(np.mean(x[: int(0.5 * SR)] ** 2))


@lru_cache(maxsize=None)
def _bass(m: float, take: int, seconds: float = 7.0) -> np.ndarray:
    """Upright bass, one soft finger near the end of the fingerboard; a small slow vibrato comes in late."""
    f0, t = hz(m), clock(seconds)
    rng, x = np.random.default_rng(int(m * 31) + take), np.zeros(len(t))
    body = peaks((64, 2, 0.5), (104, 4, 0.45), (150, -2, 0.4), (205, 3, 0.4), (300, -2, 0.5), (440, 3, 0.6), (900, 3, 0.8))
    shake = np.cumsum(np.sin(TAU * rng.uniform(4.3, 4.9) * t + rng.uniform(0, TAU)) * np.clip((t - 0.7) / 1.2, 0, 1)) / SR * (2 ** (rng.uniform(2, 4) / 1200) - 1)
    pull = (2 ** (4 / 1200) - 1) * 0.10 * (1 - np.exp(-t / 0.10))  # the string starts a little sharp
    for k in range(1, 26):
        f = k * f0 * np.sqrt(1 + 1.1e-4 * k * k)
        if f > 2200:
            break
        a = (abs(np.sin(np.pi * k * 0.21)) + 0.08) / k**0.7 / (1 + (f / 340) ** 2.4) * float(body(np.array(f))) / np.sqrt(1 + (66 / f) ** 4) * db(rng.normal(0, 1.2))
        env = 0.62 * np.exp(-6.91 * t * (1 + f / 380) / 6.5) + 0.38 * np.exp(-6.91 * t * (1 + f / 420) / 15)
        x += a * env * np.sin(TAU * f * (t + shake + pull) + rng.uniform(-0.5, 0.5)) * (1 - np.exp(-((t / (0.014 + 0.35 / f0)) ** 2)))
    touch = lowpass(np.pad(rng.standard_normal(len(t)) * np.exp(-t / 0.015), (0, 1024)), 300, 1)[: len(t)]
    x = (x + touch * np.abs(x).max() / np.abs(touch).max() * 0.05) * swell(len(t), 0, 1.5)
    return x / np.sqrt(np.mean(x[: int(0.5 * SR)] ** 2))


def tape_machine(x: np.ndarray, rng: np.random.Generator, wow: float = 1.6, flutter: float = 0.4) -> np.ndarray:
    """A speed that is never quite steady (in cents) and a little saturation; circular like everything here."""
    n, length = len(x), len(x) / SR
    grid = np.arange(int(length * 200)) / 200
    cents = np.zeros(len(grid))
    for low, high, amount in ((0.15, 1.1, wow), (5.5, 9.5, flutter)):
        s = sum(rng.standard_normal() / k**0.5 * np.sin(TAU * k / length * grid + rng.uniform(0, TAU)) for k in range(int(low * length) + 1, int(high * length)))
        cents += s / s.std() * amount
    ahead = np.cumsum(cents * np.log(2) / 1200) / 200
    ahead -= np.linspace(0, ahead[-1], len(ahead))
    at = np.arange(n) + np.interp(np.arange(n) / SR, np.append(grid, length), np.append(ahead, ahead[0])) * SR
    i = np.floor(at).astype(int)
    u = (at - i)[:, None]
    a, b, c, d = (x[(i + j) % n] for j in (-1, 0, 1, 2))
    y = b + 0.5 * u * (c - a + u * (2 * a - 5 * b + 4 * c - d + u * (3 * (b - c) + d - a)))
    full = 5 * np.sqrt((y**2).mean())
    return np.tanh(y / full) * full


def rhodes():
    """Electric piano and upright bass, E flat major, 36 slow bars: the chords move by single steps, the hand is in no hurry."""
    voicing = {  # bass, then both hands from below; the top notes make a line that moves by steps
        "Eb": "Eb2 G3 D4 F4 Bb4 D5", "C11": "C2 G3 D4 F4 Bb4 D5", "Ab": "Ab2 G3 C4 Eb4 Bb4 Eb5", "Abm": "Ab2 F3 B3 Eb4 Bb4 Eb5", "Gm": "G2 F3 Bb3 D4 Bb4 D5", "Cm": "C2 Eb3 Bb3 D4 G4 D5",
        "Fm": "F2 Eb3 Ab3 C4 G4 C5", "Bbsus": "Bb1 Eb3 Ab3 C4 F4 C5", "Bbm": "Bb1 Ab3 Db4 F4 C5", "Ebsus": "Eb2 Ab3 Db4 F4 C5", "Db": "Db2 F3 C4 Eb4 G4 Eb5", "Gm'": "G2 F3 Bb3 D4 G4 D5",
        "Gb": "Gb2 F3 Bb3 Db4 Ab4 Db5", "Db/F": "F2 Ab3 C4 Eb4 Ab4 C5", "Ebm": "Eb2 Gb3 Bb3 Db4 F4 Bb4", "Cb": "B1 Gb3 Bb3 Db4 F4 Bb4", "Bbm'": "Bb1 F3 Ab3 Db4 F4 Ab4", "Abm'": "Ab2 Gb3 B3 Eb4 Bb4",
        "Fm'": "F2 Ab3 C4 Eb4 G4 C5", "Bbsus'": "Bb1 Ab3 C4 Eb4 G4 C5", "Eb'": "Eb2 G3 Bb3 D4 F4 Bb4", "C11'": "C2 G3 Bb3 D4 F4 Bb4", "Ab'": "Ab2 G3 Bb3 C4 Eb4 Bb4", "Abm''": "Ab2 F3 Ab3 B3 Eb4 Bb4",
        "Gm''": "G2 F3 Bb3 D4 G4 Bb4", "Cm'": "C2 Eb3 Bb3 D4 G4 Bb4", "Db'": "Db2 F3 C4 Eb4 G4 C5", "Ab/C": "C2 G3 C4 Eb4 Bb4", "Cb'": "B1 Gb3 Bb3 Eb4 Bb4"}
    form = """Eb C11 Ab Abm Gm Cm Fm Bbsus   Eb Bbm+Ebsus Ab Db Gm' Cm Fm Bbsus   Gb Db/F Ebm Cb Bbm' Abm' Fm' Bbsus'
              Eb' C11' Ab' Abm'' Gm'' Cm' Fm Bbsus   Eb Db' Ab/C Cb'""".split()
    # a few notes said in between, by bar: eighth + note, "-" softer
    said = {1: "4Bb4-", 2: "5C5-", 3: "4C5-", 5: "4Bb4-", 6: "4Bb4 6C5-", 7: "5Eb5-", 9: "4G4 6Bb4-", 11: "4C5-", 12: "4Bb4-", 13: "4G4-", 14: "5Bb4-", 17: "4F5--", 18: "5Eb5-", 20: "4Db5-",
            21: "4Db5-", 22: "4Db5 6Eb5-", 23: "4Eb5-", 25: "4C5-", 27: "4C5--", 28: "4Db5-", 29: "4D5-", 31: "5Eb5-", 33: "4C5-", 34: "5G4-", 35: "4C5- 6Bb4--"}
    tape = Loop(180, seed=12)
    rng, secs, n, piano, bass = tape.rng, tape.seconds, tape.n, Loop(180), Loop(180)
    pace = np.array([1, 0.98, 0.98, 1.02, 0.98, 0.98, 1.01, 1.05] * 4 + [1.0, 1.02, 1.05, 1.10]) * rng.normal(1, 0.01, len(form))
    pace *= secs / pace.sum()
    start = np.cumsum(pace) - pace

    def key(note, v, at, until):
        x = hold_to(_tine(midi(note), int(round(np.clip(v, 0.1, 1) * 10))), until - at, 0.09)
        piano.add(x, at, 0.1 * db(-16 * (1 - v)), pan=float(np.clip((midi(note) - 66) / 120, -0.12, 0.12)))

    chords = []  # voicing, bar, when, eighth, how much earlier the hand comes in than the bass
    for b, names in enumerate(form):
        for h, name in enumerate(names.split("+")):
            early = 0 if b % 8 in (0, 7) or h else rng.choice([0, 0, 0.5]) * pace[b] / 8
            chords.append((voicing[name].split(), b, start[b] + h * pace[b] / 2, pace[b] / 8, early))
    for j, ((root, *hand), b, at, eighth, early) in enumerate(chords):
        (root2, *_), _, end, _, early2 = chords[(j + 1) % len(chords)]
        end += secs * (j + 1 == len(chords))
        until, roll = end - early2 + 0.03, rng.uniform(0.04, 0.07) if b % 4 == 3 else 0.006  # both hands down at once; only the end of a phrase is spread
        style = "02020322"[b % 8] if end - at > 6 * eighth else "0"
        for i, note in enumerate(hand):  # sometimes the top waits
            wait = 2 * eighth if style == "3" and i == len(hand) - 1 else 0
            key(note, 0.45 + 0.04 * (i == len(hand) - 1) - 0.03 * (i in (1, 2)) + rng.normal(0, 0.025), at - early + wait + i * roll + rng.normal(0, 0.006), until)
            if style == "2" and i > 1:  # the upper half once more, barely
                key(note, 0.28 + rng.normal(0, 0.02), at + 5 * eighth + i * roll + rng.normal(0, 0.008), until)
        m, m2, v = midi(root), midi(root2), 0.05 + rng.normal(0, 0.003)
        lead = b % 2 == 1 and m2 != m  # now and then a step into the next root
        bass.add(hold_to(_bass(m, b % 3), end - at - (0.95 * eighth if lead else 0.04), 0.10), at + 0.012 + rng.normal(0, 0.008), v, pan=0.06)
        if lead:
            scale = (6, 8, 10, 11, 1, 3, 5) if 16 <= b < 23 else (3, 5, 7, 8, 10, 0, 2)
            step = next(m2 + d for d in ((1, 2) if m2 < m else (-1, -2)) if (m2 + d) % 12 in scale)
            bass.add(hold_to(_bass(step, 1), 0.85 * eighth, 0.08), end - 0.95 * eighth, 0.4 * v, pan=0.06)
    for b, words in said.items():
        until = next((at - early for _, bar, at, _, early in chords if bar == b), secs) + 0.05
        for step, note, how in re.findall(r"(\d)([A-G]b?\d)(-*)", words):
            key(note, 0.42 - 0.07 * len(how) + rng.normal(0, 0.02), start[b - 1] + int(step) * pace[b - 1] / 8 + rng.normal(0.02, 0.012), until)

    # amplifier with its slow stereo vibrato, a small low room, a trace of plate, and the tape it was recorded on (these two seeds treat both ears alike at the notes used)
    amp = curve(piano.dry, lambda f: 1 / np.sqrt(1 + (f / 5200) ** 4) / np.sqrt(1 + (90 / f) ** 4) * peaks((180, 1.5, 1.2), (520, -1.5, 1.2), (2300, 2, 1.2))(f))
    wave = 0.32 * drift(n, 25, rng, 0.6, 1) * np.sin(TAU * round(3.1 * secs) / secs * np.arange(n) / SR)
    amp = amp * np.stack([1 + wave, 1 - wave], 1)
    low = bass.dry * 1.35
    x = amp + low + in_room(amp * 0.9 + low * 0.3, hall(0.8, 0.3, 0.006, seed=62)) * 0.32 + in_room(amp, hall(1.7, 0.4, 0.02, seed=33)) * 0.14
    x = tape_machine(give_way(x), rng)
    x += curve(noise(n, -1.5, rng), lambda f: 1 / np.sqrt(1 + (f / 5000) ** 4)) * np.sqrt((x**2).mean()) * db(-52)
    save("rhodes", master(x, high=8000), dict(kind="music", zh="深夜电钢", en="Late-night keys", note="打烊前的小酒馆，和弦很慢", scene=""))


# ------------------------------------------------------------------ people: one line each, for the whole piece
def waver(n: int, low: float, high: float, rng: np.random.Generator, slope: float = 1.0) -> np.ndarray:
    """An unsteady hand (rms 1) that moves between `low` and `high` times a second; ends as it began."""
    f = np.fft.rfftfreq(n, 1 / CR)
    x = np.fft.irfft(np.where((f >= low) & (f <= high), np.maximum(f, 1e-9) ** -slope, 0) * (rng.standard_normal(len(f)) + 1j * rng.standard_normal(len(f))), n)
    return x / x.std()


def smooth(x: np.ndarray, seconds: float) -> np.ndarray:
    k, w = np.zeros(len(x)), max(3, int(seconds * CR))
    k[:w] = np.hanning(w + 2)[1:-1]
    return np.fft.irfft(np.fft.rfft(x) * np.fft.rfft(np.roll(k / k.sum(), -(w // 2))), len(x))


def audio(c: np.ndarray) -> np.ndarray:
    """A drawn movement at the rate of the sound."""
    c = c.astype(np.float32)
    return (c[:, None] + (np.roll(c, -1) - c)[:, None] * (np.arange(STEP) / STEP).astype(np.float32)).ravel()


def whole(turns: np.ndarray) -> np.ndarray:
    """Stretches a phase (in turns) by a hair, so that the loop ends on a full turn."""
    return turns + np.arange(1, len(turns) + 1) / len(turns) * (round(turns[-1]) - turns[-1])


def tone(f0: np.ndarray, strength, top: float, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """All overtones of a moving pitch. strength(k, frequency) -> loudness over time. Also returns the phase in turns."""
    d = np.roll(f0, -1) - f0
    phase = whole(np.cumsum((f0[:, None] + d[:, None] * np.arange(STEP) / STEP).ravel()) / HALF) + rng.random()
    wheel = np.exp(1j * TAU * (phase % 1.0)).astype(np.complex64)
    x, turn = np.zeros(len(phase), np.float32), np.ones(len(phase), np.complex64)
    for k in range(1, int(top / f0.min()) + 1):
        turn *= wheel
        a = strength(k, k * f0) * np.clip((top - k * f0) / 1500, 0, 1)
        if a.max() > 2e-5:
            x += audio(a) * turn.imag
    return x, phase


def hiss(n: int, low: float, high: float, rng: np.random.Generator, colour=np.ones_like) -> np.ndarray:
    """Air: noise between two frequencies, at the half rate."""
    f = np.maximum(fft.rfftfreq(n, 1 / HALF), 1)
    return signal(spectrum(rng.standard_normal(n)) * colour(f) / np.sqrt(1 + (low / f) ** 4) / np.sqrt(1 + (f / high) ** 4), n)


def through(x: np.ndarray, f: np.ndarray, h: np.ndarray) -> np.ndarray:
    """A half-rate signal through a response known at the frequencies f."""
    at = fft.rfftfreq(len(x), 1 / HALF)
    return signal(spectrum(x) * (np.interp(at, f, h.real, 0, 0) + 1j * np.interp(at, f, h.imag, 0, 0)), len(x))


def _violin_family(kind: str, seed: int) -> tuple[np.ndarray, np.ndarray]:
    """From the bridge to the ear, for one particular instrument: its air and wood resonances, no two alike."""
    air, wood, gap, curve_ = {
        "violin": (275, (405, 455, 540), 90, ((190, -14), (260, -2), (450, 1), (800, -2), (1250, -5), (2300, -3), (3300, -6), (5000, -15), (8000, -32))),
        "viola": (225, (330, 375, 440), 78, ((130, -13), (210, -2), (380, 1), (700, -2), (1100, -5), (1900, -4), (3000, -9), (5000, -20), (8000, -38))),
        "cello": (102, (175, 200, 240), 52, ((60, -10), (98, -1), (190, 2), (330, -1), (600, -4), (1100, -6), (1800, -8), (3000, -15), (5000, -27), (8000, -44)))}[kind]
    rng, f = np.random.default_rng(seed), np.arange(1, 20001) * 0.5
    modes = [(air * rng.uniform(0.92, 1.08), 5, 0.7)] + [(w * rng.uniform(0.95, 1.05), 16, rng.choice([-1, 1]) * rng.uniform(0.7, 1.2)) for w in wood]
    at = wood[-1] * 1.25
    while at < 9000:
        modes.append((at, rng.uniform(12, 24), rng.choice([-1, 1]) * rng.uniform(0.4, 1.3)))
        at += gap * rng.uniform(0.5, 1.5) * (1 + at / 9000)
    h = sum(g * f * f / (m * m - f * f + 1j * f * m / q) / q**0.5 for m, q, g in modes)
    # keep the fine structure (what leaves the wood in other directions fills its gaps), give the whole the curve of a softly played instrument
    octave = np.log2(f)
    grid = np.arange(octave[0], octave[-1], 0.05)
    low, high, power = np.searchsorted(octave, grid - 0.3), np.searchsorted(octave, grid + 0.3, "right"), np.concatenate([[0], np.cumsum(np.abs(h) ** 2)])
    usual = np.sqrt((power[high] - power[low]) / np.maximum(high - low, 1)) + 1e-9
    return f, (0.6 * h / np.interp(octave, grid, usual) + 0.7) * db(np.interp(octave, np.log2([c[0] for c in curve_]), [c[1] for c in curve_]))


def bowed(line: list, seconds: int, seed: int, kind: str, shake: float = 1.0) -> np.ndarray:
    """One string player from beginning to end. line: (start, end, midi, loudness, where in the bow it is fullest); every entry is a new bow."""
    rng, m = np.random.default_rng(seed), seconds * CR
    t, pitch, loud, bow, vib, slide, bite, bows = np.arange(m) / CR, np.zeros(m), np.zeros(m), np.ones(m), np.zeros(m), np.zeros(m), np.zeros(m), []
    line = [(a + rng.normal(0, 0.11), b + rng.normal(0, 0.15), p, v * db(rng.normal(0, 0.8)), np.clip(full + rng.normal(0, 0.06), 0.25, 0.75)) for a, b, p, v, full in line]
    since = 0.0
    for j, (a, b, p, v, full) in enumerate(line):
        z = line[(j + 1) % len(line)][0] + seconds * (j + 1 == len(line))
        i, before = np.arange(int(np.floor(a * CR)), int(np.floor(z * CR))), line[j - 1][2]
        since, b = a if p != before else since, z if z - b < 0.45 else b  # joined to the next note, unless the part rests
        u = np.clip((i / CR - a) / (b - a), 0, 1)
        pitch[i % m], loud[i % m] = p, np.where(u < 1, v * (0.45 + 0.55 * np.sin(np.pi * u ** (np.log(0.5) / np.log(full))) ** 0.8), 0)
        bite[i % m] = np.clip((i / CR - a) / 0.02, 0, 1) * np.exp(-np.maximum(0, i / CR - a) / 0.09)  # the hair catches the string
        bows.append(i % m)
        vib[i % m] = np.clip((i / CR - since - 0.15) / 1.1, 0.15, 1)  # the hand begins to rock a moment after the finger is down
        if abs(p - before) in (2, 3, 4, 5) and rng.random() < 0.3:  # now and then a finger slides instead of stepping
            slide[(i[0] + np.arange(-CR // 3, CR // 3)) % m] = 1
        for c in [a, a + (z - a) * rng.uniform(0.35, 0.65)][: 1 + int(z - a > 5.5 and rng.random() < 0.7)]:  # the bow turns
            off = (t - c + seconds / 2) % seconds - seconds / 2
            bow *= 1 - rng.uniform(0.3, 0.65) * np.exp(-0.5 * (off / rng.uniform(0.05, 0.10)) ** 2)
    press = np.maximum(smooth(loud, 0.35), 0) * bow * db(1.3 * waver(m, 0.15, 1.2, rng) + 0.8 * waver(m, 2, 14, rng, 0.8))
    rate, depth = {"violin": (5.7, 21), "viola": (5.4, 19), "cello": (5.1, 16)}[kind]
    rocking = whole(np.cumsum(rate * rng.uniform(0.90, 1.10) * (1 + 0.06 * waver(m, 0.1, 0.8, rng))) / CR)
    depth = smooth(vib, 0.4) * depth * shake * rng.uniform(0.65, 1.3) * np.maximum(0, 1 + 0.35 * waver(m, 0.1, 0.5, rng))
    cents = rng.normal(0, 2.5) + 2.5 * waver(m, 0.06, 0.35, rng) + 1.0 * waver(m, 3, 25, rng, 0.5) + depth * np.sin(TAU * rocking)
    slide = smooth(slide, 0.2)
    f0 = 440 * 2 ** ((smooth(pitch, 0.10) * (1 - slide) + smooth(pitch, 0.34) * slide - 69) / 12 + cents / 1200)
    corner = 1200 + 3400 * np.clip(press, 0, 1.3)  # the kink that runs round the string gets sharper as the bow presses
    x, phase = tone(f0, lambda k, f: press / k**0.7 / (1 + (f / corner) ** 2) ** 0.75, 7500, rng)
    rosin = hiss(len(x), 300, 6000, rng) * (0.35 + 0.65 * (1 - phase % 1.0) ** 2) * audio(press**0.7 * (1 + 1.2 * (1 - bow)) + 0.5 * bite)  # let through each time the string slips, more as the bow turns
    x = through(x + 0.07 * rosin, *_violin_family(kind, seed))
    heard, even = (x.reshape(m, STEP) ** 2).mean(1), np.ones(m)
    for i in bows:  # a player draws more lightly where the body of the instrument helps, so that no note sticks out
        even[i] = (np.mean(press[i] ** 2) / np.mean(heard[i])) ** (0.85 / 2)
    return x * audio(smooth(even, 0.35))


def strings():
    """Seven violins, three violas and four cellos in five parts, D major, 25 long bows. The lowest line needs three minutes to go down a fifth and come home."""
    # from the cello up; "B4/A4" moves in the middle of the bow; ":" the violins lift their bows before they go on
    score = """D3 A3 D4 F#4 A4 | D3 A3 D4 F#4 B4 | D3 G3 D4 G4 B4/A4 | D3 A3 D4/E4 F#4 A4 : C#3 A3 C#4 F#4 A4/B4 | C#3 A3 E4 A4 C#5 | B2 F#3 D4 A4 D5 | B2 G3/A3 D4 G4 D5 :
               B2 G3 D4 G4 E5 | B2 G3 D4 A4 D5/E5 | A2 F#3 D4 A4 F#5 | A2 G3 D4 B4/A4 E5 | A2 F#3 D4 A4 F#5 : A2 F#3 C#4 C#5/B4 E5 | G2 F#3 D4/E4 B4 F#5 | G2 G3 D4 B4 E5/D5 |
               G2 E3 D4 B4 D5 : F#2 F#3 D4 B4/A4 D5 | F#2 A3 E4 A4 C#5 | G2 B3/A3 D4 G4 B4 | G2 G3 D4 E4 B4/A4 : A2 F#3 D4 F#4 A4 | A2 E3 B3/A3 D4 G4 | A2 E3 A3 D4 G4 | D3 F#3 A3 D4 F#4"""
    rows, lifts = [chord.split() for chord in re.split("[|:]", score)], [mark == ":" for mark in re.findall("[|:]", score)] + [True]
    secs, count, rng = 180, len(rows), np.random.default_rng(8)
    pace = np.array([1.12 if lift else 1.0 for lift in lifts]) * rng.uniform(0.95, 1.05, count)
    pace *= secs / pace.sum()
    start = np.cumsum(pace) - pace
    arch = 0.58 + 0.30 * np.sin(np.pi * np.arange(1, count + 1) / count) ** 1.5 + 0.06 * np.sin(1.7 * np.arange(count))
    lines = []
    for v in range(5):  # everybody turns the bow at nearly the same moment, so that the group breathes together
        line = []
        for b, row in enumerate(rows):
            notes = row[v].split("/")
            for h, note in enumerate(notes):
                at, end = start[b] + h / len(notes) * pace[b] + rng.uniform(-0.3, 0.3), start[b] + pace[b] - (rng.uniform(0.7, 1.1) if lifts[b] and v > 2 else 0)
                line.append([at, end, midi(note), arch[b], rng.uniform(0.38, 0.62)])
        for one, following in zip(line, line[1:]):
            one[1] = min(one[1], following[0]) if following[0] - one[1] < 0.6 else one[1]
        for before, one in zip(line[-1:] + line, line):  # who moves is heard, who stays steps back
            one[3] *= db(2 if one[2] != before[2] else -2)
        lines.append(line)
    # part, instrument, loudness, seats from the leader back (metres). The leader of each part is heard above the others: a small group, not a pad
    desks = [(0, "cello", 1.05, ((10.6, 12.4), (11.6, 13.2))), (1, "cello", 0.76, ((9.8, 12.6), (10.9, 14.3))), (2, "viola", 0.78, ((8.4, 12.2), (8.2, 13.8), (9.4, 14.6))),
             (3, "violin", 0.70, ((6.4, 12.4), (5.6, 13.8), (6.8, 14.4))), (4, "violin", 0.62, ((5.0, 11.4), (3.9, 12.6), (5.2, 12.8), (4.5, 13.6)))]
    players = [(lines[part], kind, g * (1.6 if i == 0 else 0.75), i == 0, spot) for part, kind, g, spots in desks for i, spot in enumerate(spots)]

    def play(j):
        line, kind, g, leads, (x, y) = players[j]
        sound = bowed(line, secs, 100 + j, kind, 1.25 if leads else 1.0)
        sound *= g / np.sqrt(np.mean(sound**2))
        return sound, place(sound, stage((x, y, 1.2), (15, 24, 8.5), ((7.35, 8, 2.9), (7.65, 8, 2.9)), seed=j))

    dry = far = 0
    with ThreadPoolExecutor(5) as pool:
        for sound, near in pool.map(play, range(len(players))):
            dry, far = dry + near, far + sound
    x = ride(dry + 0.32 * place(far, hall(2.2, 0.4, 0.03, seed=17)), 1.7, 2.0)
    save("strings", master(narrow(x, 0.8), high=8500), dict(kind="music", zh="暖弦", en="Warm strings", note="几把琴，长长的弓，慢慢换气", scene=""))


_THROAT = {  # resonances of the throat and their width, for u, o and a; the upper three stand close together, as in trained singers
    "soprano": (((400, 70), (830, 90), (2600, 200), (3250, 240), (4000, 300)), ((520, 80), (930, 100), (2700, 190), (3250, 230), (4000, 300)), ((800, 95), (1220, 120), (2750, 180), (3250, 230), (4000, 300))),
    "alto": (((370, 70), (780, 90), (2500, 200), (3100, 240), (3800, 300)), ((480, 80), (880, 100), (2600, 190), (3100, 230), (3800, 300)), ((740, 95), (1170, 120), (2650, 180), (3100, 230), (3800, 300))),
    "tenor": (((340, 65), (700, 90), (2300, 180), (2800, 220), (3350, 280)), ((430, 75), (820, 100), (2400, 170), (2800, 210), (3350, 280)), ((650, 85), (1090, 110), (2450, 160), (2800, 200), (3350, 280))),
    "bass": (((320, 65), (640, 90), (2150, 180), (2600, 220), (3150, 280)), ((410, 75), (770, 100), (2250, 170), (2600, 210), (3150, 280)), ((600, 85), (1030, 110), (2300, 160), (2600, 200), (3150, 280)))}


def sung(line: list, seconds: int, seed: int, voice: str, vowels) -> np.ndarray:
    """One singer from beginning to end. line: (start, end, midi, loudness), a gap is a breath; vowels: how much u, o and a over time."""
    rng, m = np.random.default_rng(seed), seconds * CR
    pitch, loud, vib, scoop, sip, lag = np.zeros(m), np.zeros(m), np.zeros(m), np.zeros(m), np.zeros(m), rng.normal(0, 0.07)
    line = [(a + lag + rng.normal(0, 0.035), b + rng.normal(0, 0.08), p, v) for a, b, p, v in line]
    for j in [*range(1, len(line)), 0]:
        a, b, p, v = line[j]
        z = line[(j + 1) % len(line)][0] + seconds * (j + 1 == len(line))
        i = np.arange(int(np.floor(a * CR)), int(np.floor(z * CR)))
        loud[i % m], vib[i % m] = np.where(i / CR <= b, v, 0), np.clip((i / CR - a - 0.25) / 1.4, 0.12, 1)
        rest = a - line[j - 1][1] + seconds * (j == 0)
        if rest > 0.3:  # after a breath the note is found in silence and starts a shade low
            i = np.arange(int((a - 0.5 * min(1.2, rest)) * CR), i[-1] + 1)
            scoop[i % m] = -rng.uniform(15, 45) * np.exp(-np.maximum(0, i / CR - a + 0.4) / 0.15)
            drawn = np.arange(int((a - rng.uniform(0.9, 1.2)) * CR), int((a - rng.uniform(0.32, 0.42)) * CR))
            sip[drawn % m] = np.sin(np.pi * np.linspace(0, 1, len(drawn)) ** 1.6)
        pitch[i % m] = p
    air = np.maximum(smooth(loud, 1.8), 0) * db(waver(m, 0.2, 1.5, rng) + 0.35 * waver(m, 3, 40, rng, 0.5))
    rate, depth = {"soprano": (5.7, 32), "alto": (5.5, 30), "tenor": (5.4, 29), "bass": (5.1, 25)}[voice]
    rocking = whole(np.cumsum(rate * rng.uniform(0.92, 1.08) * (1 + 0.06 * waver(m, 0.1, 1.2, rng))) / CR)
    depth = smooth(vib, 0.5) * depth * rng.uniform(0.5, 1.4) * np.maximum(0, 1 + 0.3 * waver(m, 0.1, 0.6, rng))
    cents = rng.normal(0, 6) + 6 * waver(m, 0.1, 1.0, rng) + 2.8 * waver(m, 6, 60, rng, 0.3) + scoop + depth * np.sin(TAU * rocking)
    f0 = 440 * 2 ** ((smooth(pitch, 0.13) - 69) / 12 + cents / 1200)
    edge = (1000 + 3800 * np.clip(air, 0, 1.2)) * rng.uniform(0.7, 1.5)  # more breath, a sharper edge on the voice
    x, phase = tone(f0, lambda k, f: air / k / np.sqrt(1 + (f / edge) ** 2), 6500, rng)
    x += 0.012 * hiss(len(x), 700, 4500, rng) * audio(air**0.8) * (0.6 + 0.4 * np.cos(TAU * phase))
    size, usual, f, out = rng.uniform(0.94, 1.06), hz(np.median([p for *_, p, _ in line])), np.arange(1, 13001) * 0.5, 0
    k = np.arange(1, 25)
    for shape, weight in zip(_THROAT[voice], vowels):
        h = np.ones(len(f), complex)
        for i, (centre, width) in enumerate(shape):
            centre = max(centre * size, usual * 1.05) if i == 0 else centre * size  # high notes pull the first resonance up
            h *= centre**2 / (centre**2 - f * f + 1j * f * width)
        level = np.sqrt(np.sum((np.interp(k * usual, f, np.abs(h)) / k / np.sqrt(1 + (k * usual / 900) ** 2)) ** 2))
        out = out + through(x * audio(np.roll(weight, int(lag * CR))), f, h / level)
    return out + 0.02 * hiss(len(x), 500, 4000, rng, peaks((550, 6, 0.6), (1600, 8, 0.5), (2700, 6, 0.4))) * audio(sip)


def choir():
    """Nineteen singers and one soprano at the far end of a stone church, F with a flat seventh, eight breaths of about 22 seconds."""
    # chords from the bass up, with their seconds; then how far the mouths open and how loud it gets; then what the soprano sings: wait, note, seconds...
    phrases = [
        ("F2 F3 C4 F4 A4 5.5 | F2 G3 Eb4 F4 Bb4 5.5 | F2 F3 D4 F4 Bb4 5.2 | F2 F3 C4 F4 A4 5.8", 1.3, 0.75, 0.62, ""),
        ("D3 F3 C4 F4 A4 5 | C3 G3 C4 Eb4 Bb4 5 | Bb2 F3 C4 D4 C5 5 | F2 F3 C4 F4 A4 6.2", 1.4, 0.9, 0.74, ""),
        ("F2 F3 C4 F4 A4 8 | F2 F3 Bb3 Eb4 G4 7 | F2 F3 C4 F4 A4 7.4", 1.2, 0.7, 0.60, "1.6 C5 3.0 D5 1.3 F5 2.6 Eb5 2.7 D5 1.3 Bb4 2.9 C5 5.4"),
        ("Bb2 F3 Bb3 F4 D5 5 | A2 F3 C4 F4 C5 5 | G2 F3 Bb3 F4 D5 5 | Eb3 G3 Bb3 D4 D5 6.8", 1.3, 1.0, 0.92, ""),
        ("D3 F3 Bb3 D4 D5 5 | C3 G3 Bb3 Eb4 C5 5 | F2 G3 Bb3 F4 C5 5 | F2 F3 A3 F4 C5 6", 1.4, 0.85, 0.78, ""),
        ("D3 F3 C4 F4 A4 8 | G2 F3 Bb3 D4 Bb4 7 | C3 G3 Bb3 Eb4 G4 7.4", 1.2, 0.7, 0.60, "1.4 A4 1.8 C5 1.6 D5 3.7 F5 2.9 D5 1.5 Bb4 2.6 C5 1.7 Bb4 1.5 G4 4.0"),
        ("Eb3 G3 Bb3 Eb4 G4 5 | Bb2 F3 Bb3 D4 F4 5 | F2 F3 Bb3 Eb4 G4 5 | F2 F3 A3 C4 F4 6.4", 1.4, 0.85, 0.70, ""),
        ("F2 C3 F3 C4 F4 16.9", 1.7, 0.55, 0.52, "3.6 C5 2.6 D5 1.3 C5 5.5")]
    secs = 180
    m, now, parts, solo = secs * CR, 0.0, [[] for _ in range(5)], []
    opening = np.full(m, -0.6)  # closed between the phrases
    for chords, rest, wide, loud, words in phrases:
        begin, chords = now, [c.split() for c in chords.split("|")]
        length = sum(float(c[-1]) for c in chords)
        for *notes, dur in chords:
            v = loud * (0.72 + 0.28 * np.sin(np.pi * (now + float(dur) / 2 - begin) / length))
            for part, note in zip(parts, notes):
                if part and part[-1][2] == midi(note) and abs(part[-1][1] - now) < 0.01:
                    part[-1][1:4:2] = now + float(dur), max(v, part[-1][3])
                else:
                    part.append([now, now + float(dur), midi(note), v])
            now += float(dur)
        at, words = begin + float((words or "0").split()[0]), words.split()[1:]
        for note, dur in zip(words[::2], words[1::2]):
            solo.append((at, at + float(dur), midi(note), 0.55 if length < 17 else 0.8))
            at += float(dur)
        i = np.arange(int((begin - 0.6) * CR), int((now + 0.7) * CR))
        into, left = i / CR - begin + 0.3, now + 0.3 - i / CR
        mouth = np.clip(1 - np.exp(-into / 0.6), 0, 1) * np.clip(1 - np.exp(-left / 0.5), 0, 1) * (0.62 + 0.38 * np.sin(np.pi * np.clip(into / length, 0, 1)))
        opening[i % m] = 1.7 * wide * mouth - 0.6  # they open on every breath, widest in the middle of the phrase
        now += rest
    assert abs(now - secs) < 0.05, now
    vowels = [np.maximum(smooth(w, 0.5), 0) for w in (np.clip(-opening, 0, 1), np.clip(1 - np.abs(opening), 0, 1), np.clip(opening, 0, 1))]  # u, o, a
    # part, voice, loudness, and where they stand, from left to right (metres)
    rows = [(4, "soprano", 0.72, (5.8, 6.6, 7.4, 8.2)), (3, "soprano", 0.70, (7.5, 8.2, 8.8)), (2, "alto", 0.75, (9.5, 10.3, 11.2, 12.0)), (1, "tenor", 0.80, (12.0, 12.8, 13.7, 14.5)), (0, "bass", 0.95, (14.5, 15.5, 16.5, 17.5))]

    def carried(line, first):
        """The same line for somebody who sings on while the others breathe, and breathes alone: at `first`, then every twelve seconds."""
        out = []
        for (a, _, p, v), (b, *_) in zip(line, line[1:] + [(secs,)]):
            for at in np.arange(first, secs, 12):
                if a < at + 1.2 and at < b:
                    if at > a:
                        out.append((a, at, p, v))
                    a = at + 1.2
            if a < b:
                out.append((a, b, p, v))
        return out

    people = [[parts[part], voice, g, x] for part, voice, g, spots in rows for x in spots]
    for k, one in enumerate(people[1::2]):  # every other singer carries the sound across, and no two of these breathe at once
        one[0] = carried(one[0], 0.5 + 4 * k % 9 * 12 / 9)
    ears, nave = ((12.7, 8, 3), (13.1, 8, 3)), (22, 60, 19)
    church = space(((60, 7.0), (250, 7.0), (500, 6.4), (1000, 5.4), (2000, 4.0), (4000, 2.4), (8000, 1.1)), build=0.07, delay=0.05, seed=3)

    def sing(j):
        if j < len(people):
            line, voice, g, x = people[j]
            sound, spot = sung(line, secs, 300 + j, voice, vowels), (x, 26 + j % 3 * 1.3, 1.6)
        else:  # the one who sings alone stands further back
            sound, spot, g = sung(solo, secs, 77, "soprano", [np.full(m, w) for w in (0.15, 0.5, 0.35)]), (9.5, 34, 1.7), 1.25
        sound *= g / np.sqrt(np.mean(sound**2))
        return sound, place(sound, stage(spot, nave, ears, wall=0.86, reach=0.16, dull=3500, seed=j))

    dry = far = 0
    with ThreadPoolExecutor(5) as pool:
        for sound, near in pool.map(sing, range(len(people) + 1)):
            dry, far = dry + near, far + sound
    x = ride(0.9 * dry + 0.7 * place(far, church), 1.4, 4.0)
    x = curve(x, lambda f: 1 / np.sqrt(1 + (105 / f) ** 4))
    save("choir", master(narrow(x, 0.8), high=7000), dict(kind="music", zh="远处的合唱", en="Distant choir", note="很远的人声，没有歌词", scene=""))


# ------------------------------------------------------------------ nobody there
@lru_cache(maxsize=None)
def _glass(m: float, seconds: float = 9.0) -> np.ndarray:
    """A thin glass touched with a soft mallet. No glass is quite round, so every mode is a pair that beats slowly."""
    f, t = hz(m), clock(seconds)
    rng, x = np.random.default_rng(int(m * 19)), np.zeros((len(t), 2))
    for ratio, a, life in ((1, 1, 7.5), (2.32, 0.16, 3.4), (4.25, 0.035, 1.6), (6.63, 0.008, 0.8)):
        if ratio * f > 7000:
            break
        gap, share, p = rng.uniform(0.18, 0.55) * ratio**0.5, rng.uniform(0.35, 0.8), rng.uniform(0, TAU)
        env = a * np.exp(-6.91 * t / life * (f / 880) ** 0.5)
        for c in (0, 1):
            q = p + rng.normal(0, 0.5)
            x[:, c] += env * (np.sin(TAU * (ratio * f - gap / 2) * t + q) + share * np.sin(TAU * (ratio * f + gap / 2) * t + q + 1))
    x *= ((1 - np.exp(-((t / 0.018) ** 1.5))) * swell(len(t), 0, 2))[:, None]
    return x / np.abs(x).max()


def _rubbed(note, seconds: float, rng: np.random.Generator) -> np.ndarray:
    """Three wet fingers going round the rims of three glasses: almost a pure tone that breathes with every turn of the hand."""
    f, n = hz(note), int(seconds * SR)
    t, grid, y = np.arange(n) / SR, np.arange(int(seconds * 40) + 2) / 40, np.zeros((n, 2))
    for _ in range(3):
        slow, quick = (np.interp(t, grid, np.convolve(rng.standard_normal(len(grid)), np.hanning(w), "same") / w**0.5) for w in (40, 9))
        phase = TAU * np.cumsum(f * 2 ** ((rng.normal(0, 2.5) + 2.5 * slow) / 1200)) / SR
        breath = 1 + 0.10 * np.sin(TAU * rng.uniform(0.55, 0.95) * t + rng.uniform(0, TAU)) + 0.16 * slow + 0.03 * quick
        y += stereo(breath * sum(a * np.sin(k * phase + 1.7 * k) for k, a in ((1, 1), (2, 0.10), (3, 0.045)) if k * f < 6000), rng.uniform(-0.7, 0.7))
    return y / 3


def stars():
    """Airy pad and glasses, open chords over A. The notes of a chord come and go one by one, so nothing ever changes at once."""
    # when, the pad from below, what the glasses may touch
    sky = [(0, "A3 E4 B4 C#5 F#5", "B5 C#6 E6 F#6 A5"), (19, "F#3 C#4 E4 B4 E5", "B5 C#6 E6 F#6"), (38, "E3 B3 F#4 G#4 B4", "B5 F#6 G#5 E6"), (57, "C#4 G#4 B4 E5 F#5", "B5 C#6 G#5 E6"), (74, "D3 A3 E4 F#4 C#5", "A5 C#6 E6 F#5"),
           (93, "B3 F#4 A4 C#5 E5", "A5 C#6 E6 B5"), (111, "E3 B3 E4 F#4 B4", "B5 E6 F#6 C#6"), (129, "F#3 C#4 E4 A4 B4", "A5 B5 C#6 E6"), (147, "D3 A3 E4 A4 C#5", "A5 E6 C#6 F#5"), (164, "A3 E4 B4 E5", "B5 E6 A5 C#6")]
    pad, glasses, secs = Loop(180, seed=31), Loop(180), 180
    rng, n = pad.rng, pad.n

    def air(k, f):
        return (1, 0.30, 0.16, 0.07, 0.035, 0.018, 0.01)[k - 1] / (1 + (f / 2600) ** 2) if k < 8 else 0.0

    for j, (at, notes, _) in enumerate(sky):
        end = sky[(j + 1) % len(sky)][0] + secs * (j + 1 == len(sky))
        for i, note in enumerate(notes.split()):
            a, z = at - rng.uniform(3.5, 7.5), end + rng.uniform(3.0, 6.5)
            fade, g = min(9.0, 0.4 * (z - a)), (0.9, 0.85, 0.75, 0.62, 0.5)[i] * rng.uniform(0.8, 1.1) * min(1, hz(note) / 220) ** 0.8
            pad.add(ensemble(note, z - a, air, cents=16, attack=fade, release=fade, seed=100 * j + i), a, 0.30 * g, pan=rng.uniform(-0.3, 0.3), send=0.8)
            pad.add(ensemble(note, z - a, lambda k, f: air(k, f) * (0.6 if k == 1 else 1), cents=95, attack=fade, release=fade, seed=900 + 100 * j + i), a, 0.10 * g, pan=rng.uniform(-0.5, 0.5), send=0.8)
            if i:
                rub = _rubbed(note, z - a, rng)
                pad.add(rub * swell(len(rub), 0.9 * fade, fade)[:, None], a + rng.uniform(-1, 1), 0.10 * g, send=0.9)
    at, last = 2.5, None
    while at < secs - 1:  # the glasses: far apart and never in step
        j = max(i for i, s in enumerate(sky) if s[0] <= at + 0.1)
        soon, coming = sky[(j + 1) % len(sky)][0] + secs * (j + 1 == len(sky)) - at < 5, sky[(j + 1) % len(sky)][1].split()
        pool_ = [x for x in sky[j][2].split() if x != last and not (soon and any((midi(x) - midi(y)) % 12 in (1, 11) for y in coming))]
        last = rng.choice(pool_)
        touched, answer = [(0, last)], [x for x in pool_ if abs(midi(x) - midi(last)) in (3, 4, 5, 7, 9, 12)]
        if answer and rng.random() < 0.33:
            touched.append((rng.uniform(0.7, 1.5), rng.choice(answer)))
        for late, note in touched:
            v, pan = 0.05 * rng.uniform(0.55, 1.0) * (0.7 if late else 1) * (880 / hz(note)) ** 0.25, rng.uniform(-0.75, 0.75)
            for echo, g, side in ((0, 1, 1), (1.37, 0.42, -0.8), (2.51, 0.27, 0.6), (4.03, 0.15, -0.3)):
                glasses.add(_glass(midi(note)), at + late + echo, v * g, pan=pan * side)
        at += rng.uniform(4.2, 9.5)
    night = space(((60, 5.0), (250, 8.0), (1000, 9.0), (2000, 7.5), (4000, 4.5), (8000, 1.8)), build=0.16, delay=0.03, seed=9)
    wind = curve(noise(n, -3, rng), lambda f: 1 / np.sqrt(1 + (900 / f) ** 4) / np.sqrt(1 + (f / 3000) ** 4)) * np.stack([drift(n, 17, rng, 0.3, 1), drift(n, 21, rng, 0.3, 1)], 1)
    glass = lowpass(glasses.dry, 3800, 1)
    layers = [(pad.dry + 0.55 * in_room(pad.wet, night), 0), (0.35 * glass + 0.9 * in_room(glass, night), -7.5), (wind, -33)]
    x = sum(y / np.sqrt((y**2).mean()) * db(level) for y, level in layers)
    x = curve(ride(x, 1.4, 4), lambda f: 1 / np.sqrt(1 + (120 / f) ** 4))
    save("stars", master(narrow(x, 0.85), high=7000, tilt=-0.5), dict(kind="music", zh="星河", en="Starfield", note="很空很轻，偶尔有一点玻璃声", scene=""))


def _call(path: tuple, seconds: float, rng: np.random.Generator) -> np.ndarray:
    """Something large and gentle, very far away: one long gliding cry out of a wide throat."""
    n = int(seconds * SR)
    t, grid = np.arange(n) / SR, np.arange(int(seconds * 60) + 2) / 60

    def unsteady(w):
        return np.interp(t, grid, np.convolve(rng.standard_normal(len(grid)), np.hanning(w), "same") / w**0.5)

    pitch = glide(path, n) + 0.10 * unsteady(25) + 0.16 * np.sin(TAU * np.cumsum(4.4 + 0.5 * unsteady(40)) / SR) * np.clip(1.6 * t / seconds, 0, 1)
    phase = np.cumsum(hz(0) * 2 ** (pitch / 12)) / SR
    x = sum(0.62 ** (k - 1) * np.sin(TAU * k * phase + 0.4 * k) for k in range(1, 12))
    x += 0.25 * curve(rng.standard_normal(n), lambda f: 1 / np.sqrt(1 + (300 / f) ** 4) / np.sqrt(1 + (f / 900) ** 4))
    x *= swell(n, 0.30 * seconds, 0.42 * seconds) * (1 + 0.22 * unsteady(9))
    x = curve(np.pad(x, (0, 4096)), peaks((300, 7, 0.7), (560, 6, 0.55), (980, 2, 0.5), (150, -3, 0.8)))
    return x / np.sqrt(np.mean(x**2))


def deepsea():
    """A drone on low G that never stops. Every three quarters of a minute other overtones light up; water moves overhead; something calls from far away."""
    secs = 184
    pad, far, bubbles = Loop(secs, seed=43), Loop(secs), Loop(secs)
    rng, n = pad.rng, pad.n
    # from, to, the overtones that are let through, the notes that lie over them (+ seconds they come later and leave earlier)
    scenes = [(-15, 47, (1, 2, 3, 4, 5, 6, 8, 10, 12, 16), ""), (34, 95, (1, 2, 3, 4, 5, 6, 8, 12), "E3+0 E4+3"),
              (84, 140, (1, 2, 4, 8, 16), "C4+8 E4+0 G3+0"), (128, 180, (1, 2, 3, 4, 6, 8, 9, 12, 18), "A3+3 E4+0")]
    light = {k: np.zeros(n) for k in range(1, 19)}
    for a, z, tones, notes in scenes:
        since = (np.arange(n) / SR - a) % secs
        inside = 0.5 - 0.5 * np.cos(np.pi * np.clip(np.minimum(since, z - a - since) / 13, 0, 1))
        for k in tones:
            light[k] = np.maximum(light[k], inside)
        for i, word in enumerate(notes.split()):
            note, late = word.split("+")
            begin, length = a + float(late), z - a - 2 * float(late)
            fade = min(17, 0.45 * length)
            pad.add(ensemble(note, length, lambda k, f: k**-2.0 / (1 + (f / 700) ** 2), cents=13, attack=fade, release=fade, seed=z + i), begin, 0.3, pan=rng.uniform(-0.45, 0.45), send=0.7)
    # two dim lights wander up and down the overtones; each overtone is three strings, hardly apart
    t, drone = np.arange(n) / SR, np.zeros((n, 2))
    lamps = [np.log2(170) + 2.1 * wander(n, 40, rng), np.log2(230) + 1.9 * wander(n, 67, rng)]
    for k, open_ in light.items():
        if open_.any():
            near = sum(np.exp(-0.5 * ((np.log2(49.0 * k) - lamp) / 0.40) ** 2) for lamp in lamps)
            loud = {1: 0.18, 2: 0.55, 3: 0.55}.get(k, 0.55 * (4 / k) ** 0.6) * (0.55 + 0.4 * near if k < 3 else 0.16 + near) * open_ * wander(n, 9, rng, 0.75, 1.1)
            for g, apart in ((1, 0), (0.38, rng.uniform(0.05, 0.12) * k**0.5), (0.28, -rng.uniform(0.04, 0.10) * k**0.5)):
                turns, p, side = round((49.0 * k + apart) * secs) / secs * t % 1.0, rng.uniform(0, TAU), rng.uniform(0.3, 1.2) if apart else 0.1
                drone += np.stack([np.sin(TAU * turns + p - side), np.sin(TAU * turns + p + side)], 1) * (g * loud)[:, None]
    # long swells pass overhead, and open the water as they do
    lift, at = np.zeros((n, 2)), 3.0
    while at < secs - 4:
        up, down, side = rng.uniform(3.6, 5.6), rng.uniform(5.5, 8.5), rng.uniform(-0.5, 0.5)
        e = swell(int((up + down) * SR), up, down) * rng.uniform(0.5, 1.0)
        lift[(np.arange(len(e)) + int(at * SR)) % n] += e[:, None] * np.array([1 - side, 1 + side])
        at += (up + down) * rng.uniform(0.62, 0.95)
    lift, water = 1 - np.exp(-lift), np.zeros((n, 2))
    for centre in np.arange(6.6, 11.2, 0.5):  # octaves above 1 Hz
        band = curve(noise(n, 0, rng), lambda f: np.exp(-0.5 * ((np.log2(f) - centre) / 0.33) ** 2))
        water += band / np.sqrt((band**2).mean()) * (0.10 + lift) * np.exp(-0.5 * ((centre - np.log2(110) - 2.6 * lift) / 0.8) ** 2) * 2 ** (-0.35 * (centre - 7.6))
    for at, path, length, pan, g in ((25, ((0, 55), (1.1, 57), (2.4, 62), (3.2, 63), (4.8, 59)), 5.0, -0.5, 1.0), (33, ((0, 50), (1.4, 48.5), (4.6, 43)), 5.0, 0.5, 0.65),
                                     (76, ((0, 62), (0.8, 67), (1.9, 69), (3.8, 64)), 4.2, 0.4, 0.75), (115, ((0, 57), (1.6, 55), (3.0, 60), (4.4, 64)), 4.8, -0.3, 0.9),
                                     (123, ((0, 48), (1.5, 52), (4.4, 48)), 4.8, 0.45, 0.6), (161, ((0, 57), (1.4, 60), (2.6, 64), (4.6, 62)), 5.0, 0.15, 0.85)):
        far.add(_call(path, length, rng), at, g, pan=pan)
    for at in (14, 52, 58, 97, 103, 146, 171):  # a few bubbles let go somewhere below
        for when in at + np.cumsum(rng.exponential(0.16, rng.integers(5, 12))):
            f, life = rng.uniform(260, 780), rng.uniform(0.02, 0.05)
            t = clock(7 * life)
            bubbles.add(np.sin(TAU * f * (t + 0.25 * t * t / t[-1])) * np.exp(-t / life) * (1 - np.exp(-t / 0.004)), when, rng.uniform(0.3, 1), pan=rng.uniform(-0.6, 0.6))
    deep = space(((60, 6.0), (250, 9.0), (700, 8.0), (2000, 3.5), (8000, 1.0)), build=0.12, delay=0.08, seed=13)
    calls, blub = lowpass(far.dry, 1100, 2), lowpass(bubbles.dry, 1000, 2)
    layers = [(drone, 0), (0.6 * pad.dry + 0.5 * in_room(pad.wet, deep), -5), (water, -5)]
    x = sum(y / np.sqrt((y**2).mean()) * db(level) for y, level in layers)
    for y, level in ((0.5 * calls + 0.8 * in_room(calls, deep), 5), (0.5 * blub + 0.6 * in_room(blub, deep), -5)):
        x += y / np.abs(y).max() * db(level)
    x = curve(x, lambda f: 1 / np.sqrt(1 + (75 / f) ** 4) * db(np.interp(np.log2(f), np.log2([60, 120, 300, 700, 1500]), [-3, -1.5, 2, 2.5, 0])))
    save("deepsea", master(narrow(ride(x, 1.4, 5), 0.85), high=4500), dict(kind="music", zh="深海", en="Deep sea", note="很低很暗，慢慢变化", scene="sea"))


PIECES = ["moonlight", "rhodes", "strings", "choir", "stars", "deepsea"]

if __name__ == "__main__":
    import sys
    for name in sys.argv[1:] or PIECES:
        globals()[name]()
