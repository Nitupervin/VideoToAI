# Video to AI

A lightweight Windows desktop application that converts a public video URL or local video file into a timestamped visual PDF report and a matching UTF-8 plain-text transcript.

## Download

[![Download for Windows](https://img.shields.io/badge/Download-Windows-blue?style=for-the-badge&logo=windows)](https://github.com/Nitupervin/VideoToAI/releases/latest)

Free and open-source. No Python installation required.

## Screenshots

| Ready | Completed |
| --- | --- |
| ![Ready](screenshots/videotoai_gui_ready.png) | ![Completed](screenshots/videotoai_gui_complete.png) |

## Features

- **Flexible input sources**: Supports public `http://` / `https://` video URLs (via `yt-dlp`) and local video files (`.mp4`, `.mkv`, `.mov`, `.avi`, `.webm`, `.m4v`, `.wmv`, `.mpeg`, `.mpg`).
- **Configurable frame sampling**:
  - **Quick**: 1 frame every 5 seconds
  - **Standard**: 1 frame every 2 seconds
  - **Detailed**: 2 frames per second
- **Clip range selection**: Optional start and end timestamps in seconds, `MM:SS`, or `HH:MM:SS` (decimal seconds supported; end is exclusive).
- **Subtitle & local transcription pipeline**:
  1. Sidecar UTF-8 subtitles placed beside a local video (e.g., `movie.en.srt`, `movie.vtt`)
  2. Embedded text subtitle tracks
  3. Local speech-to-text via Faster Whisper (`small`, CPU `int8`) when no subtitles are available
- **Safe output handling**: Reports are saved to `%USERPROFILE%\Videos\VideoToAI` with automatic filename deduplication so existing reports are never overwritten.
- **Large-report safeguard**: Prompts for confirmation when a clip will generate 200 or more frames.

## System Requirements

- **Operating System**: Windows 10 or Windows 11 (x64)
  - Uses Windows Arial system fonts (`%WINDIR%\Fonts\arial.ttf` and `arialbd.ttf`) for PDF generation and `taskkill` for subprocess cancellation.
- **Python**: 3.12 (with Tkinter, included in the standard Windows Python installer)
- **External Tools** (installed separately, not bundled in this repository):
  - `yt-dlp` (on `PATH` or installed via WinGet)
  - `FFmpeg` (on `PATH` or installed via WinGet)

## Installation

### Option A: Standalone Windows Release (No Python Required)

1. Download and extract `VideoToAI-win64.zip` from the GitHub Releases page (keep `VideoToAI.exe` and the `_internal` folder together in the same directory).
2. Verify the archive checksum against `VideoToAI-win64.zip.sha256` if desired.
3. Double-click `VideoToAI.exe` to launch.
4. On first launch, if `yt-dlp` or `FFmpeg` are not found, Video to AI offers to download and SHA-256 verify them from their official GitHub releases into `%LOCALAPPDATA%\VideoToAI\bin` (or you can install them manually via `winget install yt-dlp.yt-dlp` and `winget install yt-dlp.FFmpeg`). You can skip this if you only process local videos.

### Option B: Run from Source

1. Clone or download this repository.
2. Create and activate a Python 3.12 virtual environment:
   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
3. Install Python dependencies:
   ```powershell
   pip install -r requirements.txt
   ```
4. Install external executables (`yt-dlp` and `FFmpeg`) if they are not already on your `PATH`:
   ```powershell
   winget install yt-dlp.yt-dlp
   winget install yt-dlp.FFmpeg
   ```

## Usage

Start the application:

```powershell
python app.py
```

1. Paste a public video URL or click **Choose file…** to select a local video.
2. Choose **Quick**, **Standard**, or **Detailed** frame sampling.
3. Optionally enter a **Start time** and **End time**.
4. Click **Create report**.
5. Once complete, click **Open output folder** to view the generated `.pdf` report and `.txt` transcript in `%USERPROFILE%\Videos\VideoToAI`.

## First-Use Model Downloads & External Dependencies

- **Faster Whisper (`small`, CPU INT8)**: If a video has an audio track and no sidecar or embedded subtitles, the isolated local worker ([speech.py](speech.py)) downloads the Faster Whisper `small` model from Hugging Face on first use and caches it in the local Hugging Face cache directory. Subsequent runs work offline.
- **FFmpeg**: Used by `yt-dlp` for stream muxing and by the transcription pipeline to extract 16 kHz mono WAV audio before running Whisper.
- **yt-dlp**: Invoked with `--ignore-config --no-playlist --no-cache-dir` to fetch public video metadata, media, and available captions.

## Privacy

- Frame extraction, PDF generation, and speech-to-text transcription run **locally on your machine**. No video or audio is sent to external inference APIs.
- [speech.py](speech.py) disables Hugging Face telemetry and implicit token usage (`HF_HUB_DISABLE_TELEMETRY=1`, `HF_HUB_DISABLE_IMPLICIT_TOKEN=1`).
- Network requests occur only when downloading a public URL via `yt-dlp` or downloading the Faster Whisper `small` model on first use.

## Limitations

- **Windows-specific**: Relies on Windows Arial fonts and `taskkill`.
- **No live streams or playlists**: Only single recorded videos are supported.
- **Full-source URL downloads**: Public URLs download the full source video even when a start/end clip is specified.
- **Memory & file size**: Detailed sampling on long videos (200+ frames) produces large PDFs and may require substantial RAM.
- **Font coverage**: The PDF uses Arial; characters outside Arial's glyph coverage may not render in the PDF, though the companion `.txt` transcript preserves full UTF-8 text.

## License

Licensed under the [MIT License](LICENSE). See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for third-party dependency licenses.
