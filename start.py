"""快速啟動：缺什麼先安裝，啟動後端與前端，開瀏覽器；Ctrl+C 結束。

只用標準庫。Windows 直接雙擊 start.bat；其他系統執行 `python start.py`。
"""

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
MIN_PYTHON = (3, 11)
# 與 frontend/vite.config.ts 的代理設定一致。
BACKEND_PORT = 8000
FRONTEND_PORT = 5173
HEALTH_URL = f"http://127.0.0.1:{BACKEND_PORT}/api/health"
PAGE_URL = f"http://localhost:{FRONTEND_PORT}/"
_START_TIMEOUT_S = 90.0


def say(message: str) -> None:
    print(f"[啟動] {message}", flush=True)


def venv_python() -> Path:
    folder = ("Scripts", "python.exe") if os.name == "nt" else ("bin", "python")
    return BACKEND.joinpath(".venv", *folder)


def backend_command() -> list[str]:
    return [str(venv_python()), "-m", "uvicorn", "app.main:app", "--port", str(BACKEND_PORT)]


def frontend_command(node: str) -> list[str]:
    # 直接跑 Vite，不經過 npm，結束時才關得乾淨。
    return [node, "node_modules/vite/bin/vite.js"]


def missing_packages(frontend: Path) -> list[str]:
    manifest = json.loads((frontend / "package.json").read_text(encoding="utf-8"))
    wanted = [*manifest.get("dependencies", {}), *manifest.get("devDependencies", {})]
    return [
        name
        for name in wanted
        if not (frontend / "node_modules" / name / "package.json").is_file()
    ]


def port_in_use(port: int) -> bool:
    """Whether something listens on this machine, over IPv4 or IPv6."""
    for family, host in ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")):
        try:
            with socket.socket(family) as probe:
                probe.settimeout(0.5)
                if probe.connect_ex((host, port)) == 0:
                    return True
        except OSError:
            continue
    return False


def wait_for(url: str, process, timeout_s: float) -> bool:
    """True once url answers; False if the server stops or takes too long."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    deadline = time.monotonic() + timeout_s
    while process.poll() is None:
        try:
            with opener.open(url, timeout=1):
                return True
        except urllib.error.HTTPError:
            return True
        except OSError:
            pass
        if time.monotonic() >= deadline:
            break
        time.sleep(0.2)
    return False


def install_backend() -> None:
    if not venv_python().is_file():
        say("建立後端虛擬環境 backend/.venv")
        subprocess.run([sys.executable, "-m", "venv", ".venv"], cwd=BACKEND, check=True)
    check = [str(venv_python()), "-c", "import fastapi, pydantic, uvicorn"]
    if subprocess.run(check, cwd=BACKEND, capture_output=True).returncode != 0:
        say("安裝後端套件（第一次需要網路）")
        pip = [str(venv_python()), "-m", "pip", "install", "-r", "requirements.txt"]
        subprocess.run(pip, cwd=BACKEND, check=True)


def install_frontend(npm: str) -> None:
    missing = missing_packages(FRONTEND)
    if missing:
        say(f"安裝前端套件（缺 {len(missing)} 個，第一次需要網路）")
        subprocess.run([npm, "install"], cwd=FRONTEND, check=True)


def watch(processes: list) -> int:
    """Until one of the servers stops by itself."""
    while all(process.poll() is None for process in processes):
        time.sleep(0.5)
    say("有一個伺服器停止了，結束另一個。錯誤訊息在上面。")
    return 1


def stop(processes: list) -> None:
    for process in processes:
        if process.poll() is None:
            process.terminate()
    for process in processes:
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="啟動 racebuilder")
    parser.add_argument("--no-browser", action="store_true", help="不自動開瀏覽器")
    options = parser.parse_args(argv)

    if sys.version_info < MIN_PYTHON:
        say("需要 Python 3.11 以上。")
        return 1
    busy = [port for port in (BACKEND_PORT, FRONTEND_PORT) if port_in_use(port)]
    if busy:
        ports = "、".join(str(port) for port in busy)
        say(f"連接埠 {ports} 已被占用。遊戲可能已經在執行：{PAGE_URL}")
        say("要重新啟動，請先關掉原本的視窗。")
        return 1
    node, npm = shutil.which("node"), shutil.which("npm")
    if not node or not npm:
        say("找不到 Node.js，請先安裝：https://nodejs.org/")
        return 1

    processes: list = []
    try:
        install_backend()
        install_frontend(npm)

        say("啟動後端與前端")
        backend = subprocess.Popen(backend_command(), cwd=BACKEND)
        processes.append(backend)
        page = subprocess.Popen(frontend_command(node), cwd=FRONTEND)
        processes.append(page)
        if not (
            wait_for(HEALTH_URL, backend, _START_TIMEOUT_S)
            and wait_for(PAGE_URL, page, _START_TIMEOUT_S)
        ):
            say("伺服器沒有啟動成功，錯誤訊息在上面。")
            return 1

        say(f"遊戲在 {PAGE_URL}（按 Ctrl+C 或關掉視窗結束）")
        if not options.no_browser:
            webbrowser.open(PAGE_URL)
        return watch(processes)
    except subprocess.CalledProcessError as error:
        say(f"安裝失敗（結束碼 {error.returncode}），錯誤訊息在上面。")
        return 1
    except KeyboardInterrupt:
        say("結束")
        return 0
    finally:
        stop(processes)


if __name__ == "__main__":
    sys.exit(main())
