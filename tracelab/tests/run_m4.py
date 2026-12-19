"""M4 integrated check: temporary data and build, loopback only. Run with backend/.venv Python."""
import argparse
import hashlib
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.request import ProxyHandler, build_opener

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "tracelab/backend"
FRONTEND = ROOT / "知序"
TESTS = ROOT / "tracelab/tests"
PYTHON = sys.executable
NODE = shutil.which("node")
VITE = FRONTEND / "node_modules/vite/bin/vite.js"
OPENER = build_opener(ProxyHandler({}))


def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return str(sock.getsockname()[1])


@contextmanager
def serve(cmd, cwd, url):
    proc = subprocess.Popen(cmd, cwd=cwd, stdin=subprocess.DEVNULL)
    try:
        for _ in range(100):
            if proc.poll() is not None:
                raise RuntimeError(f"Server exited: {proc.returncode}")
            try:
                with OPENER.open(url, timeout=2):
                    break
            except OSError:
                time.sleep(.15)
        else:
            raise RuntimeError(f"Server timed out: {url}")
        yield
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=10)


def run(*args, cwd=BACKEND):
    subprocess.run(args, cwd=cwd, timeout=180, check=True)


def check_offline_version(dist):
    header, worker = (dist / "capture-sw.js").read_bytes().split(b"\n", 1)
    match = re.fullmatch(rb"const VERSION = '([0-9a-f]+)', FILES = (.+);", header)
    assert match, header
    digest = hashlib.sha256(worker + match[2])
    for name in ["index.html", "favicon.svg"]:
        digest.update((dist / name).read_bytes())
    assert digest.hexdigest()[:16] == match[1].decode(), "Offline version does not reflect the built shell"
    print("PASS offline cache version includes built index and icon content")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--fixes-only", action="store_true", help="Only exercise M4 bug fixes")
    mode.add_argument("--full", action="store_true", help="Include M1-M3 regression")
    mode.add_argument("--m5-only", action="store_true", help="Only check the workbench and reports")
    parser.add_argument("--with-m5", action="store_true", help="Run M5 after the selected regression")
    args = parser.parse_args()
    if args.with_m5 and args.fixes_only:
        parser.error("--fixes-only cannot be combined with --with-m5")
    check_m5 = args.m5_only or args.with_m5
    api_port, ui_port = port(), port()
    api = "http://127.0.0.1:" + api_port
    site = "http://127.0.0.1:" + ui_port
    with tempfile.TemporaryDirectory(prefix="tracelab-m4-") as tmp:
        base = Path(tmp)
        for name in ["TRACELAB_DATABASE_URL", "TRACELAB_DB_PATH", "TEST_IMAGE", "TRACELAB_DRY_RUN"]:
            os.environ.pop(name, None)
        os.environ.update(
            TRACELAB_VISION_MODE="off", TRACELAB_VISION_AUTO="0", TRACELAB_ASR_ENABLED="0",
            TRACELAB_DATA_DIR=str(base / "data"), TRACELAB_CORS_ORIGINS=site,
            TRACELAB_SERVER_URL=api, VITE_TRACELAB_API_BASE=api, ZHIXU_URL=site,
            TRACELAB_SCREENSHOTS=str(base / "screenshots"), TRACELAB_PYTHON=PYTHON,
            JUPYTER_RUNTIME_DIR=str(base / "jupyter"), IPYTHONDIR=str(base / "ipython"),
            PYTHONUTF8="1", NO_PROXY="127.0.0.1,localhost"
        )
        dist = base / "dist"
        run(NODE, VITE, "build", "--outDir", dist, "--logLevel", "error", cwd=FRONTEND)
        check_offline_version(dist)
        api_cmd = [PYTHON, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1",
                   "--port", api_port, "--log-level", "warning"]
        ui_cmd = [NODE, VITE, "preview", "--host", "127.0.0.1", "--port", ui_port,
                  "--outDir", dist, "--strictPort"]
        if check_m5:
            with serve(api_cmd, BACKEND, api + "/api/v1/health"):
                run(PYTHON, "tests/verify_m5.py")
        with serve(ui_cmd, FRONTEND, site):
            with serve(api_cmd, BACKEND, api + "/api/v1/health"):
                if check_m5:
                    run(PYTHON, "tests/verify_m5.py", "--after-restart")
                if args.m5_only:
                    run(NODE, "ui_m5.cjs", cwd=TESTS)
                    return
                run(PYTHON, "tests/verify_m4.py", "--fixes-only")
                run(NODE, "ui_m4.cjs", "--fixes-only", cwd=TESTS)
                if args.fixes_only:
                    return
                run(PYTHON, "tests/verify_m4.py")
                run(NODE, "ui_m4.cjs", cwd=TESTS)
                if args.full:
                    run(PYTHON, "tests/smoke_m1.py", "--base-url", api)
                    run(PYTHON, "../sdk/tests/verify_m2.py")
                    run(PYTHON, "../sdk/tests/verify_jupyter.py", "--base-url", api)
                    output = subprocess.check_output([NODE, "ui_flow.cjs"], cwd=TESTS,
                                                     timeout=150, encoding="utf-8")
                    print(output)
                    project_id = next(line.split("=", 1)[1] for line in output.splitlines()
                                      if line.startswith("PROJECT_ID="))
                    run(PYTHON, "tests/verify_isolation.py", "--base-url", api, "--project-id", project_id)
            with serve(api_cmd, BACKEND, api + "/api/v1/health"):
                run(PYTHON, "tests/verify_m4.py", "--after-restart")
                if args.with_m5:
                    run(NODE, "ui_m5.cjs", cwd=TESTS)


if __name__ == "__main__":
    main()
