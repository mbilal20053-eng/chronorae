"""Synthesize narration with Azure AI Speech and capture word-boundary timings.

Usage:  python tts.py [--voice en-GB-RyanNeural] [--target 54.0]
Needs:  AZURE_SPEECH_KEY and AZURE_SPEECH_REGION in the environment.
Writes: narration.ssml, narration.mp3, timings.json, assets/audio/narration.wav
"""
import argparse
import json
import os
import re
import subprocess
import sys
import wave
from pathlib import Path
from xml.sax.saxutils import escape

import azure.cognitiveservices.speech as speechsdk

ROOT = Path(__file__).resolve().parent.parent

# IPA pronunciations for names the voice may otherwise guess at.
PHONEMES = {
    "Khufu's": "ˈkuːfuːz",
    "Khufu": "ˈkuːfuː",
    "Merer's": "ˈmɛrərz",
    "Merer": "ˈmɛrər",
    "Tura": "ˈtʊərə",
    "Giza": "ˈɡiːzə",
    "Giza's": "ˈɡiːzəz",
    "Hatnub": "ˈhætnuːb",
}
# Written differently in the SSML than in the captions. Plain substitution is used
# because <sub> and newlines inside <prosody> make the SDK return offset -1.
SPOKEN = {"2600": "twenty-six hundred", "2013": "twenty thirteen"}

# Extra pause (ms) after a script line, on top of the sentence-boundary pause.
BREAK_AFTER = {1: 120, 2: 320, 4: 160, 6: 330, 11: 330, 15: 300, 18: 160, 19: 220}


def read_script():
    lines = []
    for raw in (ROOT / "script.txt").read_text(encoding="utf-8").splitlines():
        if raw.strip():
            num, text = raw.split("|", 1)
            lines.append((int(num), text.strip()))
    return lines


def build_ssml(lines, voice, rate):
    """Return the SSML plus the character span of every displayed token."""
    lang = voice[:5]
    parts = [
        '<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" '
        f'xmlns:mstts="https://www.w3.org/2001/mstts" xml:lang="{lang}">\n'
        f'<voice name="{voice}">\n'
        '<mstts:silence type="Leading-exact" value="80ms"/>\n'
        '<mstts:silence type="Tailing-exact" value="100ms"/>\n'
        '<mstts:silence type="Sentenceboundary-exact" value="260ms"/>\n'
        f'<prosody rate="{rate:+.1f}%" pitch="-2%">\n'
    ]
    pos = len(parts[0])
    spans = []

    def add(s):
        nonlocal pos
        parts.append(s)
        pos += len(s)

    for num, text in lines:
        for i, token in enumerate(text.split()):
            core = re.match(r"^([^\w]*)(.*?)([^\w]*)$", token)
            lead, word, trail = core.groups()
            add(escape(lead))
            start = pos
            if word in PHONEMES:
                add(f'<phoneme alphabet="ipa" ph="{PHONEMES[word]}">{escape(word)}</phoneme>')
            else:
                add(escape(SPOKEN.get(word, word)))
            spans.append({"line": num, "index": i, "text": token, "from": start, "to": pos})
            add(escape(trail) + " ")
        if num in BREAK_AFTER:
            add(f'<break time="{BREAK_AFTER[num]}ms"/>')
    add("\n</prosody>\n</voice>\n</speak>\n")
    return "".join(parts), spans


def synthesize(ssml, wav_path, key, region):
    config = speechsdk.SpeechConfig(subscription=key, region=region)
    config.set_speech_synthesis_output_format(
        speechsdk.SpeechSynthesisOutputFormat.Riff48Khz16BitMonoPcm)
    synth = speechsdk.SpeechSynthesizer(speech_config=config, audio_config=None)
    events = []

    def on_boundary(evt):
        if evt.boundary_type == speechsdk.SpeechSynthesisBoundaryType.Word:
            events.append({
                "text": evt.text,
                "offset": evt.text_offset,
                "start": evt.audio_offset / 1e7,
                "dur": evt.duration.total_seconds(),
            })

    synth.synthesis_word_boundary.connect(on_boundary)
    result = synth.speak_ssml_async(ssml).get()
    if result.reason != speechsdk.ResultReason.SynthesizingAudioCompleted:
        detail = result.cancellation_details
        sys.exit(f"Azure synthesis failed: {detail.reason}: {detail.error_details}")
    wav_path.write_bytes(result.audio_data)
    with wave.open(str(wav_path)) as w:
        duration = w.getnframes() / w.getframerate()
    return sorted(events, key=lambda e: e["start"]), duration


