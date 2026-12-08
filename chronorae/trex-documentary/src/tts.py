"""Synthesize narration for every paragraph with Azure (cached).  Usage: python tts.py [chapter ...]"""
import hashlib
import os
import sys
import wave
from concurrent.futures import ThreadPoolExecutor

import azure.cognitiveservices.speech as speechsdk
from xml.sax.saxutils import escape

from common import CHAPTERS, OUT, VOICE, parse_chapter

TTS = OUT / "tts"
FIX = {"Tyrannosaurus": "tie-RAN-uh-SAWR-us", "Tarbosaurus": "TAR-buh-SAWR-us", "Nanotyrannus": "NAN-oh-tie-RAN-us",
       "Daspletosaurus": "das-PLEE-toh-SAWR-us", "Albertosaurus": "al-BER-toh-SAWR-us",
       "Gorgosaurus": "GOR-guh-SAWR-us", "Yutyrannus": "YOO-tie-RAN-us", "Guanlong": "gwahn-LONG",
       "Proceratosaurus": "pro-SAIR-uh-toh-SAWR-us", "Timurlengia": "tim-ur-LEN-jee-uh", "Lythronax": "LITH-roh-naks",
       "Manospondylus": "MAN-oh-SPON-dih-lus", "Dynamosaurus": "DYE-nuh-moh-SAWR-us", "Triceratops": "try-SAIR-uh-tops",
       "Edmontosaurus": "ed-MON-toh-SAWR-us", "Ankylosaurus": "ANG-kih-loh-SAWR-us", "Pachycephalosaurus": "PACK-ee-SEF-uh-loh-SAWR-us",
       "Thescelosaurus": "THESS-sel-oh-SAWR-us", "Torosaurus": "TOR-oh-SAWR-us", "Deinonychus": "dye-NON-ih-kus",
       "Chicxulub": "CHICK-shuh-loob", "Zhuchengtyrannus": "joo-CHUNG-tie-RAN-us", "Moros": "MOR-os",
       "Osborn": "OZ-born"}


def ssml_for(sentences, rate):
    body = []
    for s in sentences:
        s = escape(s)
        for k, v in FIX.items():
            s = s.replace(k, f'<sub alias="{v}">{k}</sub>')
        body.append(s)
    return ('<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xmlns:mstts="https://www.w3.org/2001/mstts" xml:lang="en-GB">'
            f'<voice name="{VOICE}"><mstts:silence type="Sentenceboundary-exact" value="330ms"/>'
            f'<mstts:silence type="Leading-exact" value="60ms"/><mstts:silence type="Tailing-exact" value="120ms"/>'
            f'<prosody rate="{rate:+.0f}%" pitch="-3%">{" ".join(body)}</prosody></voice></speak>')


def path_for(sentences, rate):
    h = hashlib.sha1((VOICE + f"{rate}" + "|".join(sentences)).encode()).hexdigest()[:16]
    return TTS / f"{h}.wav"


def synth(sentences, rate=-10):
    p = path_for(sentences, rate)
    if p.exists():
        return p
    cfg = speechsdk.SpeechConfig(subscription=os.environ["AZURE_SPEECH_KEY"], region=os.environ["AZURE_SPEECH_REGION"])
    cfg.set_speech_synthesis_output_format(speechsdk.SpeechSynthesisOutputFormat.Riff48Khz16BitMonoPcm)
    for attempt in range(6):
        syn = speechsdk.SpeechSynthesizer(speech_config=cfg, audio_config=None)
        r = syn.speak_ssml_async(ssml_for(sentences, rate)).get()
        if r.reason == speechsdk.ResultReason.SynthesizingAudioCompleted:
            p.write_bytes(r.audio_data)
            return p
        import time
        time.sleep(3 * (attempt + 1))
    raise SystemExit(f"TTS failed: {r.cancellation_details.error_details}")


def duration(p):
    with wave.open(str(p)) as w:
        return w.getnframes() / w.getframerate()


def main():
    TTS.mkdir(parents=True, exist_ok=True)
    chs = [int(a) for a in sys.argv[1:]] or [c[0] for c in CHAPTERS]
    jobs = [b[2] for n in chs for b in parse_chapter(n) if b[0] == "para"]
    with ThreadPoolExecutor(4) as ex:
        for i, p in enumerate(ex.map(synth, jobs)):
            if i % 25 == 0:
                print(f"tts {i}/{len(jobs)}", flush=True)
    print("tts done", len(jobs))


if __name__ == "__main__":
    main()
