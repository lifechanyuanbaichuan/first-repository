# first-repository

## RTMP Single-Channel Relay GUI (Windows)

This repository now includes a small Tkinter desktop app for relaying one RTMP input (for example from OBS) to a single YouTube channel.

### File

- `rtmp_relay_gui.py` - GUI app to start/stop FFmpeg relay and save settings.

### Requirements

1. Windows with Python 3.10+.
2. FFmpeg installed and available in `PATH` (or provide full path in the app).

### Run

```bash
python rtmp_relay_gui.py
```

### Typical workflow

1. In OBS, configure stream output to an RTMP source endpoint you control.
2. In this app, fill:
   - Source RTMP URL
   - YouTube stream key (target channel)
   - Output endpoint (`rtmp://a.rtmp.youtube.com/live2` by default)
3. Click **Start Relay**.
4. Monitor logs and click **Stop Relay** when finished.

### Notes

- The app hides the full target URL in command logs to avoid leaking the stream key.
- Do not share your stream key.