def align(events, spans, ssml):
    """Attach each boundary event to the displayed token it came from."""
    words = [dict(s, start=None, end=None, spoken=[]) for s in spans]
    unmatched, cursor = [], 0
    for ev in events:
        hit = None
        for i, w in enumerate(words):
            if w["from"] - 1 <= ev["offset"] < w["to"]:
                hit = i
                break
        if hit is None:  # alias text may not point into the SSML; match in order
            for i in range(cursor, min(cursor + 3, len(words))):
                token = words[i]["text"].lower()
                said = ev["text"].lower()
                if said and (said in token or said in SPOKEN.get(words[i]["text"], "").lower()):
                    hit = i
                    break
        if hit is None:
            unmatched.append(ev)
            continue
        cursor = hit
        w = words[hit]
        end = ev["start"] + ev["dur"]
        w["start"] = ev["start"] if w["start"] is None else min(w["start"], ev["start"])
        w["end"] = end if w["end"] is None else max(w["end"], end)
        w["spoken"].append(ev["text"])
    missing = [w["text"] for w in words if w["start"] is None]
    if not missing:
        # Azure sometimes stretches a word's duration to the end of its sentence;
        # a word cannot still be sounding after the next one has started.
        for current, following in zip(words, words[1:]):
            current["end"] = min(current["end"], following["start"])
    return words, unmatched, missing


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--voice", default="en-GB-RyanNeural")
    ap.add_argument("--target", type=float, default=54.4, help="narration length in seconds")
    args = ap.parse_args()

    key = os.environ.get("AZURE_SPEECH_KEY")
    region = os.environ.get("AZURE_SPEECH_REGION")
    if not key or not region:
        sys.exit("Set the AZURE_SPEECH_KEY and AZURE_SPEECH_REGION environment variables.")

    lines = read_script()
    audio_dir = ROOT / "assets" / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    wav = audio_dir / "narration.wav"

    rate = 0.0
    for attempt in range(1, 6):
        ssml, spans = build_ssml(lines, args.voice, rate)
        events, duration = synthesize(ssml, wav, key, region)
        print(f"attempt {attempt}: rate {rate:+.1f}% -> {duration:.2f} s")
        if abs(duration - args.target) <= 0.6:
            break
        # Pauses do not scale with rate, so correct on the speaking time only.
        pause = 3.5
        rate = ((1 + rate / 100) * (duration - pause) / (args.target - pause) - 1) * 100
        rate = max(-25.0, min(25.0, rate))

    words, unmatched, missing = align(events, spans, ssml)
    if missing:
        sys.exit(f"No timing for tokens: {missing}; unmatched events: {unmatched}")

    (ROOT / "narration.ssml").write_text(ssml, encoding="utf-8")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav),
                    "-c:a", "libmp3lame", "-b:a", "192k", str(ROOT / "narration.mp3")], check=True)
    spoken_words = len(spans)
    out = {
        "voice": args.voice,
        "rate_percent": round(rate, 1),
        "duration": round(duration, 3),
        "script_words": spoken_words,
        "words_per_minute": round(spoken_words / duration * 60, 1),
        "boundary_events": events,
        "words": [{k: (round(v, 3) if isinstance(v, float) else v)
                   for k, v in w.items() if k not in ("from", "to")} for w in words],
    }
    (ROOT / "timings.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"words {spoken_words}, {out['words_per_minute']} wpm, unmatched events {len(unmatched)}")


if __name__ == "__main__":
    main()
