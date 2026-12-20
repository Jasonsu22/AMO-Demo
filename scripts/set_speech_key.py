"""Save the 豆包语音 speech API key to .env (hidden prompt) and check it with a real call.

    .venv/bin/python scripts/set_speech_key.py               # paste at a hidden prompt
    .venv/bin/python scripts/set_speech_key.py --clipboard   # or copy the key first"""
import getpass
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAME = "VOLC_SPEECH_API_KEY"


def save(env: Path, key: str) -> None:
    """Replace the value in place, leaving every other line alone; owner-only permissions."""
    text = env.read_text(encoding="utf-8") if env.exists() else ""
    line = f"{NAME}={key}"
    text, n = re.subn(rf"^{NAME}=.*$", lambda _: line, text, flags=re.M)
    if not n:
        text = text.rstrip("\n") + f"\n{line}\n"
    fd, tmp = tempfile.mkstemp(dir=env.parent, prefix=".env.")  # created with mode 600
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, env)


def main() -> int:
    if "--clipboard" in sys.argv[1:]:
        key = subprocess.run(["pbpaste"], capture_output=True, text=True).stdout
    else:
        print("粘贴豆包语音 API Key，然后按回车（输入不会显示）")
        key = getpass.getpass("Paste the speech API key, then press Enter (nothing will show): ")
    key = key.strip().strip("'\"")
    if not key or re.search(r"\s", key):
        print("✗ That is not a key (empty, or it contains spaces). Copy the key and try again; .env is unchanged.")
        return 1
    os.environ[NAME] = key  # config reads the environment first, so this checks the new key
    sys.path.insert(0, str(ROOT))
    from amo import live
    from amo.audio import read_wav
    from amo.providers.volc import VolcASR

    if problem := live.problem():
        print("✗", problem, "\n  .env is unchanged.")
        return 1
    print("Checking it with Doubao…")
    try:
        heard = VolcASR().transcribe(read_wav(ROOT / "bench" / "audio" / "zh1.wav")[0]).text
    except Exception as e:
        if "Invalid X-Api-Key" in str(e):
            print("✗ Doubao rejected this key; .env is unchanged.")
            return 1
        save(ROOT / ".env", key)
        print("✓ Saved, but the test call failed for another reason:", str(e)[:200])
        return 0
    save(ROOT / ".env", key)
    print("✓ Saved and working. Doubao heard:", heard)
    return 0


if __name__ == "__main__":
    sys.exit(main())
