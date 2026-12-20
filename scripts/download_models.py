"""Download the models the demo needs, so the first call does not have to wait for them.

    .venv/bin/python scripts/download_models.py                  # everything, about 9 GB
    .venv/bin/python scripts/download_models.py --online-only    # only turn detection, about 10 MB

Files go to the Hugging Face cache (~/.cache/huggingface). Safe to stop and run again."""
import platform
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from huggingface_hub import hf_hub_download, snapshot_download  # noqa: E402

from amo.config import SETTINGS  # noqa: E402

SMALL = [("onnx-community/silero-vad", "onnx/model.onnx"), ("pipecat-ai/smart-turn-v3", "smart-turn-v3.2-cpu.onnx")]


def main() -> None:
    for repo, name in SMALL:
        print("turn detection ", repo, flush=True)
        hf_hub_download(repo, name)
    if "--online-only" in sys.argv[1:]:
        print("✓ Done. The online engines are ready; the local one was skipped.")
        return
    if (platform.system(), platform.machine()) != ("Darwin", "arm64"):
        print("✓ Done. Local models need a Mac with Apple silicon, so they were skipped.")
        return
    m = SETTINGS.local
    for what, repo in (("hearing        ", m.asr), ("thinking       ", m.llm), ("voice          ", m.tts), ("meditation voice", m.tts_med)):
        print(what, repo, flush=True)
        if not Path(repo).expanduser().exists():
            snapshot_download(repo)
    print("✓ All models are ready. From now on the local engine works offline.")


if __name__ == "__main__":
    main()
