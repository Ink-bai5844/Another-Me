# Another Me UI Prototype

The new Another Me frontend. It is isolated from the legacy `web/` implementation and connects to the existing Python REST API, SnowLuma adapter, automatic-reply manager, persona pipeline, memory store, import tasks, and model traces.

Run:

```powershell
cd "D:\Code\Python\Another Me"
python run.py
```

Open `http://127.0.0.1:8730/?variant=A`. The legacy UI remains available at `/legacy/`.

Variants:

- `A`: command-center sidebar workspace
- `B`: conversation-first split workspace
- `C`: compact control-room workspace

Use the fixed bottom switcher or `Alt + Left/Right` to compare variants.
