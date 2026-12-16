"""Local classroom launcher. Run python demo.py from a fresh checkout."""
import argparse
import hashlib
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import time
import urllib.request
import venv

ROOT = Path(__file__).resolve().parent
API = ROOT / "backend" / "krishiai_backend"
APP = ROOT / "frontend"
HOME = ROOT / ".demo"
PYTHON = HOME / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
MODEL = HOME / "leaf.onnx"
DIGEST = "3cb2ede8723dcbcd70db7d5bb99cc0d61466c304b2c91b26f2d0d54db9fb75f3"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--setup", action="store_true", help="refresh dependencies after pulling updates")
    args = parser.parse_args()
    node, npm = shutil.which("node"), shutil.which("npm")
    if not node or not npm or sys.version_info[:2] not in ((3,12),(3,13)):
        sys.exit("Use Python 3.12 or 3.13 and Node 22.12+ or 24 with npm.")
    if not PYTHON.exists():
        venv.create(HOME, with_pip=True)
    key = HOME / "secret"
    if not key.exists():
        key.write_text(secrets.token_urlsafe(48))
        key.chmod(0o600)
    env = dict(os.environ, DJANGO_DEBUG="True", DJANGO_SECRET_KEY=key.read_text(),
               DJANGO_ALLOWED_HOSTS="localhost,127.0.0.1", POSTGRES_HOST="", CACHE_URL="",
               DISEASE_MODEL_PATH=str(MODEL), VITE_API_BASE_URL="/api/v1",
               OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")
    marker = HOME / "installed"
    vite = APP / "node_modules/vite/bin/vite.js"
    signature = hashlib.sha256((API.parent / "requirements.txt").read_bytes()
                               + (APP / "package-lock.json").read_bytes()).hexdigest()
    if args.setup or not marker.exists() or marker.read_text().strip() != signature or not vite.is_file():
        subprocess.run([PYTHON,"-m","pip","install","-r",API.parent/"requirements.txt"],check=True,env=env)
        subprocess.run([npm,"ci","--no-audit","--no-fund"],cwd=APP,check=True)
        marker.write_text(signature)
    if not MODEL.exists() or hashlib.sha256(MODEL.read_bytes()).hexdigest() != DIGEST:
        if MODEL.exists():
            sys.exit("Unexpected .demo/leaf.onnx checksum. Move it aside and retry.")
        result = subprocess.run([PYTHON,API.parent/"download_disease_model.py"],env=env)
        if result.returncode:
            print("Leaf model download failed. Continuing without scans. Restart online to retry.")
    subprocess.run([PYTHON,"manage.py","migrate","--noinput"],cwd=API,env=env,check=True)
    children = []
    try:
        children.append(subprocess.Popen([PYTHON,"manage.py","runserver","127.0.0.1:8000","--noreload"],cwd=API,env=env))
        for _ in range(90):
            if children[0].poll() is not None:
                sys.exit("Django stopped. Check port 8000 and the error above.")
            try:
                with urllib.request.urlopen("http://127.0.0.1:8000/api/v1/ready",timeout=2) as response:
                    if response.status == 200:
                        break
            except OSError:
                pass
            time.sleep(1)
        else:
            sys.exit("Backend did not become ready.")
        children.append(subprocess.Popen([node,vite,"--host","127.0.0.1","--strictPort"],cwd=APP,env=env))
        print("Open http://127.0.0.1:5173 after Vite starts. Press Ctrl+C to stop.",flush=True)
        while all(p.poll() is None for p in children):
            time.sleep(.5)
        sys.exit("One server stopped. Check the logs above.")
    except KeyboardInterrupt:
        pass
    finally:
        for child in children:
            if child.poll() is None:
                child.terminate()


if __name__ == "__main__":
    main()
