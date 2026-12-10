"""Download raw datasets listed in ml/configs/datasets.json and verify checksums.

Usage: uv run python scripts/download_data.py [--force]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "ml" / "configs" / "datasets.json"
RAW_DIR = ROOT / "data" / "raw"
# Some providers (Mendeley Data) reject the default python-requests User-Agent.
HEADERS = {"User-Agent": "phishguard-ai-data-downloader/1.0"}


def file_digest(path: Path, algorithm: str) -> str:
    digest = hashlib.new(algorithm)
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify(path: Path, source: dict) -> bool:
    for algorithm in ("sha256", "md5"):
        if algorithm in source:
            return file_digest(path, algorithm) == source[algorithm]
    raise ValueError(f"No checksum in manifest for {source['name']}")


def download(source: dict, force: bool) -> None:
    target = RAW_DIR / source["file"]
    if target.exists() and not force and verify(target, source):
        print(f"[skip] {source['file']} already present and verified")
        return
    print(f"[get ] {source['file']} <- {source['url']}")
    tmp = target.with_suffix(target.suffix + ".part")
    with requests.get(source["url"], stream=True, timeout=120, headers=HEADERS) as response:
        response.raise_for_status()
        with tmp.open("wb") as fh:
            for chunk in response.iter_content(chunk_size=1 << 20):
                fh.write(chunk)
    if not verify(tmp, source):
        tmp.unlink()
        raise RuntimeError(f"Checksum mismatch for {source['file']}")
    tmp.replace(target)
    print(f"[ ok ] {source['file']} verified")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="re-download even if present")
    args = parser.parse_args()
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    for source in manifest["sources"]:
        download(source, args.force)
    return 0


if __name__ == "__main__":
    sys.exit(main())
