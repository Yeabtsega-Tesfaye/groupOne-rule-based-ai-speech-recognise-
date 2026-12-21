"""Download an offline English Vosk model into models/ (standard library only)."""

import argparse
import http.client
from pathlib import Path
import shutil
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile

MODELS_DIR = Path(__file__).resolve().parent.parent / "models"
BASE_URL = "https://alphacephei.com/kaldi/models/"
MODELS = {
    "small": ("vosk-model-small-en-us-0.15", 200 * 1024 * 1024),
    "lgraph": ("vosk-model-en-us-0.22-lgraph", 500 * 1024 * 1024),
}


def download_zip(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": "mr-white-downloader"})
    with urllib.request.urlopen(req, timeout=60) as resp, open(dest, "wb") as out:
        expected = resp.headers.get("Content-Length")
        written = 0
        while chunk := resp.read(65536):
            out.write(chunk)
            written += len(chunk)
    if expected is not None and written < int(expected):
        raise OSError(f"Truncated download: got {written} of {expected} bytes.")


def verify_and_extract(zip_path, target_dir):
    with zipfile.ZipFile(zip_path) as zf:
        if (bad := zf.testzip()) is not None:
            raise zipfile.BadZipFile(f"Corrupt zip entry: {bad}")
        with tempfile.TemporaryDirectory(dir=target_dir.parent) as tmp:
            tmp_path = Path(tmp).resolve()
            for info in zf.infolist():
                if not (tmp_path / info.filename).resolve().is_relative_to(tmp_path):
                    raise ValueError(f"Unsafe path in zip: {info.filename}")
            zf.extractall(tmp_path)
            candidates = [p.parent for p in tmp_path.rglob("am") if p.is_dir()]
            if not candidates:
                raise ValueError("Archive does not contain a Vosk model ('am/' missing).")
            model_root = min(candidates, key=lambda p: len(p.parts))
            if target_dir.exists():
                shutil.rmtree(target_dir)
            shutil.move(str(model_root), str(target_dir))


def fetch_model(choice, models_dir=MODELS_DIR, url_override=None):
    name, min_free = MODELS[choice]
    target_dir = Path(models_dir) / name
    if (target_dir / "am").is_dir():
        return target_dir

    target_dir.parent.mkdir(parents=True, exist_ok=True)
    free_bytes = shutil.disk_usage(target_dir.parent).free
    if free_bytes < min_free:
        raise RuntimeError(
            f"Not enough disk space in {target_dir.parent}: "
            f"{free_bytes // (1024 * 1024)} MB free, need {min_free // (1024 * 1024)} MB."
        )

    url = url_override or f"{BASE_URL}{name}.zip"
    zip_path = target_dir.parent / f".{name}.download.zip"
    last_err = None
    try:
        for attempt in (1, 2):
            try:
                download_zip(url, zip_path)
                verify_and_extract(zip_path, target_dir)
                return target_dir
            except (OSError, http.client.IncompleteRead, urllib.error.URLError, zipfile.BadZipFile, ValueError) as exc:
                last_err = exc
                zip_path.unlink(missing_ok=True)
                if attempt == 1 and isinstance(exc, (OSError, http.client.IncompleteRead, zipfile.BadZipFile)):
                    print(f"Attempt 1 failed ({exc}); retrying once...", file=sys.stderr)
                    continue
                break
        raise RuntimeError(f"Failed to download {name}: {last_err}")
    finally:
        zip_path.unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Download an offline English Vosk model.")
    parser.add_argument("--model", choices=sorted(MODELS), default="small", help="Model variant (default: small)")
    args = parser.parse_args(argv)
    try:
        print(fetch_model(args.model))
        return 0
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
