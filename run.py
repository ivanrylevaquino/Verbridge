#!/usr/bin/env python3
"""
Verbridge launcher for Linux.

Run from any directory with:
    python run.py

The first launch creates .venv and installs requirements. Later launches reuse
the environment and only reinstall dependencies when requirements.txt changes.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent
VENV_DIR = PROJECT_DIR / ".venv"
REQUIREMENTS = PROJECT_DIR / "requirements.txt"
HASH_FILE = VENV_DIR / ".requirements.sha256"


def fail(message: str, exit_code: int = 1) -> None:
    print(f"Verbridge: {message}", file=sys.stderr)
    raise SystemExit(exit_code)


def requirements_hash() -> str:
    import hashlib
    return hashlib.sha256(REQUIREMENTS.read_bytes()).hexdigest()


def venv_python() -> Path:
    if os.name == "nt":
        return VENV_DIR / "Scripts" / "python.exe"
    return VENV_DIR / "bin" / "python"


def install_desktop_launcher() -> None:
    """Create a menu entry for Cinnamon and other Linux desktop environments."""
    applications_dir = Path.home() / ".local" / "share" / "applications"
    applications_dir.mkdir(parents=True, exist_ok=True)

    launcher_path = Path(__file__).resolve()
    quoted_script = '"' + str(launcher_path).replace("\\", "\\\\").replace('"', '\\"') + '"'
    desktop_contents = f"""[Desktop Entry]
Version=1.0
Type=Application
Name=Verbridge
Comment=Open the Verbridge language utility
Exec=/usr/bin/env python3 {quoted_script}
Terminal=true
Categories=Education;Development;
"""
    desktop_file = applications_dir / "wordcups.desktop"
    desktop_file.write_text(desktop_contents, encoding="utf-8")
    desktop_file.chmod(0o755)
    print(f"Desktop launcher created: {desktop_file}")
    print("You can now search for Verbridge in your application menu.")


def prepare_environment() -> Path:
    if sys.version_info < (3, 10):
        fail("Python 3.10 or newer is required.")

    if not REQUIREMENTS.is_file():
        fail(f"Could not find {REQUIREMENTS.name} beside run.py.")

    if not VENV_DIR.exists():
        print("Creating the Verbridge virtual environment...")
        subprocess.check_call([sys.executable, "-m", "venv", str(VENV_DIR)])

    python = venv_python()
    if not python.is_file():
        fail(f"Virtual environment Python was not found at {python}.")

    current_hash = requirements_hash()
    saved_hash = HASH_FILE.read_text(encoding="utf-8").strip() if HASH_FILE.exists() else ""

    if current_hash != saved_hash:
        print("Installing or updating Verbridge dependencies...")
        subprocess.check_call(
            [str(python), "-m", "pip", "install", "--upgrade", "pip"],
            cwd=PROJECT_DIR,
        )
        subprocess.check_call(
            [str(python), "-m", "pip", "install", "-r", str(REQUIREMENTS)],
            cwd=PROJECT_DIR,
        )
        HASH_FILE.write_text(current_hash + "\n", encoding="utf-8")
    else:
        print("Verbridge dependencies are already up to date.")

    return python


def main() -> None:
    if "--install-desktop" in sys.argv[1:]:
        install_desktop_launcher()
        return

    python = prepare_environment()
    print("Starting Verbridge at http://localhost:8501")
    print("Press Ctrl+C in this terminal to stop the application.")

    command = [
        str(python),
        "-m",
        "streamlit",
        "run",
        str(PROJECT_DIR / "app.py"),
        "--server.address=localhost",
    ]
    os.chdir(PROJECT_DIR)
    os.execv(str(python), command)


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        fail(
            f"A setup command failed with exit code {error.returncode}. "
            "Check your internet connection and Python installation."
        )
