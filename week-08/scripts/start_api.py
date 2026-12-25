"""Launch a private loopback service with ephemeral API credentials."""
import os
import secrets
import sys
from getpass import getpass
from pathlib import Path

import uvicorn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    key = os.environ.get("METRICLOOM_API_KEY") or secrets.token_urlsafe(32)
    os.environ["METRICLOOM_API_KEY"] = key
    print("Local Swagger UI: http://127.0.0.1:8510/docs")
    print("Local API access token (only for your current demo session):", key)
    print("Do not share your token or include it in screenshots.")
    if not os.environ.get("GROQ_API_KEY"):
        supplied = getpass("Groq key (optional; Enter for local-only API): ").strip()
        if supplied:
            os.environ["GROQ_API_KEY"] = supplied
    uvicorn.run("api.main:app", host="127.0.0.1", port=8510, workers=1,
                access_log=False, proxy_headers=False, limit_concurrency=12, timeout_keep_alive=5)


if __name__ == "__main__":
    main()
