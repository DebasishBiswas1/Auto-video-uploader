"""Background music generated with math (no copyright, no downloads): a soft ambient pad
plus gentle plucked arpeggio. Each niche gets its own key and mood."""
import numpy as np

SR = 24000
KEYS = {  # root note (Hz), minor or major
    "space": (55.0, "minor"), "ocean": (61.7, "minor"), "ancient": (73.4, "minor"),
    "biology": (65.4, "major"), "psychology": (58.3, "minor"), "earth": (69.3, "major"),
    "paleo": (49.0, "minor"), "philosophy": (51.9, "minor"), "finance": (65.4, "major"),
    "mythology": (55.0, "minor"),
}
PROG = {"minor": [[0, 3, 7, 10], [-4, 0, 3, 7], [-2, 2, 5, 9], [-5, -1, 2, 7]],
        "major": [[0, 4, 7, 11], [-3, 0, 4, 7], [-7, -3, 0, 4], [-5, -1, 2, 7]]}


def make_music(niche_key, seconds, volume=0.09, energetic=False):
    root, mode = KEYS.get(niche_key, (55.0, "minor"))
    n = int(seconds * SR) + SR
    t = np.arange(n) / SR
    out = np.zeros(n, np.float32)
    bar = 6.0 if not energetic else 4.0
    chords = PROG[mode]
    rng = np.random.default_rng(len(niche_key))
    for ci in range(int(seconds / bar) + 2):
        chord = chords[ci % 4]
        s, e = int(ci * bar * SR), int((ci + 1) * bar * SR + 1.5 * SR)
        e = min(e, n)
        if s >= n:
            break
        tt = t[s:e] - ci * bar
        env = np.minimum(1, tt / 1.8) * np.minimum(1, np.maximum(0, (bar + 1.5 - tt) / 1.5))
        for semi in chord:
            f = root * 4 * 2 ** (semi / 12)
            out[s:e] += (env * (np.sin(2 * np.pi * f * tt) + 0.5 * np.sin(2 * np.pi * f * 1.003 * tt)
                                + 0.25 * np.sin(2 * np.pi * f * 2 * tt))).astype(np.float32) * 0.12
        f0 = root * 2 * 2 ** (chord[0] / 12)
        out[s:e] += (env * np.sin(2 * np.pi * f0 * tt) * 0.18).astype(np.float32)
        # plucked arpeggio
        step = bar / (8 if energetic else 6)
        for k in range(int(bar / step)):
            semi = chord[(k * 2 + ci) % 4] + 12 * (k % 2)
            f = root * 8 * 2 ** (semi / 12)
            ps = s + int(k * step * SR)
            pe = min(n, ps + int(1.2 * SR))
            if ps >= n:
                break
            pt = t[ps:pe] - t[ps]
            out[ps:pe] += (np.sin(2 * np.pi * f * pt) * np.exp(-pt * 4.5) * 0.07
                           * (0.7 + 0.3 * rng.random())).astype(np.float32)
    # slow tremolo + fades
    out *= (0.85 + 0.15 * np.sin(2 * np.pi * 0.07 * t)).astype(np.float32)
    out /= max(1e-6, np.abs(out).max())
    fade = int(2 * SR)
    out[:fade] *= np.linspace(0, 1, fade)
    out[-fade:] *= np.linspace(1, 0, fade)
    return out * volume
