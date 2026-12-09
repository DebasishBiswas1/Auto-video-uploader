"""Narration with Kokoro (free, open-source TTS that runs on the CPU), plus caption timing."""
import re
import urllib.request

import numpy as np
import soundfile as sf

import config

SR = 24000
_kokoro = None


def _model():
    global _kokoro
    if _kokoro is None:
        config.MODELS_DIR.mkdir(exist_ok=True)
        for f in (config.KOKORO_MODEL, config.KOKORO_VOICES):
            if not f.exists():
                print(f"  [voice] downloading {f.name} ...")
                urllib.request.urlretrieve(config.KOKORO_URL + f.name, f)
        from kokoro_onnx import Kokoro
        _kokoro = Kokoro(str(config.KOKORO_MODEL), str(config.KOKORO_VOICES))
    return _kokoro


def _speakable(text):
    t = text.replace("—", ", ").replace("–", " to ").replace("&", " and ")
    t = re.sub(r"\s+", " ", t)
    return t.strip()


def _trim(a, thresh=0.01):
    idx = np.where(np.abs(a) > thresh)[0]
    if len(idx) == 0:
        return a
    return a[max(0, idx[0] - 600): idx[-1] + 2400]


def narrate(scenes, voice, speed):
    """Returns list of numpy arrays (one per scene)."""
    k = _model()
    out = []
    for sc in scenes:
        audio, sr = k.create(_speakable(sc["narration"]), voice=voice, speed=speed, lang="en-us")
        assert sr == SR
        out.append(_trim(audio.astype(np.float32)))
    return out


def captions_for(text, dur, words_per_chunk):
    """Splits narration into chunks with start/end times proportional to their length."""
    words = text.split()
    chunks, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) >= words_per_chunk or re.search(r"[.!?;:]$", w):
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)
    weights = [sum(len(w) + 2 for w in c) for c in chunks]
    tot = sum(weights) or 1
    t, res = 0.05, []
    for c, wgt in zip(chunks, weights):
        d = (dur - 0.05) * wgt / tot
        res.append({"t0": round(t, 3), "t1": round(t + d, 3), "words": c})
        t += d
    return res


def build_track(clips, gap, music, out_path, lead=0.35):
    """Joins scene clips with gaps, mixes music underneath. Returns per-scene (start, dur)."""
    silence = np.zeros(int(gap * SR), np.float32)
    parts, timings, t = [np.zeros(int(lead * SR), np.float32)], [], 0.0
    for i, c in enumerate(clips):
        start = t if i else 0.0
        voiced = len(c) / SR
        seg_dur = voiced + gap + (lead if i == 0 else 0)
        timings.append((round(start, 3), round(seg_dur, 3), (lead if i == 0 else 0.0), voiced))
        parts += [c, silence]
        t = start + seg_dur
    voice = np.concatenate(parts)
    voice = voice / max(1e-6, np.abs(voice).max()) * 0.89
    tail = np.zeros(int(0.6 * SR), np.float32)
    voice = np.concatenate([voice, tail])
    if music is not None:
        m = np.resize(music, len(voice)) if len(music) < len(voice) else music[: len(voice)]
        mix = voice + m
    else:
        mix = voice
    mix = np.clip(mix, -1, 1)
    sf.write(out_path, mix, SR)
    return timings, len(mix) / SR
