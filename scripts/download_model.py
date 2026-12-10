"""Download the released model artifact and verify it against models/model_card.json.

The model card (committed to Git) pins the SHA-256 of the artifact, so a tampered or
corrupted download is rejected. Standard library only (usable inside Docker builds).

Usage: python scripts/download_model.py [--tag v1.0.0]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / "models"
REPOSITORY = "shinx719/phishguard-ai"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    card = json.loads((MODELS / "model_card.json").read_text(encoding="utf-8"))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", default=f"v{card['model_version']}")
    args = parser.parse_args()

    target = MODELS / card["artifact"]
    if target.exists() and sha256(target) == card["artifact_sha256"]:
        print(f"[skip] {target.name} already present and verified")
        return 0
    url = f"https://github.com/{REPOSITORY}/releases/download/{args.tag}/{card['artifact']}"
    print(f"[get ] {url}")
    tmp = target.with_suffix(".part")
    request = urllib.request.Request(url, headers={"User-Agent": "phishguard-ai-model-downloader"})
    with urllib.request.urlopen(request, timeout=120) as response, tmp.open("wb") as fh:
        while chunk := response.read(1 << 20):
            fh.write(chunk)
    if sha256(tmp) != card["artifact_sha256"]:
        tmp.unlink()
        print("[fail] SHA-256 mismatch: artifact rejected", file=sys.stderr)
        return 1
    tmp.replace(target)
    print(f"[ ok ] {target.name} verified")
    return 0


if __name__ == "__main__":
    sys.exit(main())
