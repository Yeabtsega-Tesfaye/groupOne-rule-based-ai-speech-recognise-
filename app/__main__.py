"""Run Mr. White's local web interface (`python3 -m app`)."""

import argparse

import uvicorn

from mr_white import speech
from .server import app

HOST = "127.0.0.1"
PORT = 8000


def main():
    parser = argparse.ArgumentParser(description="Run Mr. White's local web UI.")
    parser.add_argument("--mic", type=int, default=None, help="Input microphone index (see --list-mics)")
    parser.add_argument("--list-mics", action="store_true", help="List available microphones and exit")
    args = parser.parse_args()

    if args.list_mics:
        for idx, name in enumerate(speech.list_microphones()):
            print(f"[{idx:>2}] {name}")
        return

    if args.mic is not None:
        speech.MIC_INDEX = args.mic

    print(f"Mr. White is running at http://{HOST}:{PORT} (localhost only)")
    uvicorn.run(app, host=HOST, port=PORT, log_level="warning")


if __name__ == "__main__":
    main()
