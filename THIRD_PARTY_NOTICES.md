# Third-Party Notices

This project relies on the following third-party Python packages and external tools. None of the external binaries or model weights are bundled in this repository.

## Direct Python Dependencies (`requirements.txt`)

| Package | Version | License | Homepage |
| --- | --- | --- | --- |
| `av` (PyAV) | 16.0.1 | BSD-3-Clause | https://pyav.basswood-io.com |
| `Pillow` | 13.0.0 | MIT-CMU | https://python-pillow.org |
| `reportlab` | 5.2.0 | BSD License | https://www.reportlab.com/ |
| `faster-whisper` | 1.2.1 | MIT | https://github.com/SYSTRAN/faster-whisper |

## Key Transitive Python Dependencies

| Package | Version | License | Homepage |
| --- | --- | --- | --- |
| `ctranslate2` | 4.9.5 | MIT | https://opennmt.net |
| `huggingface_hub` | 2.8.0 | Apache-2.0 | https://github.com/huggingface/huggingface_hub |
| `onnxruntime` | 1.32.0 | MIT | https://onnxruntime.ai |
| `tokenizers` | 0.23.3 | Apache-2.0 | https://github.com/huggingface/tokenizers |
| `tqdm` | 4.70.2 | MPL-2.0 AND MIT | https://tqdm.github.io |
| `charset-normalizer` | 3.5.3 | MIT | https://github.com/jawah/charset_normalizer |

## External Tools & Model Weights (Not Bundled)

- **yt-dlp** (`https://github.com/yt-dlp/yt-dlp`) — The Unlicense. Installed separately by the user for public URL downloads.
- **FFmpeg** (`https://ffmpeg.org/`) — LGPL-2.1-or-later or GPL-3.0 depending on the user's installed build. Installed separately by the user.
- **Faster Whisper `small` model** — MIT License (derived from OpenAI Whisper). Downloaded on first local transcription from Hugging Face Hub and cached locally.
