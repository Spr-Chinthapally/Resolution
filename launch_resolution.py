"""Launch the built React app and this machine's offline ComfyUI installation."""
import os
from pathlib import Path
import shutil
import subprocess
import time
import urllib.request
import webbrowser

root = Path(__file__).resolve().parent
runtime = Path(os.environ["LOCALAPPDATA"]) / "ResolutionAI"
python = runtime / "cpu/Scripts/python.exe"
comfy = runtime / "ComfyUI"


def ready(url):
    try:
        with urllib.request.urlopen(url, timeout=2) as response:
            return response.status == 200
    except OSError:
        return False


children = []
try:
    if not ready("http://127.0.0.1:8188/system_stats"):
        shutil.copy2(root / "resolution_nodes.py", comfy / "custom_nodes")
        children.append(subprocess.Popen([python, "main.py", "--cpu", "--offline", "--cache-none",
            "--listen", "127.0.0.1", "--port", "8188", "--database-url", "sqlite:///:memory:",
            "--disable-auto-launch"], cwd=comfy))
    url = "http://127.0.0.1:3003/app"
    if not ready(url):
        children.append(subprocess.Popen([python, "resolution_local.py"], cwd=root))
    while not ready(url) or not ready("http://127.0.0.1:8188/system_stats"):
        if any(p.poll() is not None for p in children):
            raise RuntimeError("A local service stopped during startup.")
        time.sleep(1)
    webbrowser.open(url)
    while children and all(p.poll() is None for p in children):
        time.sleep(1)
except KeyboardInterrupt:
    pass
finally:
    for child in children:
        if child.poll() is None:
            child.terminate()
