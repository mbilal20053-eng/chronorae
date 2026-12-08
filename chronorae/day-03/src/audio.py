"""Compose an original background bed and mix it under the narration.

The music is synthesised here from scratch, so there is no third-party licence.
Writes assets/audio/music.wav and assets/audio/mix.wav.
Mix: music sits 22 dB below the narration; master normalised to -15 LUFS,
true peak limited to -1.5 dBTP.
"""
import json
import re
import subprocess
import wave

import numpy as np

from common import ROOT

SR = 48000
MUSIC_BELOW_VOICE_DB = 22.0
AUDIO = ROOT / "assets" / "audio"
LENGTH = json.loads((ROOT / "timings.json").read_text(encoding="utf-8"))["duration"] + 0.9


def hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def add(track, start, sound, pan=0.0):
    i = int(start * SR)
    if i >= len(track):
        return
    n = min(len(sound), len(track) - i)
    track[i:i + n, 0] += sound[:n] * np.sqrt((1 - pan) / 2)
    track[i:i + n, 1] += sound[:n] * np.sqrt((1 + pan) / 2)


def pad_note(midi, dur):
    t = np.arange(int(dur * SR)) / SR
    f = hz(midi)
    tone = sum(amp * np.sin(2 * np.pi * f * k * detune * t + phase)
               for k, amp, phase in ((1, 1.0, 0), (2, 0.28, 1.1), (3, 0.1, 2.3))
               for detune in (0.9975, 1.0025))
    envelope = np.minimum(1, t / 2.2) * np.minimum(1, (dur - t) / 2.2)
    return tone * np.clip(envelope, 0, 1) * (1 + 0.07 * np.sin(2 * np.pi * 0.23 * t))


def pluck(midi, dur, rng):
    """Karplus-Strong plucked string, a soft harp-like voice."""
    period = int(SR / hz(midi))
    line = np.convolve(rng.uniform(-1, 1, period + 6), np.ones(7) / 7, mode="valid")
    out = np.zeros(int(dur * SR))
    prev = 0.0
    for i in range(len(out)):
        k = i % period
        value = line[k]
        line[k] = 0.996 * 0.5 * (value + prev)
        prev = value
        out[i] = value
    return out * np.minimum(1, np.arange(len(out))[::-1] / (0.3 * SR))


def frame_drum(rng):
    t = np.arange(int(0.7 * SR)) / SR
    body = np.sin(2 * np.pi * (64 * t + 26 * 0.05 * (1 - np.exp(-t / 0.05)))) * np.exp(-t / 0.2)
    skin = np.convolve(rng.uniform(-1, 1, len(t)), np.ones(60) / 60, mode="same") * np.exp(-t / 0.05)
    return (body + 1.5 * skin) * np.minimum(1, t / 0.004)


def reverb(track, rng, seconds=2.6, wet=0.35):
    t = np.arange(int(seconds * SR)) / SR
    out = track.copy()
    size = 1
    while size < len(track) + len(t):
        size *= 2
    for ch in range(2):
        impulse = rng.normal(0, 1, len(t)) * np.exp(-t / (seconds / 5.5))
        impulse = np.convolve(impulse, np.ones(12) / 12, mode="same")
        impulse /= np.sqrt(np.sum(impulse ** 2))
        tail = np.fft.irfft(np.fft.rfft(track[:, ch], size) * np.fft.rfft(impulse, size), size)
        out[:, ch] = (1 - wet) * track[:, ch] + wet * tail[:len(track)]
    return out


def compose():
    rng = np.random.default_rng(2300)
    track = np.zeros((int(LENGTH * SR), 2))
    beat = 60 / 58
    bar = beat * 4
    # D minor, moving through B flat and G minor to an A chord (low and ominous).
    chords = [((26, 38, 45, 53), (57, 62, 65, 69)), ((22, 34, 41, 50), (58, 62, 65, 70)),
              ((31, 43, 50, 58), (55, 58, 62, 67)), ((33, 45, 52, 57), (57, 61, 64, 69))]
    pattern = (0, 1, 2, 3, 1, 2)
    hits = (0.0, 0.75, 1.5, 2.0, 2.75, 3.25)
    n = 0
    while n * bar * 2 < LENGTH:
        start = n * bar * 2
        low, high = chords[n % len(chords)]
        for i, midi in enumerate(low):
            add(track, max(0, start - 0.9), pad_note(midi, bar * 2 + 1.8) * (0.10 if i == 0 else 0.065),
                pan=(i - 1.5) * 0.25)
        for half in range(2):
            for j, offset in enumerate(hits):
                if n == 0 and half == 0 and j > 2:
                    continue
                add(track, start + half * bar + offset * beat,
                    pluck(high[pattern[(j + half * 2) % 6]], 1.8, rng) * 0.16, pan=0.35 if j % 2 else -0.35)
            for offset, gain in ((0, 0.34), (2, 0.2), (3.5, 0.11)):
                add(track, start + half * bar + offset * beat, frame_drum(rng) * gain)
        n += 1
    track = reverb(track, rng)
    t = np.arange(len(track)) / SR
    fade = np.clip(np.minimum(t / 0.8, (LENGTH - t) / 2.0), 0, 1)
    return track * fade[:, None]


def active_rms(x):
    """RMS of the parts that are actually sounding (50 ms windows above -45 dBFS)."""
    win = SR // 20
    frames = x[:len(x) // win * win].reshape(-1, win)
    power = np.mean(frames ** 2, axis=1)
    return np.sqrt(np.mean(power[power > 10 ** (-45 / 10)]))


def read_wav(path):
    with wave.open(str(path)) as w:
        assert w.getframerate() == SR and w.getsampwidth() == 2
        data = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float64) / 32768
        return data.reshape(-1, w.getnchannels())


def write_wav(path, data):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(data.shape[1])
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(data, -1, 1) * 32767).astype(np.int16).tobytes())


def loudnorm(source, target):
    base = "loudnorm=I=-15:TP=-1.5:LRA=11"
    probe = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(source), "-af", base + ":print_format=json",
                            "-f", "null", "-"], capture_output=True, text=True, check=True).stderr
    m = json.loads(re.findall(r"\{[^{}]*\}", probe)[-1])
    second = (f"{base}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
              f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true,"
              "alimiter=limit=0.82:level=false")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(source), "-af", second,
                    "-ar", str(SR), "-c:a", "pcm_s16le", str(target)], check=True)


def main():
    AUDIO.mkdir(parents=True, exist_ok=True)
    voice = read_wav(AUDIO / "narration.wav")[:, 0]
    music = compose()
    mono = music.mean(axis=1)
    gain = active_rms(voice) / active_rms(mono) * 10 ** (-MUSIC_BELOW_VOICE_DB / 20)
    music *= gain
    write_wav(AUDIO / "music.wav", music)
    mix = music.copy()
    mix[:len(voice)] += voice[:len(mix), None]
    peak = np.max(np.abs(mix))
    if peak > 0.98:
        mix *= 0.98 / peak
    write_wav(AUDIO / "premix.wav", mix)
    loudnorm(AUDIO / "premix.wav", AUDIO / "mix.wav")
    (AUDIO / "premix.wav").unlink()
    level = 20 * np.log10(active_rms(music.mean(axis=1)) / active_rms(voice))
    print(f"music relative to voice: {level:.1f} dB; length {LENGTH:.2f} s")


if __name__ == "__main__":
    main()
