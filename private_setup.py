"""Store a new key locally only when the user runs Start.cmd live."""
from getpass import getpass, GetPassWarning
import re
import sys
import warnings

from providers import ROOT, config

def setup():
    if config().get("GEMINI_API_KEY"):
        return
    if not sys.stdin.isatty():
        raise SystemExit("Run in a private terminal.")
    warnings.simplefilter("error", GetPassWarning)
    try:
        key = getpass("Paste a NEW free-tier Gemini key here (hidden), then press Enter: ").strip()
    except (EOFError, GetPassWarning, KeyboardInterrupt):
        raise SystemExit("Setup stopped. No key saved.") from None
    if not re.fullmatch(r"[a-zA-Z0-9_.-]{20,256}", key):
        raise SystemExit("No valid key entered. Setup stopped.")
    env = ROOT / ".env"
    source = env if env.exists() else ROOT / ".env.example"
    lines = source.read_text(encoding="utf-8-sig").splitlines()
    lines = [line for line in lines if line.partition("=")[0].strip() != "GEMINI_API_KEY"]
    env.write_text("\n".join(["GEMINI_API_KEY=" + key, *lines]) + "\n", encoding="utf-8")
    print("Saved locally in .env. Starting the live evaluation.")

if __name__ == "__main__":
    setup()
