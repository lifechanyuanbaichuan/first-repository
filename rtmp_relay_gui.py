import json
import os
import signal
import subprocess
import threading
import tkinter as tk
from tkinter import messagebox, ttk

APP_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(APP_DIR, "relay_config.json")


class RelayApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("RTMP Single-Channel Relay")
        self.root.geometry("760x520")

        self.process: subprocess.Popen | None = None
        self.log_thread: threading.Thread | None = None
        self.stop_requested = False

        self.source_var = tk.StringVar()
        self.youtube_key_var = tk.StringVar()
        self.output_url_var = tk.StringVar(value="rtmp://a.rtmp.youtube.com/live2")
        self.ffmpeg_var = tk.StringVar(value="ffmpeg")
        self.status_var = tk.StringVar(value="Idle")

        self._build_ui()
        self._load_config()

    def _build_ui(self) -> None:
        frame = ttk.Frame(self.root, padding=12)
        frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(frame, text="Source RTMP URL (from OBS custom output):").grid(row=0, column=0, sticky="w")
        ttk.Entry(frame, textvariable=self.source_var, width=95).grid(row=1, column=0, sticky="ew", pady=(0, 10))

        ttk.Label(frame, text="YouTube stream key (target channel):").grid(row=2, column=0, sticky="w")
        ttk.Entry(frame, textvariable=self.youtube_key_var, show="*", width=95).grid(row=3, column=0, sticky="ew", pady=(0, 10))

        ttk.Label(frame, text="YouTube output RTMP endpoint:").grid(row=4, column=0, sticky="w")
        ttk.Entry(frame, textvariable=self.output_url_var, width=95).grid(row=5, column=0, sticky="ew", pady=(0, 10))

        ttk.Label(frame, text="FFmpeg executable path (default: ffmpeg in PATH):").grid(row=6, column=0, sticky="w")
        ttk.Entry(frame, textvariable=self.ffmpeg_var, width=95).grid(row=7, column=0, sticky="ew", pady=(0, 10))

        controls = ttk.Frame(frame)
        controls.grid(row=8, column=0, sticky="w", pady=(0, 10))

        self.start_btn = ttk.Button(controls, text="Start Relay", command=self.start_relay)
        self.start_btn.pack(side=tk.LEFT)

        self.stop_btn = ttk.Button(controls, text="Stop Relay", command=self.stop_relay, state=tk.DISABLED)
        self.stop_btn.pack(side=tk.LEFT, padx=(8, 0))

        ttk.Button(controls, text="Save Config", command=self._save_config).pack(side=tk.LEFT, padx=(8, 0))

        ttk.Label(frame, textvariable=self.status_var, foreground="blue").grid(row=9, column=0, sticky="w")

        self.log_text = tk.Text(frame, height=18, wrap="word")
        self.log_text.grid(row=10, column=0, sticky="nsew", pady=(8, 0))

        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=self.log_text.yview)
        scrollbar.grid(row=10, column=1, sticky="ns", pady=(8, 0))
        self.log_text.configure(yscrollcommand=scrollbar.set)

        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(10, weight=1)

    def _append_log(self, text: str) -> None:
        self.log_text.insert(tk.END, text)
        self.log_text.see(tk.END)

    def _load_config(self) -> None:
        if not os.path.exists(CONFIG_PATH):
            return
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.source_var.set(data.get("source_rtmp", ""))
            self.youtube_key_var.set(data.get("youtube_stream_key", ""))
            self.output_url_var.set(data.get("youtube_output_url", "rtmp://a.rtmp.youtube.com/live2"))
            self.ffmpeg_var.set(data.get("ffmpeg", "ffmpeg"))
        except Exception as exc:
            messagebox.showwarning("Config", f"Failed to load config: {exc}")

    def _save_config(self) -> None:
        data = {
            "source_rtmp": self.source_var.get().strip(),
            "youtube_stream_key": self.youtube_key_var.get().strip(),
            "youtube_output_url": self.output_url_var.get().strip(),
            "ffmpeg": self.ffmpeg_var.get().strip(),
        }
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        self._append_log("[INFO] Config saved.\n")

    def _build_ffmpeg_command(self) -> list[str]:
        ffmpeg_bin = self.ffmpeg_var.get().strip() or "ffmpeg"
        source = self.source_var.get().strip()
        output = self.output_url_var.get().strip()
        stream_key = self.youtube_key_var.get().strip()

        target = f"{output}/{stream_key}"
        return [
            ffmpeg_bin,
            "-reconnect", "1",
            "-reconnect_streamed", "1",
            "-reconnect_delay_max", "5",
            "-i", source,
            "-c", "copy",
            "-f", "flv",
            target,
        ]

    def start_relay(self) -> None:
        if self.process is not None:
            messagebox.showinfo("Relay", "Relay is already running.")
            return

        if not self.source_var.get().strip() or not self.youtube_key_var.get().strip():
            messagebox.showerror("Missing input", "Please fill source RTMP URL and YouTube stream key.")
            return

        command = self._build_ffmpeg_command()
        self._append_log("[INFO] Starting relay...\n")
        self._append_log("[CMD] " + " ".join(command[:-1]) + " <hidden_target>\n")

        try:
            self.process = subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                universal_newlines=True,
            )
        except FileNotFoundError:
            self.process = None
            messagebox.showerror("FFmpeg not found", "Cannot find ffmpeg. Install FFmpeg and set executable path.")
            return
        except Exception as exc:
            self.process = None
            messagebox.showerror("Start error", str(exc))
            return

        self.stop_requested = False
        self.status_var.set("Running")
        self.start_btn.configure(state=tk.DISABLED)
        self.stop_btn.configure(state=tk.NORMAL)

        self.log_thread = threading.Thread(target=self._pipe_logs, daemon=True)
        self.log_thread.start()

    def _pipe_logs(self) -> None:
        assert self.process is not None
        for line in self.process.stdout:
            self.root.after(0, self._append_log, line)

        exit_code = self.process.wait()
        self.process = None

        if self.stop_requested:
            self.root.after(0, self.status_var.set, "Stopped")
            self.root.after(0, self._append_log, "[INFO] Relay stopped by user.\n")
        else:
            self.root.after(0, self.status_var.set, f"Exited ({exit_code})")
            self.root.after(0, self._append_log, f"[WARN] Relay exited unexpectedly with code {exit_code}.\n")

        self.root.after(0, lambda: self.start_btn.configure(state=tk.NORMAL))
        self.root.after(0, lambda: self.stop_btn.configure(state=tk.DISABLED))

    def stop_relay(self) -> None:
        if self.process is None:
            return

        self.stop_requested = True
        self._append_log("[INFO] Stopping relay...\n")
        try:
            if os.name == "nt":
                self.process.send_signal(signal.CTRL_BREAK_EVENT)
            else:
                self.process.terminate()
        except Exception:
            self.process.kill()


if __name__ == "__main__":
    root = tk.Tk()
    app = RelayApp(root)
    root.mainloop()
