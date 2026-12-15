"""Run Mr. White's local web interface (`python3 -m app`)."""

import uvicorn

from .server import app

HOST = "127.0.0.1"
PORT = 8000

if __name__ == "__main__":
    print(f"Mr. White is running at http://{HOST}:{PORT} (localhost only)")
    uvicorn.run(app, host=HOST, port=PORT, log_level="warning")
