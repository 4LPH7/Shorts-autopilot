"""Install a newer MoneyPrinterTurbo next to the one in use, test it, and only then switch to it.

The app's Setup tab calls these in the background; the live MPT folder is never changed. From a terminal:
    python mpt_update.py latest                      the newest release tag
    python mpt_update.py install <current dir> [tag] clone, install and copy config.toml into <parent>/MPT-<tag>
    python mpt_update.py test <dir>                  run the full check (daily_shorts --doctor) against <dir>
Switching is env.bat's MPT_DIR (the Setup tab's Save does it), so switching back is one click too.
"""
import json
import os
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = "https://github.com/harry0703/MoneyPrinterTurbo.git"
LATEST_API = "https://api.github.com/repos/harry0703/MoneyPrinterTurbo/releases/latest"
EXTRAS = ["customtkinter==5.2.2", "anthropic>=2.4,<3"]   # what install.bat adds on top of MPT's own packages
NO_WINDOW = 0x08000000 if os.name == "nt" else 0


def run(cmd, cwd=None, env=None, timeout=1800):
    r = subprocess.run([str(c) for c in cmd], cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout,
                       stdin=subprocess.DEVNULL, creationflags=NO_WINDOW, encoding="utf-8", errors="replace")
    if r.returncode:
        raise RuntimeError(f"{Path(str(cmd[0])).name} {cmd[1]} failed: {((r.stderr or '') + (r.stdout or ''))[-500:]}")
    return r.stdout


def uv():
    found = shutil.which("uv") or Path.home() / ".local" / "bin" / "uv.exe"
    if not Path(found).exists():
        raise RuntimeError("uv is missing: run install.bat once")
    return found


def python_of(mpt):
    return Path(mpt) / ".venv" / "Scripts" / "python.exe"


def installed_version(mpt):
    try:
        return run(["git", "-C", mpt, "describe", "--tags"], timeout=30).strip()
    except Exception:
        return "unknown"


def latest_version():
    req = urllib.request.Request(LATEST_API, headers={"Accept": "application/vnd.github+json", "User-Agent": "shorts-autopilot"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["tag_name"]


def target_dir(current, tag):
    """Where a new version goes: next to the current folder, never inside it."""
    return Path(current).parent / f"MPT-{tag}"


def install(current, tag, log=print):
    """Clone tag beside current, install its packages and copy config.toml (keys and settings). Returns the folder.
    A folder that is already there is reused, so a failed install can simply be run again."""
    current, new = Path(current), target_dir(current, tag)
    if not (new / "app" / "services" / "material.py").exists():
        if new.exists():
            raise RuntimeError(f"{new} exists but is not MoneyPrinterTurbo; move it away first")
        log(f"Downloading MoneyPrinterTurbo {tag} into {new} ...")
        run(["git", "clone", "--depth", "1", "--branch", tag, REPO, new])
    env = {**os.environ, "UV_HTTP_TIMEOUT": "600"}
    log("Installing its packages (several minutes the first time) ...")
    run([uv(), "sync", "--frozen", "--directory", new], env=env)
    run([uv(), "pip", "install", "--python", python_of(new), *EXTRAS], env=env)
    if (current / "config.toml").exists():
        shutil.copyfile(current / "config.toml", new / "config.toml")
        log("Copied config.toml (keys and settings) from the current folder.")
    return new


def parse_doctor(text):
    for ln in text.splitlines():
        if ln.startswith("DOCTOR_JSON:"):
            return json.loads(ln[len("DOCTOR_JSON:"):])
    return None


def test(mpt):
    """The full check run against mpt. Returns (ok, report): ok when MPT loads and the script writer answers."""
    mpt = Path(mpt)
    env = {**os.environ, "MPT_DIR": str(mpt), "PYTHONPATH": str(mpt), "PYTHONIOENCODING": "utf-8"}
    r = subprocess.run([str(python_of(mpt)), str(HERE / "daily_shorts.py"), "--doctor"], cwd=mpt, env=env,
                       capture_output=True, text=True, timeout=300, stdin=subprocess.DEVNULL,
                       creationflags=NO_WINDOW, encoding="utf-8", errors="replace")
    report = parse_doctor(r.stdout or "")
    if report is None:
        return False, {"error": ((r.stderr or "") + (r.stdout or ""))[-600:] or f"exit {r.returncode}"}
    return all((report.get(k) or {}).get("ok") for k in ("mpt", "llm")), report


def self_test():
    assert target_dir(r"D:\MPT", "v1.3.13") == Path(r"D:\MPT-v1.3.13")
    assert parse_doctor('log\nDOCTOR_JSON:{"mpt": {"ok": true}}\n') == {"mpt": {"ok": True}}
    assert parse_doctor("nothing") is None
    print("mpt_update self-test passed")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["latest"]:
        print(latest_version())
    elif a[:1] == ["install"] and len(a) >= 2:
        print(install(a[1], a[2] if len(a) > 2 else latest_version()))
    elif a[:1] == ["test"] and len(a) == 2:
        ok, rep = test(a[1])
        print("OK" if ok else "FAILED", json.dumps(rep)[:2000])
        sys.exit(0 if ok else 1)
    else:
        self_test()
