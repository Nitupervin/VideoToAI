Video to AI
Open the desktop shortcut or run python app.py with Python 3.12.
Reports are saved in %USERPROFILE%\Videos\VideoToAI. Existing reports are preserved.
Use a public HTTP(S) video page supported by yt-dlp or browse for a local file.
Downloads use the full source even when selecting a clip. Live streams and playlists are excluded.
Times accept seconds, MM:SS, or HH:MM:SS with decimal seconds. End is exclusive.
The first sample is at the start time. All timestamps refer to the original video.
Quick samples every five seconds, Standard every two, and Detailed every half second.
Reports with 200 or more images require confirmation. Large reports may need substantial RAM.

Place matching UTF-8 captions beside local video files, e.g. movie.en.srt or movie.vtt.
Sidecar subtitles take priority, then embedded text subtitles, then local transcription.
Online subtitles prefer manual tracks, then automatic ones, with English preferred.
Faster Whisper Small runs locally on CPU with INT8. First use downloads model files
from Hugging Face and retains them in its cache. No media is sent for inference.
The PDF uses Arial. The UTF-8 transcript preserves scripts outside its font coverage.
Requires Python with Tk, PyAV, Pillow, reportlab, faster-whisper, yt-dlp and FFmpeg.
Remove the desktop shortcut and application directory to uninstall. Reports are separate.
