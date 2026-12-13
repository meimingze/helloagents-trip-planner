"""关闭当前项目的 Windows 前后端服务。"""

import argparse
import json
import os
import re
import subprocess
import sys
import time

if __name__ == "__main__":
    sys.dont_write_bytecode = True

from start import BACKEND, ROOT, VITE


SERVICES = {8000: ("backend", "后端"), 5173: ("frontend", "前端")}
SNAPSHOT_SCRIPT = """
$listeners = @(Get-NetTCPConnection -State Listen -LocalPort 8000,5173 -ErrorAction SilentlyContinue |
    Select-Object LocalPort, OwningProcess)
$processes = @(Get-CimInstance Win32_Process -ErrorAction Stop | ForEach-Object {
    @{
        pid = [int]$_.ProcessId
        parent = [int]$_.ParentProcessId
        name = $_.Name
        command = $_.CommandLine
        created = if ($_.CreationDate) { $_.CreationDate.ToFileTimeUtc().ToString() } else { $null }
    }
})
@{listeners = $listeners; processes = $processes} | ConvertTo-Json -Compress -Depth 4
"""
STOP_SCRIPT = """
$target = Get-CimInstance Win32_Process -Filter ('ProcessId = ' + $env:TRIP_STOP_PID) -ErrorAction Stop
if ($target -and $target.CreationDate.ToFileTimeUtc().ToString() -eq $env:TRIP_STOP_CREATED) {
    & taskkill.exe /PID $env:TRIP_STOP_PID /T /F
    exit $LASTEXITCODE
}
"""


def powershell(script, *, env=None):
    return subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
         "[Console]::OutputEncoding = [Text.UTF8Encoding]::new(); " + script],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        env=env, timeout=20, check=False,
    )


def snapshot():
    result = powershell(SNAPSHOT_SCRIPT)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "无法读取 Windows 进程信息")
    data = json.loads(result.stdout)
    return data["listeners"], {process["pid"]: process for process in data["processes"]}


def has_argument(process, argument):
    command = (process["command"] or "").replace('"', '').casefold()
    return re.search(rf"(?:^|\s){re.escape(str(argument).casefold())}(?=\s|$)", command) is not None


def ancestry(pid, processes):
    process = processes.get(pid)
    while process and process["created"]:
        yield process
        parent = processes.get(process["parent"])
        if not parent or not parent["created"] or int(parent["created"]) >= int(process["created"]):
            return
        process = parent


def recorded_backend(pid, processes):
    marker = BACKEND / "data" / "backend-8000.pid"
    try:
        with marker.open(encoding="ascii") as file:
            worker_pid, parent_pid = map(int, file.read().split())
            written = os.fstat(file.fileno()).st_mtime
    except (OSError, ValueError):
        return None
    worker = processes.get(worker_pid)
    if pid not in (worker_pid, parent_pid) or not worker or not worker["created"]:
        return None
    created = int(worker["created"]) / 10_000_000 - 11_644_473_600
    if worker["parent"] != parent_pid or created > written or not worker["name"].lower().startswith("python"):
        return None
    if pid == worker_pid:
        return worker
    parent = processes.get(parent_pid)
    if parent is None:
        # Uvicorn 的重载进程退出后，子进程可能仍持有监听套接字。
        return worker
    if (parent["created"] and int(parent["created"]) < int(worker["created"])
            and parent["name"].lower().startswith("python")):
        return parent
    return None


def project_target(port, pid, processes):
    service, _ = SERVICES[port]
    chain = list(ancestry(pid, processes))
    launcher = next(
        (process for process in chain if has_argument(process, ROOT / "start.py")
         and has_argument(process, f"--service {service}")),
        None,
    )
    if launcher:
        return launcher
    if service == "frontend":
        return next((process for process in chain if has_argument(process, VITE)), None)
    return recorded_backend(pid, processes)


def stop_services(check_only):
    listeners, processes = snapshot()
    targets = {}
    for port, (_, label) in SERVICES.items():
        pids = {row["OwningProcess"] for row in listeners if row["LocalPort"] == port}
        if not pids:
            print(f"{label}端口 {port} 未被占用。")
        for pid in sorted(pids):
            target = project_target(port, pid, processes)
            if target:
                print(f"{label}端口 {port} 属于当前项目（监听 PID {pid}）。")
                targets[target["pid"]] = target
            else:
                print(f"{label}端口 {port} 由 PID {pid} 占用，无法确认为当前项目。")
    if check_only:
        return 0

    for target in targets.values():
        result = powershell(STOP_SCRIPT, env={
            **os.environ, "TRIP_STOP_PID": str(target["pid"]), "TRIP_STOP_CREATED": target["created"],
        })
        if result.returncode:
            print(f"关闭 PID {target['pid']} 失败，请检查进程权限。", file=sys.stderr)

    if not listeners:
        return 0
    if targets:
        time.sleep(0.5)
    remaining, _ = snapshot()
    if remaining:
        ports = "、".join(str(port) for port in sorted({row["LocalPort"] for row in remaining}))
        print(f"仍有端口被占用：{ports}。请在原服务终端按 Ctrl+C，或检查对应进程。", file=sys.stderr)
        return 1
    ports = " 和 ".join(str(port) for port in SERVICES)
    print(f"服务已关闭，{ports} 端口均已释放。")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="只检查端口和进程归属")
    args = parser.parse_args()
    if os.name != "nt":
        print("此关闭脚本用于 Windows。", file=sys.stderr)
        return 1
    try:
        return stop_services(args.check)
    except (RuntimeError, OSError, ValueError, subprocess.TimeoutExpired) as error:
        print(f"关闭检查失败：{error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
