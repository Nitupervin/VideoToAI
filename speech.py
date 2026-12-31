"""Isolated local worker so cancellation can stop inference or model download."""
import os
import sys
import json
from pathlib import Path

os.environ.update(HF_HUB_DISABLE_TELEMETRY='1', HF_HUB_DISABLE_IMPLICIT_TOKEN='1',
                  HF_HUB_DISABLE_PROGRESS_BARS='1', HF_HUB_DISABLE_XET='1')
from faster_whisper import WhisperModel
from faster_whisper.audio import decode_audio

def main(argv: list[str] | None = None) -> None:
    path, offset, length = (sys.argv[1:] if argv is None else argv)
    offset, length = float(offset), float(length)
    audio = decode_audio(path, sampling_rate=16000)[round(offset*16000):round((offset+length)*16000)]
    with open('speech.jsonl', 'w', encoding='utf8') as result:
        if audio.size:
            model = WhisperModel('small',device='cpu',compute_type='int8')
            segments, _ = model.transcribe(audio, vad_filter=True, beam_size=3)
            for seg in segments:
                result.write(json.dumps([seg.start,seg.end,seg.text.strip()])+'\n')
                Path('position').write_text(str(min(1,seg.end/length)))


if __name__ == '__main__':
    main()

