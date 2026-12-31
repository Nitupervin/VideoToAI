# Security Policy

## Reporting a Vulnerability

Please **do not** open a public GitHub issue for security vulnerabilities.

Instead, report security issues privately through **GitHub Private Vulnerability Reporting** in the repository's **Security** tab.

When reporting an issue, please include:

- A description of the vulnerability and its potential impact
- Steps to reproduce or a minimal proof of concept
- Affected Python / dependency versions

## Security Model & Scope

- **Local processing**: Video decoding, frame sampling, PDF generation, and Whisper transcription run locally. No media is uploaded to external inference services.
- **Subprocess execution**: External commands (`yt-dlp`, `ffmpeg`, `explorer`, `taskkill`) are invoked with argument lists (`shell=False`), and `yt-dlp` receives `--` before user-supplied URLs to prevent option injection.
- **URL validation**: Only `http://` and `https://` URLs with a non-empty hostname are accepted; `localhost`, `.local`, and literal loopback/private/link-local IP addresses are rejected.
- **No bundled binaries or credentials**: `FFmpeg`, `yt-dlp`, and model weights are not distributed in the repository, and Hugging Face telemetry and implicit token usage are disabled in `speech.py`.
