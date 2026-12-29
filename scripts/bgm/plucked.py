"""Pieces for strings, bamboo, struck metal and small tines.

    python plucked.py              every piece
    python plucked.py harp bowls   only these

The instruments here are built from what the real ones do. A string swings in two planes that die away at
different speeds, and is heard only through its wooden body; a body is a few known low modes and many
chance ones; a room is the first echoes of its walls and then a diffuse rest.
"""
from synth import *

LEAD = 0.03  # a finger first pulls the string aside, then lets go: sounds start this much before the note


# ------------------------------------------------------------------ strings, wood, rooms
def ring(n: int, f: float, rate: float, first: complex = 1.0) -> np.ndarray:
    """first * exp((2 pi i f - rate) t) for n samples: one dying mode, written by doubling what is already there."""
    z, k, per = np.empty(n, complex), 1, (TAU * 1j * f - rate) / SR
    z[0] = first
    while k < n:
        m = min(k, n - k)
        np.multiply(z[:m], np.exp(per * k), out=z[k : k + m])
        k += m
    return z


def string(pitch, seconds: float, force: float = 0.5, at: float = 0.25, soft: float = 1400, life=(7.0, 0.35, 0.22), stiff: float = 3e-5,
           plane: float = 0.8, node: int = 1, seed: int = 0, stop: float = 0.05) -> np.ndarray:
    """A plucked string as its bridge feels it. pitch: a note, or Hz for every sample (slides, vibrato).
    at: where the finger plucks (part of the length). soft: Hz above which the fingertip rounds the edge off.
    life: seconds to die away, and what the loss per second gains with each kHz and kHz². plane: 0 swings only
    towards the box (loud, short), pi/2 only along it (faint, long). node: a light finger on 1/node of the
    string leaves only every node-th partial (harmonics). stop: seconds in which the note is ended."""
    rng, n = np.random.default_rng(seed), int(seconds * SR)
    slides = np.ndim(pitch) > 0
    f0 = float(pitch[0]) if slides else hz(pitch)
    n = min(n, len(pitch)) if slides else n
    t = np.arange(n) / SR
    sharp = 0.004 * force**2 * 0.11 * (1 - np.exp(-t / 0.11))  # seconds gained: tighter, so sharper, while it swings wide
    settled = sharp[-1]
    early = sharp[: SR // 2] - settled
    if slides:
        phase = TAU * (np.cumsum(pitch[:n]) / SR - pitch[0] / SR + f0 * sharp)
    soft = soft * (0.5 + force) * rng.uniform(0.8, 1.25)
    x, start = np.zeros(n), 0.0
    for k in range(1, 90):
        ratio = k * np.sqrt(1 + stiff * k * k)
        fk = ratio * f0
        if fk > 11000:
            break
        a = np.sin(np.pi * k * at) / k / np.sqrt(1 + (fk / soft) ** 2) / (1 + (fk / (3.2 * soft)) ** 2) * rng.uniform(0.85, 1.15)
        if k % node:
            a *= 0.012 * node  # the light finger is not a perfect damper
        loss = 1 / life[0] + life[1] * fk / 1000 + life[2] * (fk / 1000) ** 2
        for share, extra, side in ((np.cos(plane), rng.lognormal(-0.2, 0.5) / life[0], -1), (0.75 * np.sin(plane), 0.0, 1)):
            rate, off = 6.91 * (loss + extra), side * rng.uniform(0.05, 0.3) * k**0.5
            m = min(n, int((np.log(abs(a) + 1e-9) + 10.5) / rate * SR) + 1)
            if m < 100:
                continue
            if slides:
                x[:m] += a * share * np.exp(-rate * t[:m]) * np.cos(ratio * phase[:m] + TAU * off * t[:m])
            else:
                z, bent = ring(m, fk + off, rate, a * share * np.exp(TAU * 1j * fk * settled)), min(m, len(early))
                z[:bent] *= np.exp(TAU * 1j * fk * early[:bent])
                x[:m] += z.real
            start += a * share
    x *= swell(n, 0, stop)
    pull = start * (0.5 - 0.5 * np.cos(np.pi * np.arange(int(LEAD * SR)) / (LEAD * SR)))
    return np.concatenate([pull, x]) * force


def skin(rng, seconds: float = 0.03, centre: float = 2500, width: float = 1.6, peak: float = 0.5) -> np.ndarray:
    """A fingertip leaving or stroking a string: a short breath of noise, loudest at `peak` of its length."""
    n = max(64, int(seconds * SR))
    y = curve(rng.standard_normal(n + 1024), lambda f: np.exp(-0.5 * (np.log2(f / centre) / (width / 2)) ** 2))[:n]
    u = np.arange(n) / n
    e = np.where(u < peak, np.sin(np.pi / 2 * u / peak) ** 2, np.cos(np.pi / 2 * (u - peak) / (1 - peak)) ** 2)
    y = y * e
    return y / np.abs(y).max()


def squeak(rng, seconds: float = 0.18, low: float = 1100, high: float = 2100) -> np.ndarray:
    """The left hand sliding along a wound string: a whisper whose pitch follows the speed of the hand."""
    n = int(seconds * SR)
    u, shake = np.arange(n) / n, lowpass(rng.standard_normal((n + 512, 1)), 260)[:n, 0]
    phase = TAU * np.cumsum(low + (high - low) * np.sin(np.pi * u) ** 0.7) / SR + 18 * shake
    return (np.sin(phase) + 0.35 * np.sin(2 * phase + 1)) * np.sin(np.pi * u) ** 1.5 * rng.uniform(0.5, 1)


@lru_cache(maxsize=16)
def wood(low: tuple, upto: float = 9000, gap: float = 45, q: float = 32, dark: float = 2600, fall: float = 1.0, direct: float = 0.10, spread: float = 0.6, seed: int = 1) -> np.ndarray:
    """How a wooden box answers its bridge, at two ears. low: the modes one knows (Hz, dB, Q); above them the
    grain decides: a mode every `gap` Hz or so. Above `dark` Hz it radiates less and less."""
    rng, n = np.random.default_rng(seed), int(0.4 * SR)
    t, out, f, known = np.arange(n) / SR, np.zeros((n, 2)), low[-1][0], list(low)
    while f < upto:
        f += gap * rng.uniform(0.4, 1.6)
        known.append((f, rng.normal(-3, 4), q * rng.uniform(0.7, 1.4)))
    for i, (f, db, sharp) in enumerate(known):
        life = sharp / (np.pi * f)
        g = 10 ** (db / 20) / life / (1 + (f / dark) ** 2) ** (fall / 2)
        far = spread * min(1, (f / 500) ** 1.5) if i >= 2 else 0.05
        out += g * np.exp(-t / life)[:, None] * np.sin(TAU * f * t)[:, None] * (1 + far * rng.normal(0, 1, 2))
    out *= (0.5 + 0.5 * np.cos(np.pi * np.clip(t / 0.4, 0, 1)))[:, None]
    H = np.abs(np.fft.rfft(out, axis=0))
    fr = np.fft.rfftfreq(n, 1 / SR)
    out /= np.sqrt((H[(fr > 90) & (fr < 1500)] ** 2).mean())
    out[0] += direct
    return out


@lru_cache(maxsize=16)
def chamber(size=(6.4, 4.8, 3.0), t60: float = 1.6, bright: float = 0.35, wall: float = 0.30, tail: float = 1.0, seed: int = 5) -> np.ndarray:
    """A room one can picture: the first echoes from walls, floor and ceiling (mirrored sources), then the rest."""
    src, ear = np.array([0.43, 0.36, 0.33]) * size, np.array([0.53, 0.70, 0.42]) * size
    n = int(0.09 * SR)
    early = np.zeros((9, n, 2))
    for ijk in np.ndindex(9, 9, 7):
        cell = np.array(ijk) - (4, 4, 3)
        image = cell * size + np.where(cell % 2, np.array(size) - src, src)
        bounces = int(np.abs(cell).sum())
        if not 0 < bounces < 9:
            continue
        for c, side in enumerate((-1, 1)):
            way = image - (ear + np.array([0.12 * side, 0, 0]))
            d = np.sqrt((way**2).sum())
            i = d / 343 * SR
            face = 0.6 + 0.4 * (way @ np.array([0.62 * side, -0.78, 0])) / d
            if i < n - 2:
                g = face * (1 - wall) ** (bounces / 1.3) / d
                early[bounces, int(i) : int(i) + 2, c] += g * np.array([1 - i % 1, i % 1])
    first = sum(lowpass(early[b], 7500 / b**0.8, 1) for b in range(1, 9)) * swell(n, 0, 0.045)[:, None]
    rest = hall(t60, bright, 0.012, seed).copy()
    first /= np.sqrt((first**2).sum(0).mean())
    rest[:n] += first / max(tail, 1e-3)
    return rest / np.sqrt((rest**2).sum(0).mean())


def halo(notes, life: float = 4.0, top: int = 6, seed: int = 2) -> np.ndarray:
    """Strings nobody plays, ringing along: a room response made of their partials."""
    rng, t, out = np.random.default_rng(seed), clock(life * 1.2), 0.0
    for note in notes:
        for k in range(1, top + 1):
            f = k * hz(note) * 2 ** (rng.normal(0, 1.5) / 1200)
            out = out + (np.exp(-6.91 * t * (0.7 + 0.3 * k) / life) * k**-0.8)[:, None] * np.sin(TAU * f * t[:, None] + rng.uniform(0, TAU, 2))
    out *= ((1 - np.exp(-t / 0.03)) * swell(len(t), 0, 0.4))[:, None]
    return out / np.sqrt((out**2).sum(0).mean())


def even(x: np.ndarray, amount: float = 0.7, back: float = 0.5, ahead: float = 0.05, floor: float = 0.07) -> np.ndarray:
    """A patient hand on the fader: it goes down just before something louder comes and rises again slowly, so
    no note stands out and quiet endings carry on. amount 0 (nothing) .. 1 (everything equally loud).
    It sees `ahead` seconds and no further: earlier, the room would seem to close before every note."""
    n = len(x)
    power, i = (curve(x, lambda f: 1 / np.sqrt(1 + (80 / f) ** 2)) ** 2).mean(1), np.arange(n) / SR
    P, until = np.fft.rfft(power), np.roll(i[::-1], 1)
    past, coming = (np.fft.irfft(P * np.fft.rfft(w / w.sum()), n) for w in (np.exp(-i / back), 0.5 + 0.5 * np.cos(np.pi * np.minimum(until / ahead, 1))))
    level = np.sqrt(np.maximum(np.maximum(past, coming), 0) / power.mean() + floor**2)
    w = np.exp(-0.5 * (np.minimum(i, n / SR - i) / 0.012) ** 2)
    return x * np.fft.irfft(np.fft.rfft(level**-amount) * np.fft.rfft(w / w.sum()), n)[:, None]


def finish(name: str, x: np.ndarray, rng, info: dict, calm: float = 0.7, back: float = 0.5, wide: float = 1.0, high: float = 8000, tilt: float = -0.7, breath: float = 0.0006) -> None:
    """The last steps, the same for every piece: even out, set the width, add the quiet of the room, save."""
    x = even(x / np.sqrt((x**2).mean(0)) * 0.06, calm, back)
    middle = x.mean(1, keepdims=True)
    x = middle + (x - middle) * wide + lowpass(noise(len(x), -4.5, rng), 2500) * breath
    save(name, master(x, high=high, tilt=tilt), dict(kind="music", **info))


def rubato(steps: int, seconds: float, rng, phrase: int, slow: float = 0.05, loose: float = 0.012) -> np.ndarray:
    """Start of every step (and the end). A player lingers at the end of each phrase and is never a clock."""
    u = (np.arange(steps) % phrase) / phrase
    pace = 1 + slow * (np.clip((u - 0.72) / 0.28, 0, 1) ** 2 * 2.2 - 0.5 * np.sin(np.pi * u))
    walk = np.convolve(np.pad(rng.normal(0, 1, steps), 8, mode="wrap"), np.hanning(17), "valid") * loose
    at = np.concatenate([[0], np.cumsum(pace + walk)])
    return at / at[-1] * seconds


# ------------------------------------------------------------------ pieces
def guitar():
    """Nylon strings, capo on the second fret (sounds in A), 40 bars. Thumb, arpeggio and a few melody notes (')."""
    song = """
    3x0003 6+1' . 4 3 2 . 3 1:0'     | 2x0230 6 . 4 3 2' . 1' .        | 022030 6+1:3' . 5 4 3 . 2 1:0' | x32000 5 . 4 3 2' . 1' .
    x20033 5+2' . 4 3 1' . 3 .       | x02010 5+1' . 4 3 . 2' 3 .      | xx0010 4 . 3 2:3' . 1' . 2     | 3x0003 6+2:3' . 4 3 . 2' . .
    3x0003 6 . 4 3 2 . 2:3' 1'       | 2x0230 6+1:5' . 4 3 . 1:2' 3 .  | 022030 6+1:3' . 5 4 3 . 1:0' . | x32030 5 . 4 3 2' . 1' 3
    x02010 5+1' . 4 3 2' . 3 .       | x20033 5+2' . 4 3 . 1' . 3      | xx0010 4+1' . 3 2 . 2:3' . .   | 022000 6+2' . 5 4 3 . . .
    x32000 5 . 3 2 1' . . 3          | x32000 4 . 3 1:2' . 1' . .      | x20033 5 . 4 2' . . 3 .        | 020002 6 . 5 4 . 2' 3 .
    x02010 5 . 4 3 2' . . 3          | x02010 5 . 3 1' . 2' . .        | xx3210 4 . 3 2 1' . . 2        | xx0010 4 . 3 2' . 1' . .
    3x0003 6+2+1' . 4 3 . . 3 .      | 2x0230 6+3+1:2' . 4 . 2 . 1' .  | 022000 6+3+1' . 5 4 . 3 . 2:3' | x32000 5+2' . 4 3 . 1' . 2
    x20033 5+2' . 4 3 1' . . 3       | x02010 5+1' . 4 3 . 2' . .      | xx0010 4 . 3 2:3' . . 2' .     | 3x0003 6+2' . 4 3 . . . .
    x32000 5 . 4 3 1' . 2 .          | x20033 5 . 4 3 2' . . .         | x02010 5 . 4 3 2' . 3 .        | 022030 6 . 5 4 3 . . .
    x32030 5 . 4 . 2' . 1' .         | x20003 5 . 4 3 . . 1' .         | xx0010 4 . 3 2 . 1' . .        | 3x0003 6 . 4 3 2 . . .
    """
    bars = [b.split() for line in song.strip().splitlines() for b in line.split("|")]
    tape = Loop(176, seed=8)
    rng, tuning = tape.rng, {6: 42, 5: 47, 4: 52, 3: 57, 2: 61, 1: 66}  # with the capo
    grid = rubato(len(bars) * 8, tape.seconds, rng, 32)
    notes = []  # start, string, fret, force, melody
    for b, (shape, *steps) in enumerate(bars):
        frets = {6 - i: c for i, c in enumerate(shape)}
        arc = 0.90 + 0.10 * np.sin((b % 8 + 0.5) / 8 * np.pi) - 0.05 * (b >= 32)
        for i, step in enumerate(steps):
            if step == ".":
                continue
            for j, one in enumerate(sorted(step.split("+"), reverse=True)):  # thumb first, then the fingers
                name, sung = one.rstrip("'"), one.endswith("'")
                s, _, fret = name.partition(":")
                force = (0.60 if sung else 0.44 if i == 0 else 0.34) * arc * rng.lognormal(0, 0.14)
                at = grid[b * 8 + i] + j * rng.uniform(0.02, 0.045) + rng.normal(0, 0.010) + 0.015 * sung
                notes.append((at, int(s), int(fret or frets[int(s)]), force, sung, b))
    notes.sort()
    for i, (at, s, fret, force, sung, b) in enumerate(notes):
        later = [m for m in notes[i + 1 :] + [(m[0] + tape.seconds, *m[1:5], m[5] + 40) for m in notes[:60]] if m[1] == s]
        end = later[0][0] - 0.02
        for c in range(b + 1, b + 4):  # when the chord changes the left hand leaves a string, or lands on it
            if bars[c % 40][0][6 - s] not in (str(fret), "x" if fret == 0 else str(fret)):
                end = min(end, grid[c * 8] + rng.uniform(0.0, 0.05)) if c <= 40 else end
                break
        low = s >= 4
        x = string(tuning[s] + fret + 0.03 * np.sin(s * 7.7), min(7.5, max(0.25, end - at)), force, 0.18 * 2 ** (fret / 12) * rng.uniform(0.85, 1.15), 2100 if low else 1800 if s == 3 else 2600,
                   (12.0 - 0.2 * fret, 0.20, 0.12) if low else (9.0 - 0.15 * fret, 0.17, 0.10), 6e-5 if s == 3 else 3e-5, rng.uniform(0.6, 1.1), seed=i, stop=0.06)
        tape.add(x, at - LEAD, 0.9 if low else 1.0, send=0)
        tape.add(skin(rng, rng.uniform(0.018, 0.035), 2200 if low else 3200, peak=0.7), at - 0.022, (0.09 if low else 0.055) * force * rng.uniform(0.5, 1.6), send=0)
        if rng.random() < 0.5:  # the finger comes to rest on the string a moment earlier
            tape.add(skin(rng, 0.012, 1300, peak=0.2), at - rng.uniform(0.07, 0.13), 0.03 * rng.uniform(0.4, 1.4), send=0)
    for b in (3, 9, 14, 21, 27, 34, 38):
        tape.add(squeak(rng, rng.uniform(0.12, 0.22)), grid[b * 8] - rng.uniform(0.08, 0.16), rng.uniform(0.007, 0.016), send=0)
    box = wood(((101, 2, 26), (198, 6, 28), (232, 1, 26), (285, -1, 28), (392, 3, 32), (436, 0, 30), (520, 1, 34), (610, 0, 34)), dark=3000, seed=3)
    near = in_room(highpass(tape.dry, 80, 3), box)
    x = near + 0.05 * in_room(near, halo(tuning.values(), 5.0)) + 0.65 * in_room(near, chamber((6.4, 4.8, 3.0), 2.8, 0.35))
    finish("guitar", x, rng, dict(zh="木吉他", en="Nylon guitar", note="手指慢慢拨着尼龙弦", scene="guitar"))


def harp():
    """Concert harp, B flat. Broken chords rise (first part), fall (second), and do both (third); each has its
    air. Strings that belong to the next chord ring on, the others are quietly damped with the palm."""
    tape = Loop(176, seed=12)
    rng = tape.rng
    # the wave, then its answer, in the order played. A dot is a real rest: the low string before it rings on through it
    song = """
    Bb2 F3 Bb3 D4 F4 C5 D5 F5 / D5 C5 F4        | G3 D4 F4 Bb4 D5 F5 A5 / F5 D5 Bb4
    Eb3 Bb3 Eb4 G4 Bb4 F5 G5 / F5 Bb4 G4        | F3 C4 Eb4 G4 Bb4 C5 Eb5 / C5 Bb4 G4 F2 .
    D3 Bb3 F4 Bb4 C5 F5 Bb5 / F5 C5 Bb4         | Eb3 Bb3 G4 Bb4 D5 G5 Bb5 / G5 D5 Bb4
    C3 G3 Eb4 G4 Bb4 F5 G5 / F5 Bb4 G4          | F3 C4 Eb4 G4 Bb4 C5 / Bb4 G4 C5 F2 .
    Bb5 F5 D5 Bb4 F4 D4 G3 / D5 F5 C5           | A5 F5 C5 A4 F4 C4 D3 / C5 A4 F4
    G5 F5 Bb4 G4 Eb4 Bb3 C3 / G4 Bb4 Eb5        | F5 D5 Bb4 F4 D4 Bb3 F3 / Bb4 D5 C5 F2 .
    Gb3 Db4 Bb4 Db5 F5 Ab5 / F5 Db5 Bb4         | G5 C5 Bb4 Eb4 C4 F3 / Bb4 C5 F5
    Bb2 F3 D4 C5 / D5 C5 F4                     | F5 D5 Bb4 F4 D4 G3 / Bb4 D5
    Eb3 Bb3 G4 Bb4 F5 / D5 Bb4 G4               | C5 G4 Eb4 C4 F3 / G4 Bb4 F2 .
    Bb3 F4 C5 D5 / C5 Bb4 F4                    | Bb2 F3 D4 F4 Bb4 / C5 F4 Bb2 .
    """
    parts = [p.split() for line in song.strip().splitlines() for p in line.split("|")]
    notes, placed, t = [], [], 0.55
    for i, line in enumerate(parts):
        cut = line.index("/")
        wave, answer = line[:cut], [n for n in line[cut + 1 :] if n != "."]
        falling, m, pace = midi(wave[0]) > midi(wave[-1]), len(wave), rng.uniform(0.86, 1.16)  # no two waves are equally fast
        placed.append((t, 4))
        for j, note in enumerate(wave):
            u = j / (m - 1)
            force = 0.42 - 0.10 * u if falling else 0.25 + 0.19 * u  # grows as it climbs, sinks as it falls
            force *= (0.46, 0.68, 0.88)[j] if j < 3 else 1  # and rises out of what is still ringing
            notes.append((t + rng.normal(0, 0.012), note, force * (rng.uniform(0.70, 1.22) if j else 1), i))
            t += (0.44 + 0.14 * u if falling else 0.60 - 0.86 * u + 0.80 * u * u) * pace * rng.uniform(0.90, 1.12)
        t += rng.uniform(0.5, 0.9)
        placed.append((t, len(answer)))
        for j, note in enumerate(answer):
            notes.append((t, note, (0.34 - 0.03 * j) * rng.uniform(0.80, 1.18), i))
            t += (0.78 + 0.18 * j) * pace * rng.uniform(0.92, 1.1)
        t += rng.uniform(1.0, 1.4) + 1.6 * (line[-1] == ".")
    stretch = tape.seconds / (t - 0.55)
    notes = [((a - 0.55) * stretch + 0.55, *rest) for a, *rest in notes]
    for i, (t, fingers) in enumerate(placed):
        t = (t - 0.55) * stretch + 0.55
        for j in range(fingers):  # the fingers find their strings before they play
            tape.add(skin(rng, rng.uniform(0.006, 0.016), rng.uniform(500, 2000), 1.8, 0.2), t - 0.50 + 0.09 * j + rng.uniform(-0.03, 0.03), 0.030 * rng.uniform(0.3, 1.5), send=0)
        if i % 2 == 0:  # the palm that quiets the last chord
            tape.add(skin(rng, rng.uniform(0.04, 0.08), rng.uniform(260, 480), 1.8, 0.4), t + rng.uniform(0.02, 0.12), 0.024 * rng.uniform(0.4, 1.3), send=0)
        if i // 2 in (12, 13, 14) and i % 2 == 0:  # C, G and D flat, and back: the pedals
            tape.add(skin(rng, 0.11, 130, 1.6, 0.3), t - 0.9, 0.016, send=0)
            tape.add(skin(rng, 0.02, 700, 2.0, 0.4), t - 0.86, 0.006, send=0)
    for k, (at, note, force, i) in enumerate(notes):
        m, end = midi(note), at + 10.0
        for at2, note2, _, i2 in notes[k + 1 :] + [(a + tape.seconds, b, c, d + len(parts)) for a, b, c, d in notes[:24]]:
            if note2 == note:
                end = min(end, at2 - 0.03)
                break
            chord = [midi(x) for x in parts[i2 % len(parts)] if x not in "/."]
            rubs = m < 69 and (m - min(chord)) % 12 in (1, 11)  # a semitone away from the new bass
            if i2 > i and (m < 57 or rubs or m % 12 not in {c % 12 for c in chord}):
                end = min(end, at2 + (0.5 if m < 57 else 0.2))
                break
        life = 26.0 * 2 ** (-(m - 46) / 20) * (1 + 0.22 * np.sin(m * 5.3))  # no two strings are alike
        thumb = rng.random() < 0.3  # brighter than the other fingers
        x = string(m + 0.035 * np.sin(m * 12.9), max(0.5, end - at), force, rng.uniform(0.20, 0.28) if thumb else rng.uniform(0.30, 0.45), (3100 if thumb else 2200) * rng.uniform(0.75, 1.3) + 12 * (m - 46), (life, 0.09, 0.08), 6e-5, rng.uniform(0.4, 1.2), seed=k, stop=0.45)
        tape.add(x, at - LEAD, 1.0, send=0)
        tape.add(skin(rng, rng.uniform(0.015, 0.045), rng.uniform(1700, 3200), peak=0.7), at - 0.026, 0.15 * force * rng.uniform(0.2, 1.8), send=0)
    box = wood(((118, 1, 18), (152, 3, 20), (188, 3, 22), (244, 2, 24), (302, 2, 26), (371, 2, 28), (440, 1, 28)), gap=48, q=30, dark=2600, fall=1.0, spread=0.6, seed=9)
    near = in_room(highpass(tape.dry, 60, 2), box)
    near += 0.08 * in_room(near, halo([46 + 12 * o + d for o in range(4) for d in (0, 2, 4, 5, 7, 9, 11)], 6.0, 4))
    x = near + 0.75 * in_room(near, chamber((14.0, 10.0, 6.5), 4.8, 0.35, seed=7))
    finish("harp", x, rng, dict(zh="竖琴", en="Harp", note="慢慢升起，又慢慢落下", scene=""), 0.66, high=8000)


def silk(note: float, open_note: float, seconds: float, marks: list[str], rng) -> tuple[np.ndarray, np.ndarray]:
    """The left hand on a guqin string: pitch in Hz for every sample, and the whisper of the sliding finger.
    marks: up (slides into the note from below), down (from above), yin (narrow sway), nao (wide sway),
    and "1.4>G3": from second 1.4 on it moves to G3 without a new pluck."""
    n = int(seconds * SR)
    t, points = np.arange(n) / SR, [(0.0, note)]
    if "up" in marks:
        points = [(0.0, max(open_note + 0.1, note - rng.uniform(1.2, 2.0))), (0.05, max(open_note + 0.1, note - 1.1)), (rng.uniform(0.20, 0.30), note)]
    if "down" in marks:
        points = [(0.0, note + rng.uniform(1.0, 1.6)), (0.08, note + 0.9), (rng.uniform(0.28, 0.40), note)]
    for mark in marks:
        if ">" in mark:
            when, to = mark.split(">")
            points += [(float(when), points[-1][1]), (float(when) + 0.16 + 0.09 * abs(midi(to) - points[-1][1]), midi(to))]
    pitch = glide(points, n)
    hand = np.abs(np.gradient(lowpass(pitch, 30))) * SR  # semitones per second
    still = lowpass((hand < 1.5).astype(float), 3)
    for name, depth, fast, slow, begin, last in (("yin", 0.13, 4.6, 3.4, 0.38, 1.5), ("nao", 0.34, 3.1, 2.0, 0.45, 2.2)):
        if name in marks:
            u = np.clip(t - begin, 0, None)
            turn = TAU * np.cumsum(slow + (fast - slow) * np.exp(-u / 1.2) + 0.25 * lowpass(rng.standard_normal(n), 2) * 90) / SR
            turn -= turn[min(n - 1, int(begin * SR))]
            pitch = pitch + depth * np.sin(turn) * (1 - np.exp(-u / 0.25)) * np.exp(-u / last) * (t > begin) * still
    hand = np.abs(np.gradient(pitch)) * SR
    grain = curve(rng.standard_normal(n), lambda f: np.exp(-0.5 * (np.log2(f / 1500) / 0.9) ** 2))
    return hz(0.0) * 2 ** (pitch / 12), grain * lowpass(np.minimum(hand, 14) ** 0.8, 18) * np.exp(-t / 3.0)


def guqin_box(x: np.ndarray) -> np.ndarray:
    """Long, narrow and thick-walled: it speaks low and soft and keeps the lowest tones to itself."""
    box = wood(((88, -5, 14), (131, 1, 16), (178, 3, 17), (236, 2, 18), (312, 3, 18), (424, 3, 18), (540, 2, 20)), gap=60, q=20, dark=1700, fall=1.3, direct=0.06, spread=0.35, seed=6)
    return in_room(highpass(x, 70, 2), box)


def guqin():
    """Seven silk strings, F mode (C D F G A). Harmonics, a low part, a singing part, low again, harmonics.
    how+string (h harmonic, o open, s stopped), note, force, seconds until the next, marks of the left hand."""
    song = """
    h7 D4 .38 1.6 | h6 C4 .35 1.2 | h5 A3 .35 1.9 | h6 C4 .36 1.1 | h4 G3 .24 0.03 | h7 D4 .37 3.0
    h3 F4 .38 1.6 | h7 D4 .29 1.2 | h6 C4 .35 1.7 | h5 A3 .35 1.2 | h4 G3 .35 1.4 | h3 F3 .38 0.0 | h6 C4 .26 3.2
    h7 A4 .28 1.5 | h6 G4 .28 1.3 | h3 F4 .30 1.9 | h7 D4 .31 1.3 | h6 C4 .32 0.03 | h3 F3 .30 3.0
    o1 C2 .37 1.4 | s3 G2 .40 1.3 up | s3 A2 .42 2.3 up yin | o4 G2 .35 1.3 | o3 F2 .39 2.8
    o2 D2 .36 1.4 | s4 A2 .39 1.3 up | s5 C3 .44 3.1 up yin 1.5>D3 | o5 A2 .36 1.4 | o4 G2 .37 2.8
    s5 D3 .43 1.6 down | s5 C3 .39 1.2 | o5 A2 .37 1.7 | s3 G2 .40 1.3 up | o3 F2 .39 0.02 | s6 F3 .37 3.0 yin
    s7 F3 .41 1.5 up | s7 G3 .41 1.3 | s7 A3 .43 2.1 up nao | o6 C3 .25 0.02 | s7 C4 .41 3.0 up yin 1.3>A3 2.1>G3 | o3 F2 .22 0.02 | s6 F3 .29 2.9 yin
    o4 G2 .32 1.4 | s6 G3 .41 1.3 up | s6 A3 .43 2.3 yin | s6 G3 .40 1.2 | s6 F3 .40 1.3 | o7 D3 .38 1.6 | o6 C3 .37 2.9
    o3 F2 .33 1.3 | s7 A3 .42 1.3 up | s7 C4 .44 1.3 | o2 D2 .27 0.02 | s7 D4 .42 2.8 up nao 1.8>C4 | s7 A3 .41 1.7 down | s6 G3 .40 1.4 yin | o3 F2 .35 0.02 | s6 F3 .39 3.0
    o6 C3 .22 0.02 | s7 C4 .39 2.1 down yin | s7 A3 .40 1.4 | o4 G2 .24 0.02 | s7 G3 .38 2.6 1.0>A3 1.7>G3 | s6 F3 .37 1.4 | s6 D3 .40 1.9 up | o6 C3 .36 2.9
    o1 C2 .33 1.4 | s5 C3 .40 1.4 up | s5 D3 .41 2.6 yin 1.5>C3 | o5 A2 .36 1.5 | o4 G2 .35 1.4 | s3 A2 .39 2.9 yin 1.7>G2 | o3 F2 .38 3.0
    h6 C4 .31 1.5 | h7 D4 .32 1.3 | h3 F4 .34 1.9 | h6 C4 .27 1.5 | h5 A3 .31 1.5 | h4 G3 .32 1.8 | h3 F3 .35 0.03 | h6 C4 .24 3.4
    """
    tape = Loop(180, seed=31)
    rng, open_strings = tape.rng, dict(zip("1234567", (midi(x) for x in "C2 D2 F2 G2 A2 C3 D3".split())))
    lines = [[one.split() for one in line.split("|")] for line in song.strip().splitlines()]
    total, notes, t, soft = sum(float(one[3]) for line in lines for one in line), [], 0.4, 0.7
    for line in lines:
        for how, note, force, wait, *marks in line:
            notes.append((t, how, midi(note), float(force) * soft * rng.uniform(0.94, 1.06), marks))
            t += float(wait) * tape.seconds / total * (rng.uniform(0.95, 1.05) if float(wait) > 0.1 else 1)
            soft = soft if float(wait) < 0.1 else 0.7 if float(wait) > 2.2 else 1.0  # after a rest it begins gently
    stretch = tape.seconds / (t - 0.4)
    notes = [((a - 0.4) * stretch + 0.4, *rest) for a, *rest in notes]
    for i, (at, (how, s), m, force, marks) in enumerate(notes):
        base, end = open_strings[s], at + 13.0
        for at2, (how2, s2), m2, *_ in notes[i + 1 :] + [(a + tape.seconds, *rest) for a, *rest in notes[:12]]:
            low = m < 48 and m2 < 48 and 0 < abs(m2 - m) < 3 and how2 != "h"  # two low neighbours would growl
            if s2 == s or low:
                end = min(end, at2 + (0.5 if s2 != s else -0.03))
                break
        seconds, thick = max(0.5, end - at), 1.0 - 0.07 * (int(s) - 1)
        if how == "h":
            k = int(round(2 ** ((m - base) / 12)))  # the finer the harmonic, the firmer the finger
            x = string(base, seconds, force * (0.2 + 0.35 * k), 0.125, 2300, (16.0, 0.10, 0.08), 2e-5, rng.uniform(0.7, 1.0), node=k, seed=i, stop=0.3)
        else:
            f, whisper = silk(m, base, seconds, marks, rng)
            life = (18.0, 0.16, 0.16) if how == "o" else (12.0, 0.16, 0.18)
            x = string(f, seconds, force, 0.115 * 2 ** ((m - base) / 12) * rng.uniform(0.9, 1.1), 1500 + 700 * (m < 48), life, 3e-5 * thick, rng.uniform(0.6, 1.0), seed=i, stop=0.12 if s2 == s else 0.6)
            tape.add(whisper, at, 0.0045 * force, send=0)
        tape.add(x, at - LEAD, 1.0, send=0)
        tape.add(skin(rng, rng.uniform(0.012, 0.03), 1900, peak=0.6), at - 0.018, 0.10 * force * rng.uniform(0.4, 1.4), send=0)
    near = guqin_box(tape.dry)
    near += 0.08 * in_room(near, halo(open_strings.values(), 8.0, 5))
    x = near + 0.55 * in_room(near, chamber((7.5, 5.5, 3.6), 3.6, 0.28, seed=8))
    finish("guqin", x, rng, dict(zh="古琴", en="Guqin", note="一句一句，中间留着安静", scene="guqin"), 0.75, wide=0.9, high=7000)


# ------------------------------------------------------------------ struck metal and tines
def struck(parts, seconds: float, contact: float = 0.0015, bend: float = 0.0, seed: int = 0, released: bool = False) -> np.ndarray:
    """A struck object in stereo. parts: (Hz, strength, seconds to die away, spread in Hz). No shell or tine is
    perfectly even, so each mode is a small cluster that beats, and the two ears hear it at different angles.
    contact: seconds that finger or mallet stay on it, which keeps high modes quiet. released: let go, not hit."""
    rng, x = np.random.default_rng(seed), np.zeros((int(seconds * SR), 2))
    n, early = len(x), clock(min(seconds, 0.5))
    for f, a, life, spread in parts:
        a, m = a / (1 + (1.7 * f * contact) ** 2), min(n, int(1.25 * life * SR))
        if m < 64 or a < 1e-5:
            continue
        share, p = rng.uniform(0.15, 0.40), rng.uniform(-0.4, 0.4) + released * np.pi / 2
        cluster = [(0.0, 1.0, p, 0.0)]
        if spread:
            turn = rng.uniform(0.3, 0.9) * min(1, f / 600)
            cluster = [(0.0, 1 - share, p, 0.0), (spread * rng.uniform(0.8, 1.2), share, rng.uniform(0, TAU), turn), (-spread * rng.uniform(0.8, 1.4), share * rng.uniform(0.2, 0.8), rng.uniform(0, TAU), -turn)]
        for off, w, q, turn in cluster:
            z = ring(m, f + off, 6.91 / life, a * w * np.exp(1j * q))
            if bend:
                k = min(m, len(early))
                z[:k] *= np.exp(-TAU * 1j * f * bend * 0.05 * np.exp(-early[:k] / 0.05))
            z *= swell(m, 0, m / SR / 5)
            x[:m, 0] += z.imag * np.cos(turn) - z.real * np.sin(turn)
            x[:m, 1] += z.imag * np.cos(turn) + z.real * np.sin(turn)
    x[: len(early)] *= (1 - np.exp(-((early / (contact / 2.5)) ** 2)))[:, None]
    return x


def tine(note, force: float = 0.5, seed: int = 0) -> np.ndarray:
    """A steel tine let go by the thumb. It gives most of its push to the box at once and sings on alone; the
    bar's next mode, about six times higher, clinks for a moment, less on the shortest tines."""
    m, own, rng = midi(note), np.random.default_rng(int(midi(note)) * 17), np.random.default_rng(seed)
    f = hz(m + own.normal(0, 0.04))  # tuned by ear
    life, up, v = 3.4 * 2 ** (-(m - 60) / 16) * own.uniform(0.85, 1.15), own.uniform(5.4, 6.3), rng.uniform(0.6, 1.5, 8)
    parts = [(f, 0.6, life, own.uniform(0.5, 1.8)), (1.0007 * f, 0.4, life * 0.3, 0), (2 * f, 0.10 * v[0] * (0.5 + force), life * 0.4, 1.5), (3 * f, 0.07 * v[1] * (0.5 + force), life * 0.25, 2.0),
             (up * f, 0.75 * 2 ** (-max(0, m - 69) / 12) * v[2] * (0.4 + force), 0.34 * 2 ** (-(m - 60) / 24), 6.0), (1.043 * up * f, 0.12 * v[3], 0.10, 0), (own.uniform(1.25, 1.65) * f, 0.12 * v[5], 0.10, 0), (own.uniform(2.4, 3.3) * f, 0.10 * v[6], 0.08, 0)]
    return struck(parts, min(5.0, life * 1.3), 0.00010 * rng.uniform(0.6, 1.6), 0.004 * force, seed, True) * force


def kalimba():
    """A wooden thumb piano in G. A lullaby in six, four bars to a line; the pad below is only a warm shadow.
    < : the thumb sweeps up over the two tines before this one (neighbours on one side are thirds)."""
    song = """
    G3 . D4 B4 . A4   | E4 . G4 D5 . .   | C4 . G4 E5 . D5   | D4 . G4 A4 . .
    B3 . G4 D5 . B4   | A3 . E4 G4 . A4  | D4 . A4 B4 . G4   | G3 . D4 G4 . .
    G3 . D4 D5< . B4  | E4 . B4 G5 . E5  | C4 . G4 E5 . D5   | D4 . A4 B4 . .
    B3 . G4 D5 . G5   | A3 . E4 C5 . E5  | D4 . G4 A4 . D5   | G3 . D4 . . .
    E4 . . B4 . .     | E4 . G4 D5 . B4  | A3 . . E5 . .     | A3 . E4 G4 . A4
    C4 . . G5< . E5   | B3 . G4 D5 . .   | A3 . E4 A4 . G4   | D4 . . A4 . .
    G3 . . D5< . B5   | . . G5 E5 . .    | C4 . . D5 . G5    | . . E5 D5 . .
    A3 . . E5< . C5   | . . G4 A4 . .    | D4 . . G4 . A4    | D4 . . . . .
    G3 . D4 B4 . A4   | E4 . G4 D5 . B4  | C4 . G4 E5 . G5   | D4 . G4 A4 . .
    B3 . G4 D5 . B4   | A3 . E4 G4 . A4  | D4 . A4 B4 . G4   | E4 . B4 G4 . .
    C4 . G4 E5 . D5   | B3 . G4 B4 . .   | A3 . E4 A4 . B4   | D4 . . G4 . .
    C4 . G4 D5 . E5   | B3 . G4 D5< . .  | A3 . E4 G4 . A4  | G3 . D4 G4 . .
    G3 . . . . D5     | B4< . . G4 . .    | C4 . . . . E5     | D5 . . G4 . .
    G3 . . D4 . .     | . . B4 . . .
    """
    bars = [b.split() for line in song.strip().splitlines() for b in line.split("|")]
    tape = Loop(174, seed=44)
    rng, grid = tape.rng, rubato(len(bars) * 6, tape.seconds, tape.rng, 24, 0.07, 0.014)
    order = "G3 A3 B3 C4 D4 E4 G4 A4 B4 C5 D5 E5 G5 B5".split()
    notes = []
    for b, bar in enumerate(bars):
        arc = 0.88 + 0.12 * np.sin((b % 4 + 0.5) / 4 * np.pi)
        for i, note in enumerate(bar):
            if note != ".":
                at, force = grid[b * 6 + i] + rng.normal(0, 0.016) + 0.05, arc * (0.45 if i == 0 else 0.40 if i == 2 else 0.46) * rng.uniform(0.78, 1.14)
                force *= 0.6 if set((bars[b - 1] + bar)[4 + i : 6 + i]) == {"."} else 1  # softer after a rest
                sweep = {"D5<": ("G4", "B4"), "G5<": ("B4", "D5"), "E5<": ("A4", "C5"), "B4<": ("E4", "G4")}.get(note, ())
                notes += [(at - 0.13 * (2 - j) + rng.normal(0, 0.012), n, force * (0.55 + 0.12 * j)) for j, n in enumerate(sweep)] + [(at, note.rstrip("<"), force)]
    notes.sort()
    knock = Loop(tape.seconds)
    for k, (at, note, force) in enumerate(notes):
        x, j = tine(note, force, k), order.index(note)
        again = [a for a, other, _ in notes[k + 1 : k + 24] if other == note]
        if again and again[0] - at < len(x) / SR:  # the thumb stops a tine before it plays it again
            x = x[: int((again[0] - at - 0.02) * SR)]
            x = x * swell(len(x), 0, 0.03)[:, None]
        tape.add(x, at, 1.0, pan=(-1) ** j * 0.022 * j, send=0)  # tines fan out left and right from the lowest in the middle
        tape.add(skin(rng, rng.uniform(0.008, 0.022), rng.uniform(1800, 3600), 1.5, 0.8), at - 0.012, 0.22 * force * rng.uniform(0.3, 1.6), send=0)
        knock.add(skin(rng, 0.005, rng.uniform(300, 800), 2.6, 0.1), at, 0.45 * force * rng.uniform(0.6, 1.4), send=0)  # what the box gets from the thumb
        if rng.random() < 0.4:
            knock.add(skin(rng, 0.004, rng.uniform(500, 1200), 2.4, 0.2), at - rng.uniform(0.08, 0.20), 0.2 * rng.uniform(0.3, 1), send=0)
    box = wood(((156, 2, 7), (228, 5, 9), (392, 4, 12), (548, 3, 14), (742, 3, 16), (1050, 2, 18)), gap=85, q=16, dark=3000, fall=0.9, direct=0.0, spread=0.4, seed=12)
    near = 0.65 * tape.dry + 0.45 * in_room(tape.dry + knock.dry, box)
    near += 0.03 * in_room(near, halo(["G3", "D4", "G4", "B4", "D5", "E5"], 2.0, 2))
    roots = {"G3": ("G2", "D3", "B3"), "E4": ("E2", "B2", "G3"), "C4": ("C3", "G3", "E4"), "D4": ("D3", "A3", "G3"), "B3": ("B2", "G3", "D4"), "A3": ("A2", "E3", "G3")}
    pad = Loop(tape.seconds)
    for b in range(0, len(bars), 2):  # one chord for two bars, taken from the first bass note
        first = next(n for n in bars[b] + bars[b + 1] if n != ".").rstrip("<")
        t0, t1 = grid[b * 6], grid[min(len(grid) - 1, (b + 2) * 6)]
        for j, n in enumerate(roots.get(first, roots["G3"])):
            pad.add(ensemble(n, t1 - t0 + 4.0, warm_tone, 14, 3.0, 4.0, seed=b * 7 + j, top=1500), t0 - 1.5, 0.10 * (0.8, 1, 0.8)[j], pan=(-0.3, 0.3, 0)[j], send=0.5)
    x = near / np.sqrt((near**2).mean()) * 0.06
    x = x + 0.30 * in_room(x, chamber((5.2, 4.0, 2.7), 1.9, 0.35, seed=15)) + 0.42 * pad.mix(hall(4.0, 0.2), 0.6)
    finish("kalimba", x, rng, dict(zh="拇指琴", en="Kalimba", note="小小的木头琴，像一支摇篮曲", scene=""), 0.75, wide=0.9, high=10000, tilt=-0.2)


def steel(note, force: float = 0.5, seed: int = 0) -> np.ndarray:
    """One field of a handpan under a soft finger: a note, its octave and its twelfth, all hammered in tune, some
    faint upper modes, and for a moment the shell around it."""
    m, own, rng = midi(note), np.random.default_rng(int(midi(note)) * 13), np.random.default_rng(seed)
    f, spot = hz(m + own.normal(0, 0.03)), rng.uniform(0.6, 1.4, 16)  # never hit on exactly the same spot
    life = 4.8 * 2 ** (-(m - 50) / 26)
    parts = [(f, spot[0] ** 0.4, life, own.uniform(0.3, 1.0)), (2 * f * own.uniform(0.998, 1.002), 0.9 * spot[1], life * 0.8, own.uniform(0.6, 1.8)),
             (3 * f * own.uniform(0.998, 1.002), 0.65 * spot[2], life * 0.6, own.uniform(1.0, 2.6))]
    parts += [(f * r * own.uniform(0.985, 1.015), 0.55 * spot[3 + i] * (0.5 + force), life * own.uniform(0.10, 0.22), own.uniform(1, 4)) for i, r in enumerate((4.07, 5.12, 5.9, 6.7, 8.1, 9.4))]
    parts += [(g, 1.1 * own.uniform(0.2, 1) * spot[9 + i % 7], own.uniform(0.04, 0.16), 0) for i, g in enumerate(np.geomspace(480, 5200, 22) * own.uniform(0.95, 1.05, 22))]
    return struck(parts, min(8.0, 1.25 * life), 0.0012 * rng.uniform(0.75, 1.35), 0.0015 * force, seed) * force


def handpan():
    """D minor pentatonic with two low notes in the belly (F3 G3). Lines of unequal length, so no beat settles; rests
    of four steps at most, because the steel does not ring longer."""
    song = """
    D3 . . A3 . D4 . . A3 .          | . F4 . D4 . C4 . A3 . . .        | D3 . . A3 . C4 D4 . F4 . . .   | . G4 . F4 . D4 . . A3 .
    F3 . A3 C4 . F4 . C4 . A3 . .    | F3 . A3 C4 . G4 . F4 . . .       | G3 . D4 . G4 . F4 D4 . C4 . .  | A3 . C4 . D4 . . A3 .
    D3 A3 D4 F4 . D4 A3 . .          | D3 A3 C4 D4 . C4 . A3 . .        | D3 A3 D4 F4 . A4 . F4 D4 .     | . C4 . A3 . . .
    F3 C4 F4 . A4 . F4 C4 . .        | F3 C4 F4 . G4 . F4 . C4 .        | G3 D4 G4 . A4 . G4 . D4 .      | A3 . D4 C4 . . A3 . .
    D3 . . . A4 . C5 . . A4 . .      | . G4 . F4 . . D4 . . .           | F3 . . . A4 . G4 . . F4 . .    | . D4 . C4 . . A3 . . .
    G3 . . D4 . G4 . . C5 . . D4     | . A4 . G4 . D4 . . C4 .          | A3 . . C4 . G4 . . A4 . . .    | . F4 . D4 . . A3 . .
    D3 A3 D4 . F4 . D4 . A3 .        | F3 C4 F4 . A4 . . F4 . .         | G3 D4 G4 . F4 . D4 . . .       | D3 A3 C4 D4 . . A3 . .
    D3 . . A3 . D4 . . F4 . . .      | . D4 . C4 . A3 . . .             | F3 . . C4 . F4 . . C4 .        | G3 . D4 . C4 . A3 . . .
    D3 . . . A3 . . D4 . . A3 .      | . F4 . . D4 . . .
    """
    steps = [n for line in song.strip().splitlines() for part in line.split("|") for n in part.split()]
    tape = Loop(172, seed=52)
    rng, grid = tape.rng, rubato(len(steps), tape.seconds, tape.rng, 21, 0.05, 0.016)
    place = {n: p for n, p in zip("D3 F3 G3 A3 C4 D4 F4 G4 A4 C5".split(), (0, -0.08, 0.08, -0.2, 0.2, -0.25, 0.25, -0.18, 0.18, 0.04))}
    breath = 0.82 + 0.18 * np.sin(np.arange(len(steps)) / len(steps) * TAU * 3 - 1.2)
    for i, note in enumerate(steps):
        if note == ".":
            if rng.random() < 0.09 and steps[i - 1] != ".":  # a fingertip that only brushes the shell
                tape.add(skin(rng, 0.03, 700, 1.4, 0.15), grid[i] + rng.normal(0, 0.02), 0.03 * rng.uniform(0.4, 1.3), pan=rng.uniform(-0.3, 0.3), send=0)
            continue
        low, at, pan = note in ("D3", "F3", "G3"), grid[i] + rng.normal(0, 0.014) + 0.05, place[note]
        force = (0.52 if low else 0.43) * breath[i] * rng.uniform(0.72, 1.16)
        force *= 0.65 if all(steps[(i - q) % len(steps)] == "." for q in (1, 2, 3)) else 1  # softer after a rest
        if not low and rng.random() < 0.10:  # two fingers, one just before the other
            tape.add(steel(note, force * 0.45, 900 + i), at - rng.uniform(0.08, 0.12), 1.0, pan=pan, send=0)
        tape.add(steel(note, force, i), at, 1.0, pan=pan, send=0)
        tape.add(skin(rng, 0.030, rng.uniform(220, 420), 1.8, 0.08), at, 0.55 * force * rng.uniform(0.5, 1.4), pan=pan, send=0)  # the hand itself
        tape.add(skin(rng, 0.007, rng.uniform(1800, 3800), 2.0, 0.15), at, 0.18 * force * rng.uniform(0.4, 1.6), pan=pan, send=0)
        if low:  # air pushed through the opening below
            tape.add(struck([(83, 0.7, 0.35, 0)], 0.5, 0.004, seed=i), at, force, send=0)
    near = tape.dry + 0.15 * in_room(tape.dry, halo([n + d for n in map(midi, place) for d in (0, 12, 19)], 2.8, 1, seed=3))
    x = near + 0.50 * in_room(near, chamber((9.0, 7.0, 4.2), 3.6, 0.4, seed=21))
    finish("handpan", x, rng, dict(zh="手碟", en="Handpan", note="手指落在钢面上，圆圆的一声", scene=""), wide=0.7, tilt=-0.4)


BOWL = (1.0, 2.67, 5.34, 8.0, 11.9)  # partials of a hammered bowl; within what is measured on real ones, and in tune with each other


def bowl(note, force: float = 0.5, seconds: float = 60.0, seed: int = 0) -> np.ndarray:
    """A bronze bowl on a cushion under a padded mallet. It rings for most of a minute and breathes slowly."""
    f, m, own, rng = hz(note), midi(note), np.random.default_rng(int(midi(note)) * 29), np.random.default_rng(seed)
    long = seconds * 2 ** (-(m - 50) / 30)
    second = 0.48 * 2 ** (max(0, 62 - m) / 9)  # large bowls sound it strongly, and a phone plays little else of them
    levels, lives, beats = (1.0, second, 0.17, 0.065, 0.025), (1.0, 0.40, 0.18, 0.09, 0.05), (0.32, 0.7, 1.3, 2.1, 3.0)
    parts = [(f * r * 2 ** (own.normal(0, 4) / 1200), a * rng.uniform(0.75, 1.25) * (0.6 + 0.8 * force) ** i, long * q, b * own.uniform(0.7, 1.4)) for i, (r, a, q, b) in enumerate(zip(BOWL, levels, lives, beats))]
    x = struck(parts, long * 1.1, 0.00005, 0.0, int(m))
    x[:SR] *= (1 - np.exp(-((clock(1) / 0.022) ** 2)))[:, None]
    return x * force


def rubbed(note, seconds: float, turn: float, rng) -> np.ndarray:
    """The same bowl, stroked around its rim: it wakes slowly, and the sound walks around with the stick (`turn`
    seconds for one round), so the ear hears it come and go twice a round."""
    f, n = hz(note), int(seconds * SR)
    t, u = np.arange(n) / SR, np.arange(n) / n
    rise = np.interp(u, [0, 0.10, 0.45, 0.60, 1.0], [0, 0.05, 1.0, 0.9, 0.0])
    rise = lowpass(np.pad(rise, SR), 0.4)[SR:-SR].clip(0) * swell(n, 1.5, 3.0)
    walk = TAU * np.cumsum(1 / turn * (1 + 0.10 * drift(n, 5, rng, -1, 1))) / SR
    x = np.zeros((n, 2))
    for r, a in ((1.0, 1.0), (2.0, 0.045), (2.67, 0.05), (3.0, 0.02)):
        p = rng.uniform(0, TAU)
        for c, side in enumerate((-0.5, 0.5)):
            x[:, c] += a * rise**r * np.sin(TAU * f * r * t + p) * (0.72 + 0.28 * np.cos(2 * walk + side * 1.6))
    wood_on_bronze = curve(rng.standard_normal(n), lambda q: np.exp(-0.5 * (np.log2(q / (f * 4.2)) / 0.7) ** 2))
    return x + (wood_on_bronze * rise * (0.6 + 0.4 * np.cos(2 * walk)) * 0.02)[:, None]


def bowls():
    """Seven bowls D3 G3 A3 D4 E4 G4 A4: fifths and fourths, nothing that wants to go anywhere. A stroke every
    ten seconds or so; three times one of them is stroked awake around its rim."""
    tape = Loop(186, seed=61)
    rng = tape.rng
    place = {"D3": 0.0, "G3": -0.25, "A3": 0.25, "D4": -0.45, "E4": 0.45, "G4": -0.6, "A4": 0.6}
    strokes = """0.6 D3 .36 | 12.4 A3 .40 | 22.6 E4 .36 | 34.0 D4 .38 | 46.2 A4 .27 | 57.4 G3 .40 | 68.0 D4 .36 | 78.8 G4 .29 | 90.6 D3 .35 | 101.0 E4 .35
    112.6 A3 .39 | 122.8 G4 .29 | 133.2 D4 .36 | 145.6 G3 .39 | 156.0 A4 .26 | 166.4 E4 .32 | 176.2 D4 .30"""
    for i, one in enumerate(strokes.replace("\n", "|").split("|")):
        at, note, force = one.split()
        at = float(at) + rng.normal(0, 0.25)
        tape.add(bowl(note, float(force), seed=i), at, 1.0, pan=place[note], send=1.0)
        tape.add(skin(rng, 0.05, 260, 2.2, 0.2), at, 0.09 * float(force) * rng.uniform(0.6, 1.3), pan=place[note], send=1.0)  # felt
    for at, note, seconds, gain in ((36.0, "G3", 30, 0.17), (85.0, "A3", 32, 0.15), (146.0, "D4", 30, 0.11)):
        tape.add(rubbed(note, seconds, rng.uniform(2.3, 2.9), rng), at, gain, pan=place[note] * 0.6, send=1.0)
    x = tape.mix(chamber((9.0, 7.0, 4.5), 4.5, 0.3, seed=33), 0.35)
    finish("bowls", x, rng, dict(zh="颂钵", en="Singing bowls", note="轻轻敲一下，听它慢慢散开", scene=""), 0.8, 1.5, wide=0.9, high=7000)


# ------------------------------------------------------------------ bamboo
def wander(n: int, hertz: float, rng, rate: int = SR) -> np.ndarray:
    """A value that wanders between about -1 and 1 and turns round about `hertz` times a second."""
    k = int(n / rate * hertz * 2.2) + 4
    return 1.2 * np.interp(np.arange(n) * ((k - 1) / n), np.arange(k), rng.standard_normal(k))


def breathe(notes, rng) -> np.ndarray:
    """One breath on an end-blown bamboo flute. notes: (midi, seconds, marks): ~ vibrato that comes late,
    / slides into the note, ^ a quick finger above it. The air is there first; the tone grows out of it."""
    CR = 441  # movements are drawn 441 times a second
    starts = np.concatenate([[0], np.cumsum([d for _, d, _ in notes])])
    whole = starts[-1]
    nc = int((whole + 0.6) * CR)
    t = np.arange(nc) / CR

    def slow(hertz: float) -> np.ndarray:
        return wander(nc, hertz, rng, CR)

    def step(at: float, width: float) -> np.ndarray:
        return 0.5 + 0.5 * np.tanh((t - at) / width)

    pitch, air, sway = np.full(nc, float(notes[0][0])), np.ones(nc), np.zeros(nc)
    for i, (m, d, marks) in enumerate(notes):
        at = starts[i]
        if i:
            pitch += (m - notes[i - 1][0]) * step(at, 0.085 if "/" in marks else 0.016)
            air -= 0.16 * np.exp(-(((t - at) / 0.035) ** 2))
        if "^" in marks:
            pitch += 2.4 * (step(at + 0.03, 0.007) - step(at + 0.095, 0.009))
        if "~" in marks:
            sway += np.clip((t - at - 0.75) / 1.4, 0, 1) ** 1.3 * (t < at + d + 0.6)
    shape = np.interp(t, [0, 0.08, 0.35, 1.3, whole * 0.45, whole * 0.72, whole - 0.12, whole + 0.45], [0, 0.30, 0.66, 0.88, 1.0, 0.88, 0.42, 0.0])
    air *= np.convolve(shape, np.hanning(37) / 18, "same") * (1 + 0.06 * slow(3) + 0.025 * slow(11))
    beat = TAU * np.cumsum(4.5 + 0.35 * slow(0.7)) / CR + rng.uniform(0, TAU)
    air = (air * (1 + 0.11 * sway * np.sin(beat))).clip(0)
    pitch += 0.09 * sway * np.sin(beat - 0.4) + 0.030 * slow(2) + 0.012 * slow(9) - 0.42 * (1 - np.minimum(air, 1.1)) ** 2 - 0.8 * np.exp(-t / 0.10)
    tone = lfilter([1 / (0.045 * CR)], [1, 1 / (0.045 * CR) - 1], np.clip(air - 0.10, 0, None) / 0.9)  # the air column needs time to answer
    rush = air**1.2 * (1 + 1.6 * np.exp(-(((t - 0.09) / 0.07) ** 2)))  # air that has not yet become tone
    height = np.clip((pitch - 62) / 12, -0.3, 1.2)  # high notes are plainer

    n = (nc - 1) * (SR // CR)
    fine = np.arange(n) / (SR // CR)

    def drawn(v: np.ndarray) -> np.ndarray:
        return np.interp(fine, np.arange(nc), v)

    phase, x = TAU * np.cumsum(drawn(hz(0.0) * 2 ** (pitch / 12))) / SR, np.zeros(n)
    turn = np.exp(1j * phase)
    z = turn * np.exp(1j * rng.uniform(0, TAU))
    for k, db in enumerate((0, -10, -13, -24, -27, -35, -40, -46), 1):
        own = 10 ** ((db - 5.0 * height * min(k - 1, 2)) / 20) * tone ** (1 + 0.5 * (k - 1) ** 0.8) * (1 + 0.08 * k**0.5 * slow(5))
        lag = 0.10 * k**0.5 * slow(4)
        x += drawn(own * np.cos(lag)) * z.imag + drawn(own * np.sin(lag)) * z.real
        z *= turn
    turn = np.exp(1.004j * phase)
    z = turn.copy()
    for k in range(1, 13):  # noise coloured by the same tube
        g = 10 ** ((-26 - 1.4 * k) / 20) * rush
        x += drawn(g * slow(16 + 7 * k)) * z.real + drawn(g * slow(16 + 7 * k)) * z.imag
        z *= turn
    hiss = curve(rng.standard_normal(n), lambda f: np.sqrt(1 / (1 + (900 / f) ** 4) / (1 + (f / 3600) ** 3))) * (1 + 0.5 * np.sin(phase))
    return (x + 0.060 * drawn(rush) * hiss) * swell(n, 0.02, 0.12)


def xiao():
    """A bamboo flute at night, G mode (G Bb C D F), one breath at a time. Below it (after //) a few soft notes of a
    guqin with its fifth string raised: open strings, harmonics, slow slides (C3>D3). Two rubbed bowls are the drone."""
    song = """
    D4 0.9, G4 4.4 ~ // G2 D3                      | G4 0.8, F4 0.8 /, D4 4.0 ~ // F2>G2 D3       | D4 0.8, F4 0.7, G4 1.2, Bb4 3.8 ~^ // G2 D3 | C5 1.1, Bb4 0.8, G4 0.9, F4 0.7, G4 3.6 ~ // C3 G2 C3>D3 G3 D4
    G4 0.9, Bb4 0.8, C5 1.5, D5 3.7 ~/ // Bb2 F3   | D5 1.0, C5 0.8, Bb4 1.0, C5 3.3 ~^ // C3>D3 F3 | Bb4 0.9, G4 1.4 ^, F4 0.8, D4 3.8 ~/ // G2 D3 | F4 0.9, G4 4.6 ~ // C3 G2 C3>D3 G3 G2
    D4 2.0, C4 4.0 ~ // C2 C3                      | C4 0.8, D4 0.9, F4 1.6, D4 3.6 ~/ // Bb2 C3>D3 | G4 1.0, F4 0.8, D4 0.9, C4 0.9, D4 3.7 ~ // C3 G2 | F4 1.0, G4 0.8, Bb4 1.3, G4 3.8 ~/ // Bb2 F2>G2 D3 G3 D4
    D5 1.7, C5 0.8, Bb4 0.9, G4 3.4 ~^ // G2 D3    | Bb4 1.0, C5 0.9, G4 4.0 ~/ // C3 G3          | F4 0.9, G4 0.9, F4 0.8 ^, D4 3.8 ~ // Bb2 D3  | D4 1.1, G4 5.0 ~ // F2>G2 D3 G3 D4 G2
    """
    tape = Loop(176, seed=71)
    rng, qin, strings = tape.rng, Loop(tape.seconds), [midi(x) for x in "C2 D2 F2 G2 Bb2 C3 D3".split()]
    phrases = [p.split("//") for line in song.strip().splitlines() for p in line.split("|")]
    calls = [[(midi(q[0]), float(q[1]) * rng.uniform(0.96, 1.05), "".join(q[2:])) for q in (one.split() for one in call.split(","))] for call, _ in phrases]
    rests = np.array([1.9 if i % 4 == 3 else rng.uniform(0.6, 1.4) for i in range(len(calls))])  # after every breath, longer after every fourth
    rests *= (tape.seconds - sum(d for call in calls for _, d, _ in call)) / rests.sum()
    t, plucks = 1.0, []
    for i, (call, (_, low)) in enumerate(zip(calls, phrases)):
        tape.add(breathe(call, rng), t, 0.8, send=1.0)
        sung, quiet, low = sum(d for _, d, _ in call), rests[i], low.split()
        moments = [t - 1.5, t + sung * 0.55, t + sung + quiet * 0.08, t + sung + quiet * 0.36, t + sung + quiet * 0.68]  # first a string, and out of its ring the flute
        if len(low) == 2:
            moments[1] = t + sung - 0.2 + rng.uniform(-0.3, 0.3)
        plucks += [(at + rng.normal(0, 0.06), midi(n.split(">")[0]), (0.30, 0.34, 0.33, 0.32, 0.30)[j], n.split(">")[1:]) for j, (at, n) in enumerate(zip(moments, low))]
        tape.add(skin(rng, 0.55, 1500, 1.5, 0.72), t - 0.72, 0.012 * rng.uniform(0.6, 1.3), send=0.3)  # a breath in
        t += sung + quiet
    for k, (at, m, force, slide) in enumerate(plucks):
        harmonic = m not in strings  # G3 F3 D4: a light finger halfway along a string an octave lower
        base = m - 12 * harmonic
        end = min([a for a, m2, *_ in plucks[k + 1 :] + [(a + tape.seconds, *r) for a, *r in plucks[:9]] if m2 - 12 * (m2 not in strings) == base] + [at + 14.0])
        seconds, pitch = max(1.0, end - at - 0.03), base + 0.0
        if slide:
            pitch, whisper = silk(m, base, seconds, [f"{rng.uniform(0.5, 0.8):.2f}>{slide[0]}", "yin"], rng)
            qin.add(whisper, at, 0.008 * force, send=0)
        x = string(pitch, seconds, force * (1.4 if harmonic else 1.0) * rng.uniform(0.8, 1.15), 0.12, 2400, (18.0, 0.14, 0.14), 3e-5, rng.uniform(0.7, 1.1), node=1 + harmonic, seed=300 + k, stop=0.3)
        qin.add(x, at - LEAD, 1.0, send=0)
        qin.add(skin(rng, rng.uniform(0.012, 0.04), rng.uniform(1300, 2300), peak=0.6), at - 0.020, 0.24 * force * rng.uniform(0.4, 1.5), send=0)
    valley, flute = chamber((13.0, 9.0, 6.0), 3.7, 0.35, tail=1.3, seed=41), tape.dry * 0.8
    flute += 0.55 * in_room(tape.wet, valley)
    low = guqin_box(qin.dry)
    low = low + 0.05 * in_room(low, halo(strings, 8.0, 5)) + 0.6 * in_room(low, valley)
    bed = Loop(tape.seconds)
    for i in range(8):
        for note, gain, side, late in (("G3", 1.0, -0.3, 0), ("D4", 0.45, 0.3, 11)):  # one swells while the other sinks
            bed.add(rubbed(note, 40.0, rng.uniform(5.0, 7.0), rng), i * 22 + late, gain * rng.uniform(0.85, 1.15), pan=side, send=1.0)
    flute, low, bed = (y / np.sqrt((y**2).mean()) * 0.06 for y in (flute, low, bed.mix(valley, 0.5)))
    x = even(flute, 0.45, 0.8) + 0.34 * even(low, 0.45, 1.0) + 0.22 * bed  # a fader each: on a common one the strings would come up in every rest
    finish("xiao", x, rng, dict(zh="竹箫", en="Bamboo flute", note="一口气吹一句，底下几声古琴", scene="xiao"), 0.48, 0.8, wide=0.9, high=9000, tilt=0.0)


if __name__ == "__main__":
    import sys
    for name in sys.argv[1:] or ["guqin", "xiao", "guitar", "harp", "handpan", "bowls", "kalimba"]:
        globals()[name]()
