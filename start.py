"""Windows 一键启动：python start.py；仅检查环境：python start.py --check。"""

import argparse
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time
from urllib.request import ProxyHandler, build_opener
import webbrowser


ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
PYTHON = BACKEND / "venv" / "Scripts" / "python.exe"
VITE = FRONTEND / "node_modules" / "vite" / "bin" / "vite.js"
URL = "http://127.0.0.1:5173"


def port_in_use(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.3):
            return True
    except OSError:
        return False


def check_environment():
    if os.name != "nt":
        raise RuntimeError("此启动脚本用于 Windows。")
    if not PYTHON.is_file():
        raise RuntimeError("未找到 backend/venv，请先创建虚拟环境并安装后端依赖。")
    if not shutil.which("node"):
        raise RuntimeError("未找到 Node.js，请安装后重新打开终端。")
    if not VITE.is_file():
        raise RuntimeError("前端依赖未安装，请进入 frontend 执行 npm install。")
    for directory in (BACKEND, FRONTEND):
        env_file = directory / ".env"
        if not env_file.exists():
            shutil.copyfile(directory / ".env.example", env_file)
            raise RuntimeError(f"已创建 {env_file}，请填写 API 配置后再启动。")

    # 使用项目虚拟环境检查配置，不读取或打印 API 密钥。
    result = subprocess.run(
        [str(PYTHON), "-c", 'import uvicorn; from app.config import get_settings; '
         'assert get_settings().port == 8000, "Please set PORT=8000 in backend/.env"'],
        cwd=BACKEND, check=False,
    )
    if result.returncode:
        raise RuntimeError("后端依赖或配置检查失败，请查看上方报错。")


def run_service(service):
    if service == "backend":
        env = os.environ.copy()
        env["PATH"] = os.pathsep.join([
            str(PYTHON.parent), str(Path.home() / ".local" / "bin"), env.get("PATH", "")
        ])
        command, directory = [str(PYTHON), "run.py"], BACKEND
    else:
        env = None
        command = [shutil.which("node") or "node", str(VITE),
                   "--host", "127.0.0.1", "--port", "5173", "--strictPort"]
        directory = FRONTEND
    try:
        returncode = subprocess.call(command, cwd=directory, env=env)
    except KeyboardInterrupt:
        return 130
    if returncode:
        print(f"{service} 启动失败，请查看上方报错。", flush=True)
        input("按回车关闭窗口...")
    return returncode


def launch():
    for port in (8000, 5173):
        if port_in_use(port):
            raise RuntimeError(f"端口 {port} 已被占用，请先关闭原来的服务窗口，再重新启动。")
    processes = []
    try:
        for service in ("backend", "frontend"):
            processes.append(subprocess.Popen(
                [sys.executable, str(ROOT / "start.py"), "--service", service],
                cwd=ROOT, creationflags=subprocess.CREATE_NEW_CONSOLE,
            ))
        print("正在启动前后端，请保留新打开的两个服务窗口...", flush=True)
        opener = build_opener(ProxyHandler({}))
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            if any(process.poll() is not None for process in processes):
                raise RuntimeError("有服务提前退出，请查看对应窗口的报错。")
            if port_in_use(8000) and port_in_use(5173):
                try:
                    with opener.open("http://127.0.0.1:8000/health", timeout=2) as response:
                        health = json.load(response)
                    with opener.open(URL, timeout=2) as response:
                        ready = response.status == 200
                    if health.get("status") == "healthy" and ready:
                        print(f"启动成功：{URL}", flush=True)
                        if not webbrowser.open(URL):
                            print("浏览器未能自动打开，请手动访问上面的地址。")
                        print("停止服务：在两个服务窗口分别按 Ctrl+C，然后关闭窗口。")
                        return
                except (OSError, ValueError):
                    pass
            time.sleep(0.5)
        raise RuntimeError("60 秒内服务未就绪，请查看前后端窗口的报错。")
    except (Exception, KeyboardInterrupt):
        # 保留服务窗口，方便查看报错，不结束用户已有的进程。
        print("服务窗口已保留；重新启动前，请先在这些窗口按 Ctrl+C 停止服务。")
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="仅检查环境，不启动服务")
    parser.add_argument("--service", choices=("backend", "frontend"), help=argparse.SUPPRESS)
    args = parser.parse_args()
    try:
        if args.service:
            
            return run_service(args.service)
        check_environment()
        if args.check:
            print("检查通过：虚拟环境、后端配置、Node.js 和前端依赖均可用。")
        else:
            launch()
        return 0
    except KeyboardInterrupt:
        print("启动已取消。")
        return 130
    except Exception as error:
        print(f"启动失败：{error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
