"""CLI entry point for Mr. White web UI (`python3 -m app`)."""

import argparse

import uvicorn

from .server import app

HOST = "127.0.0.1"
DEFAULT_PORT = 8000


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the local Mr. White web interface.")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Local port (default: 8000)")
    args = parser.parse_args()

    url = f"http://{HOST}:{args.port}"
    print(f"Mr. White UI listening at {url} (local loopback only)")
    uvicorn.run(app, host=HOST, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
