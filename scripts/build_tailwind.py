"""Offline Tailwind CSS v3.4.17 builder for Prometheus (STUDIO-01).

Downloads the official standalone Tailwind CLI binary into the OS temp cache
(never inside the repository) and compiles ui/tailwind.min.css from all
ui/**/*.html and ui/**/*.js sources.
"""

from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
TAILWIND_VERSION = "v3.4.17"
TAILWIND_URL = (
    f"https://github.com/tailwindlabs/tailwindcss/releases/download/"
    f"{TAILWIND_VERSION}/tailwindcss-windows-x64.exe"
)
CACHE_BIN = (
    Path(tempfile.gettempdir())
    / "studio01_build_tools"
    / f"tailwindcss-{TAILWIND_VERSION}-windows-x64.exe"
)
CONFIG_PATH = ROOT / "tailwind.config.js"
INPUT_CSS = ROOT / "ui" / "tailwind.input.css"
OUTPUT_CSS = ROOT / "ui" / "tailwind.min.css"


def ensure_tailwind_binary() -> Path:
    if CACHE_BIN.is_file() and CACHE_BIN.stat().st_size > 10_000_000:
        print(f"Using cached Tailwind CLI: {CACHE_BIN}")
        return CACHE_BIN
    CACHE_BIN.parent.mkdir(parents=True, exist_ok=True)
    print(f"Downloading Tailwind CLI {TAILWIND_VERSION} -> {CACHE_BIN} ...")
    with requests.get(TAILWIND_URL, stream=True, timeout=180) as resp:
        resp.raise_for_status()
        tmp_path = CACHE_BIN.with_suffix(".tmp")
        with tmp_path.open("wb") as fh:
            for chunk in resp.iter_content(chunk_size=1024 * 256):
                if chunk:
                    fh.write(chunk)
        tmp_path.replace(CACHE_BIN)
    print(f"Downloaded {CACHE_BIN.stat().st_size / (1024 * 1024):.1f} MB")
    return CACHE_BIN


def verify_output_css(css_path: Path) -> None:
    if not css_path.is_file():
        raise RuntimeError(f"Output CSS missing: {css_path}")
    raw = css_path.read_text(encoding="utf-8")
    size_kb = css_path.stat().st_size / 1024
    if size_kb < 10:
        raise RuntimeError(f"Output CSS suspiciously small: {size_kb:.1f} KB")
    cleaned = re.sub(r"/\*.*?\*/", "", raw, flags=re.S)
    if cleaned.count("{") != cleaned.count("}"):
        raise RuntimeError(f"Unbalanced braces in {css_path}")
    for token in (".bg-panel", ".text-accent", ".hidden", ".flex"):
        if token not in raw:
            raise RuntimeError(f"Expected Tailwind utility {token!r} missing from {css_path}")
    print(f"Verified {css_path.name}: {size_kb:.1f} KB, braces balanced, core utilities present.")


def main() -> int:
    cli = ensure_tailwind_binary()
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    cmd = [
        str(cli),
        "-c",
        str(CONFIG_PATH),
        "-i",
        str(INPUT_CSS),
        "-o",
        str(OUTPUT_CSS),
        "--minify",
    ]
    proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, creationflags=flags)
    if proc.returncode != 0:
        print(proc.stdout)
        print(proc.stderr, file=sys.stderr)
        return proc.returncode
    if proc.stderr.strip():
        print(proc.stderr.strip())
    verify_output_css(OUTPUT_CSS)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
