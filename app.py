from __future__ import annotations

import queue
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from engine import Cancelled, executable, install_tool, missing_tools, process, tools_dir

APP_TITLE = "Video to AI"


class VideoToAIApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry("760x670")
        self.root.minsize(710, 630)
        self.root.configure(bg="#f3f5f8")
        self.events: queue.Queue[tuple] = queue.Queue()
        self.cancel_event = threading.Event()
        self.worker: threading.Thread | None = None
        self.busy = False
        self.last_outputs: tuple[Path, Path] | None = None
        self.source_var = tk.StringVar()
        self.mode_var = tk.StringVar(value="Standard")
        self.start_var = tk.StringVar()
        self.end_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Ready")
        self.progress_var = tk.DoubleVar(value=0)
        self._build_ui()
        self.root.update_idletasks()
        self.root.minsize(max(710,self.root.winfo_reqwidth()),self.root.winfo_reqheight())
        self.root.protocol("WM_DELETE_WINDOW", self._close)
        self.root.after(100, self._poll_events)
        self.root.after(250, self._check_tools_on_startup)

    def _build_ui(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TFrame", background="#f3f5f8")
        style.configure("Card.TFrame", background="#ffffff")
        style.configure("TLabel", background="#f3f5f8", foreground="#202a38", font=("Segoe UI", 10))
        style.configure("Card.TLabel", background="#ffffff", foreground="#202a38", font=("Segoe UI", 10))
        style.configure("Title.TLabel", background="#f3f5f8", foreground="#182536", font=("Segoe UI", 24, "bold"))
        style.configure("Sub.TLabel", background="#f3f5f8", foreground="#647185", font=("Segoe UI", 10))
        style.configure("CardHead.TLabel", background="#ffffff", foreground="#182536", font=("Segoe UI", 12, "bold"))
        style.configure("TButton", font=("Segoe UI", 10), padding=(12, 8))
        style.configure("Accent.TButton", font=("Segoe UI", 10, "bold"), padding=(16, 9))
        style.map("Accent.TButton", background=[("!disabled", "#356de6"), ("disabled", "#a8b9dc")], foreground=[("!disabled", "white")])
        style.configure("Horizontal.TProgressbar", troughcolor="#e7ebf2", background="#356de6", thickness=10)
        outer = ttk.Frame(self.root, padding=(30, 24, 30, 20))
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="Video to AI", style="Title.TLabel").pack(anchor="w")
        ttk.Label(outer, text="Turn a video into a timestamped visual and transcript report.", style="Sub.TLabel").pack(anchor="w", pady=(3, 18))

        card = ttk.Frame(outer, style="Card.TFrame", padding=20)
        card.pack(fill="x")
        ttk.Label(card, text="Video source", style="CardHead.TLabel").pack(anchor="w", pady=(0, 10))
        source_row = ttk.Frame(card, style="Card.TFrame")
        source_row.pack(fill="x")
        self.source_entry = ttk.Entry(source_row, textvariable=self.source_var, font=("Segoe UI", 10))
        self.source_entry.pack(side="left", fill="x", expand=True, ipady=6)
        self.browse_button = ttk.Button(source_row, text="Choose file…", command=self._browse)
        self.browse_button.pack(side="left", padx=(9, 0))
        ttk.Label(card, text="Paste a public video URL or choose a video stored on this PC.", style="Card.TLabel", foreground="#647185").pack(anchor="w", pady=(7, 0))

        settings = ttk.Frame(outer, style="Card.TFrame", padding=20)
        settings.pack(fill="x", pady=(14, 0))
        ttk.Label(settings, text="Frame sampling", style="CardHead.TLabel").pack(anchor="w", pady=(0, 10))
        modes = ttk.Frame(settings, style="Card.TFrame")
        modes.pack(fill="x")
        for label, detail in (("Quick", "1 frame / 5 sec"), ("Standard", "1 frame / 2 sec"), ("Detailed", "2 frames / sec")):
            block = ttk.Frame(modes, style="Card.TFrame")
            block.pack(side="left", fill="x", expand=True)
            ttk.Radiobutton(block, text=label, value=label, variable=self.mode_var).pack(anchor="w")
            ttk.Label(block, text=detail, style="Card.TLabel", foreground="#647185").pack(anchor="w", padx=(23, 0), pady=(2, 0))
        clip = ttk.Frame(settings, style="Card.TFrame")
        clip.pack(fill="x", pady=(15, 0))
        ttk.Label(clip, text="Start time", style="Card.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(clip, text="End time", style="Card.TLabel").grid(row=0, column=1, sticky="w", padx=(14, 0))
        self.start_entry = ttk.Entry(clip, textvariable=self.start_var, width=17)
        self.start_entry.grid(row=1, column=0, sticky="w", pady=(5, 0))
        self.end_entry = ttk.Entry(clip, textvariable=self.end_var, width=17)
        self.end_entry.grid(row=1, column=1, sticky="w", padx=(14, 0), pady=(5, 0))
        ttk.Label(clip, text="Optional. Use seconds or HH:MM:SS.", style="Card.TLabel", foreground="#647185").grid(row=1, column=2, sticky="w", padx=(14, 0))

        status = ttk.Frame(outer, style="TFrame")
        status.pack(fill="x", pady=(19, 0))
        self.status_label = ttk.Label(status, textvariable=self.status_var)
        self.status_label.pack(anchor="w")
        self.progress = ttk.Progressbar(status, variable=self.progress_var, maximum=1.0, mode="determinate")
        self.progress.pack(fill="x", pady=(7, 0))
        buttons = ttk.Frame(outer, style="TFrame")
        buttons.pack(fill="x", pady=(13, 0))
        self.run_button = ttk.Button(buttons, text="Create report", style="Accent.TButton", command=self._start)
        self.run_button.pack(side="left")
        self.cancel_button = ttk.Button(buttons, text="Cancel", command=self._cancel, state="disabled")
        self.cancel_button.pack(side="left", padx=(8, 0))
        self.open_button = ttk.Button(buttons, text="Open output folder", command=self._open_output, state="disabled")
        self.open_button.pack(side="right")
        ttk.Label(outer, text="The PDF includes sampled frames and a transcript. A plain-text transcript is saved alongside it.", style="Sub.TLabel", wraplength=680).pack(anchor="w", pady=(13, 0))

    def _browse(self) -> None:
        path = filedialog.askopenfilename(title="Choose a video", filetypes=[("Video files", "*.mp4 *.mkv *.mov *.avi *.webm *.m4v *.wmv *.mpeg *.mpg"), ("All files", "*.*")])
        if path:
            self.source_var.set(path)

    def _start(self) -> None:
        if self.busy:
            return
        source = self.source_var.get().strip()
        if not source:
            messagebox.showerror(APP_TITLE, "Enter a public video URL or choose a local video file.", parent=self.root)
            return
        if not (source.lower().startswith(("https://", "http://")) or Path(source).is_file()):
            messagebox.showerror(APP_TITLE, "That source is not a valid URL or an existing local file.", parent=self.root)
            return
        if source.lower().startswith(("https://", "http://")) and not executable("yt-dlp"):
            if not self._prompt_install_tools(["yt-dlp"] + ([] if executable("ffmpeg") else ["ffmpeg"])):
                messagebox.showerror(APP_TITLE, "yt-dlp is required to download public video URLs.", parent=self.root)
                return
            self._start_tool_install(["yt-dlp"] + ([] if executable("ffmpeg") else ["ffmpeg"]), then_run=(source, self.mode_var.get(), self.start_var.get().strip(), self.end_var.get().strip()))
            return
        self._launch_job(source, self.mode_var.get(), self.start_var.get().strip(), self.end_var.get().strip())

    def _launch_job(self, source: str, mode: str, start: str, end: str) -> None:
        self.cancel_event = threading.Event()
        self.busy = True
        self.progress_var.set(0)
        self.status_var.set("Starting…")
        self.run_button.configure(state="disabled")
        self.cancel_button.configure(state="normal")
        self.open_button.configure(state="disabled")
        self.worker = threading.Thread(target=self._run_job, args=(source, mode, start, end), daemon=True)
        self.worker.start()

    def _check_tools_on_startup(self) -> None:
        missing = missing_tools()
        if missing and not self.busy and self._prompt_install_tools(missing):
            self._start_tool_install(missing)

    def _prompt_install_tools(self, tools: list[str]) -> bool:
        details = []
        if "yt-dlp" in tools:
            details.append("• yt-dlp (The Unlicense) — downloads public video URLs")
        if "ffmpeg" in tools:
            details.append("• FFmpeg (GPL-3.0) — stream muxing and audio extraction")
        msg = (
            "Optional external tools were not found on this PC:\n\n"
            + "\n".join(details)
            + f"\n\nDownload and verify (SHA-256) from official GitHub releases into:\n{tools_dir()}?\n\n"
            + "(You can click No to skip and process local videos offline.)"
        )
        return messagebox.askyesno(APP_TITLE, msg, parent=self.root)

    def _start_tool_install(self, tools: list[str], then_run: tuple[str, str, str, str] | None = None) -> None:
        self.cancel_event = threading.Event()
        self.busy = True
        self.progress_var.set(0)
        self.status_var.set("Preparing tool download…")
        self.run_button.configure(state="disabled")
        self.cancel_button.configure(state="normal")
        self.worker = threading.Thread(target=self._run_tool_install, args=(tools, then_run), daemon=True)
        self.worker.start()

    def _run_tool_install(self, tools: list[str], then_run: tuple[str, str, str, str] | None) -> None:
        try:
            total = len(tools)
            for idx, name in enumerate(tools):
                install_tool(
                    name,
                    lambda msg, frac, i=idx: self.events.put(("progress", msg, (i + frac) / total)),
                    self.cancel_event,
                )
            self.events.put(("tools_done", then_run))
        except Cancelled:
            self.events.put(("cancelled",))
        except Exception as exc:
            self.events.put(("error", f"Tool setup failed:\n{exc}"))

    def _run_job(self, source: str, mode: str, start: str, end: str) -> None:
        output = Path.home() / "Videos" / "VideoToAI"
        try:
            result = process(source, output, mode, start, end,
                             lambda message, fraction: self.events.put(("progress", message, fraction)),
                             lambda message: self._confirm_from_worker(message), self.cancel_event)
            self.events.put(("done", result))
        except Cancelled:
            self.events.put(("cancelled",))
        except Exception as exc:
            self.events.put(("error", str(exc)))

    def _confirm_from_worker(self, message: str) -> bool:
        answer = threading.Event()
        result = [False]
        self.events.put(("confirm", message, answer, result))
        while not answer.wait(0.1):
            if self.cancel_event.is_set():
                return False
        return result[0]

    def _poll_events(self) -> None:
        try:
            while True:
                event = self.events.get_nowait()
                kind = event[0]
                if kind == "progress":
                    self.status_var.set(event[1])
                    self.progress_var.set(max(0, min(1, float(event[2]))))
                elif kind == "confirm":
                    _, message, answer, result = event
                    if self.root.winfo_exists() and not self.cancel_event.is_set():
                        result[0] = messagebox.askyesno(APP_TITLE, message, icon="warning", parent=self.root)
                    answer.set()
                elif kind == "done":
                    self.last_outputs = event[1]
                    self.status_var.set("Report complete")
                    self.progress_var.set(1)
                    self._finish_controls()
                    messagebox.showinfo(APP_TITLE, f"Saved report and transcript in:\n{self.last_outputs[0].parent}", parent=self.root)
                elif kind == "tools_done":
                    then_run = event[1]
                    self.status_var.set("External tools ready")
                    self.progress_var.set(1)
                    self._finish_controls()
                    if then_run:
                        self._launch_job(*then_run)
                elif kind == "cancelled":
                    self.status_var.set("Cancelled. Temporary files were cleaned up.")
                    self._finish_controls()
                elif kind == "error":
                    self.status_var.set("Could not create the report")
                    self._finish_controls()
                    if self.root.state() == "withdrawn":
                        continue
                    messagebox.showerror(APP_TITLE, event[1] or "An unknown error occurred.", parent=self.root)
        except queue.Empty:
            pass
        if self.root.winfo_exists():
            self.root.after(100, self._poll_events)

    def _finish_controls(self) -> None:
        self.busy = False
        self.run_button.configure(state="normal")
        self.cancel_button.configure(state="disabled")
        if self.last_outputs:
            self.open_button.configure(state="normal")

    def _cancel(self) -> None:
        if self.busy:
            self.cancel_event.set()
            self.status_var.set("Cancelling…")
            self.cancel_button.configure(state="disabled")

    def _open_output(self) -> None:
        if self.last_outputs:
            try:
                subprocess.Popen(["explorer", "/select,", str(self.last_outputs[0])])
            except OSError as exc:
                messagebox.showerror(APP_TITLE, f"Could not open the output folder.\n{exc}", parent=self.root)

    def _close(self) -> None:
        if self.busy:
            if not messagebox.askyesno(APP_TITLE, "Cancel the current job and close?", parent=self.root):
                return
            self._cancel()
            self.root.withdraw()
            self._wait_to_close()
            return
        self.root.destroy()

    def _wait_to_close(self):
        if self.worker and self.worker.is_alive():
            self.root.after(100, self._wait_to_close)
        else:
            self.root.destroy()


def main() -> None:
    if len(sys.argv) >= 2 and sys.argv[1] == "--speech-worker":
        import speech
        speech.main(sys.argv[2:])
        return
    root = tk.Tk()
    VideoToAIApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
