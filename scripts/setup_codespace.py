"""Put Amo online in a private GitHub Codespace, with the keys from your .env.

    .venv/bin/python scripts/setup_codespace.py

Needs the GitHub CLI (gh), signed in. It saves the API keys as encrypted Codespaces secrets of this
repository, makes a password for the page (kept in .env as AMO_PASSWORD), creates the codespace and
prints its address. Safe to run again: it updates the keys and reuses the codespace."""
import json
import secrets
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

from dotenv import dotenv_values

ENV = Path(__file__).resolve().parent.parent / ".env"
KEYS = ("DASHSCOPE_API_KEY", "VOLC_SPEECH_API_KEY", "ARK_API_KEY")
BRANCH, NAME, PORT = "online", "AMO", 8765


def gh(*args: str, text: str | None = None, show: bool = False) -> str:
    r = subprocess.run(["gh", *args], input=text, text=True, stdout=None if show else subprocess.PIPE)
    if r.returncode:
        sys.exit(f"✗ gh {args[0]} {args[1]} did not work (see the message above).")
    return (r.stdout or "").strip()


def wait_until_running(name: str, minutes: float = 10) -> bool:
    """Ask from inside. The first tries fail while the codespace is still being built."""
    end = time.monotonic() + minutes * 60
    while time.monotonic() < end:
        try:
            r = subprocess.run(["gh", "codespace", "ssh", "-c", name, "--", f"curl -fs http://127.0.0.1:{PORT}/healthz"],
                               capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
            if r.stdout.strip().endswith("ok"):
                return True
        except subprocess.TimeoutExpired:
            pass
        time.sleep(5)
    return False


def main() -> None:
    values = dotenv_values(ENV)
    found = [k for k in KEYS if values.get(k)]
    if not found:
        sys.exit("✗ No API keys in .env")
    status = subprocess.run(["gh", "auth", "status", "--active"], capture_output=True, text=True)
    if "'codespace'" not in status.stdout + status.stderr:
        print("GitHub asks you to allow this computer to manage codespaces:")
        subprocess.run(["gh", "auth", "refresh", "-h", "github.com", "-s", "codespace"], check=True)
    repo = gh("repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner")

    password = values.get("AMO_PASSWORD")
    if not password:
        password = secrets.token_urlsafe(12)
        with ENV.open("a") as f:
            f.write(f"\n# Password of the online copy (scripts/setup_codespace.py)\nAMO_PASSWORD={password}\n")
    for name, value in [(k, values[k]) for k in found] + [("AMO_PASSWORD", password)]:
        gh("secret", "set", name, "--app", "codespaces", "--repo", repo, text=value)  # through stdin, never on a command line
        print("✓ saved", name)

    mine = [c for c in json.loads(gh("codespace", "list", "--repo", repo, "--json", "name,displayName")) if c["displayName"] == NAME]
    if mine:
        name = mine[0]["name"]
        print("✓ using the codespace you already have. New keys count after it stops and starts again.")
    else:
        print("Creating the codespace; this takes a few minutes ...", flush=True)
        name = gh("codespace", "create", "--repo", repo, "--branch", BRANCH, "--display-name", NAME, "--machine", "basicLinux32gb",
                  "--location", "SouthEastAsia", "--idle-timeout", "60m", "--default-permissions").splitlines()[-1]
    if not wait_until_running(name):
        sys.exit("✗ Amo is not answering yet. Open the codespace at https://github.com/codespaces and look at ~/amo.log")
    address = f"https://{name}-{PORT}.app.github.dev"
    print(f"\n✓ Ready\n  Address:   {address}\n  Password:  {password}   (also in .env)\n  Wake it:   https://github.com/codespaces")
    webbrowser.open(address)


if __name__ == "__main__":
    main()
