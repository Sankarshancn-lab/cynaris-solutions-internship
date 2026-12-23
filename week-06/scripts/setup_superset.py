"""Deploy a local Apache Superset development environment."""

import json
import os
import secrets
import shutil
import socket
import subprocess
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import ProxyHandler, Request, build_opener

ROOT = Path.cwd()

WEEK = ROOT / "week-06"

DOCKER_DIR = WEEK / "docker"

COMPOSE_FILE = DOCKER_DIR / "compose.yaml"

PRIVATE_DIR = Path(os.environ["LOCALAPPDATA"]) / "CynarisP74"

ENV_FILE = PRIVATE_DIR / "superset.env"

PROJECT = "cynaris_w6"

VOLUME = PROJECT + "_metadata"

URL = "http://127.0.0.1:8088"

IMAGE = "apache/superset:6.1.0"


COMPOSE_CONTENT = f"""services:
  superset:
    image: {IMAGE}
    ports:
      - "127.0.0.1:8088:8088"
    environment:
      SUPERSET_SECRET_KEY: ${{P74_KEY:?Missing secret key}}
      SUPERSET_HOME: /app/superset_home
      FLASK_APP: "superset.app:create_app()"
      SERVER_WORKER_AMOUNT: "1"
      SUPERSET_LOAD_EXAMPLES: "no"
    volumes:
      - metadata:/app/superset_home
    mem_limit: 2g

volumes:
  metadata:
"""


def heading(message):
    """Print a readable execution milestone."""

    print()
    print("=" * 72)
    print(message)
    print("=" * 72)


def run(*args, capture=False):
    """Execute a command and stop on failure."""

    result = subprocess.run(
        args,
        check=True,
        text=True,
        stdout=subprocess.PIPE if capture else None,
    )

    return result.stdout


def compose(*args, capture=False):
    """Run Docker Compose for the Week 6 project only."""

    return run(
        "docker",
        "compose",
        "-p",
        PROJECT,
        "--env-file",
        ENV_FILE,
        "-f",
        COMPOSE_FILE,
        *args,
        capture=capture,
    )


def inspect_environment():
    """Verify repository and Docker availability."""

    heading("STEP 1 - ENVIRONMENT VERIFICATION")

    if not (WEEK / "scripts/train_day02.py").is_file():
        raise SystemExit("Run from the internship repository root.")

    run("docker", "--version")

    run("docker", "compose", "version")

    operating_system = run(
        "docker",
        "info",
        "--format",
        "{{.OSType}}",
        capture=True,
    ).strip()

    if operating_system != "linux":
        raise SystemExit("Start Docker Desktop in Linux container mode.")

    free_space = shutil.disk_usage(ROOT).free / 1024**3

    print(
        "Available disk space:",
        round(free_space, 2),
        "GiB",
    )

    print("[PASS] Docker Linux engine available")

    print("[PASS] Repository structure verified")


def prepare_configuration():
    """Create persistent configuration and private credentials."""

    heading("STEP 2 - PROJECT CONFIGURATION")

    DOCKER_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    PRIVATE_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    if COMPOSE_FILE.exists():
        current = COMPOSE_FILE.read_text(encoding="utf-8")

        if current != COMPOSE_CONTENT:
            raise SystemExit("Existing compose.yaml differs. Preserved.")

        print("[PASS] Existing Compose configuration reused")

    else:
        COMPOSE_FILE.write_text(
            COMPOSE_CONTENT,
            encoding="utf-8",
        )

        print("[CREATED]", COMPOSE_FILE)

    if not ENV_FILE.exists():
        volumes = run(
            "docker",
            "volume",
            "ls",
            "-q",
            capture=True,
        ).splitlines()

        if VOLUME in volumes:
            raise SystemExit(
                "Existing metadata found. Restore the original "
                "superset.env credentials before continuing."
            )

        with ENV_FILE.open(
            "x",
            encoding="utf-8",
        ) as handle:
            handle.write("P74_KEY=" + secrets.token_hex(48) + "\n")

            handle.write("P74_ADMIN=" + secrets.token_urlsafe(24) + "\n")

        print("[PASS] Private credentials generated")

    else:
        print("[PASS] Existing credentials reused")

    configuration = dict(
        line.split("=", 1)
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines()
        if line
    )

    if not configuration.get("P74_KEY"):
        raise SystemExit("Superset secret key missing.")

    if not configuration.get("P74_ADMIN"):
        raise SystemExit("Superset administrator password missing.")

    compose("config", "--quiet")

    print("[PASS] Docker Compose configuration validated")

    return configuration["P74_ADMIN"]


def check_port():
    """Check whether localhost port 8088 can be bound."""

    with socket.socket() as probe:
        try:
            probe.bind(("127.0.0.1", 8088))

        except OSError as error:
            raise SystemExit(f"Port 8088 unavailable: {error}") from error

    print("[PASS] Port 8088 available")


def initialize_superset(password):
    """Initialize the Superset metadata and local admin account."""

    heading("STEP 3 - SUPERSET INITIALIZATION")

    running = compose(
        "ps",
        "--status",
        "running",
        "-q",
        "superset",
        capture=True,
    ).strip()

    if running:
        print("[PASS] Superset service already running")

        return

    check_port()

    print("Checking and downloading pinned Docker image")
    print("Image:", IMAGE)

    run(
        "docker",
        "pull",
        IMAGE,
    )

    print("[PASS] Superset image available")

    initialization = """
set -e

echo "Running database migrations"

superset db upgrade

if [ ! -f /app/superset_home/.p74_admin ]; then

    echo "Creating local administrator"

    superset fab create-admin \
        --username admin \
        --firstname Local \
        --lastname Analyst \
        --email admin@example.org \
        --password "$P74_ADMIN"

    touch /app/superset_home/.p74_admin

fi

echo "Initializing roles and permissions"

superset init

echo "Superset initialization finished"
"""

    os.environ["P74_ADMIN"] = password

    try:
        compose(
            "run",
            "--rm",
            "-T",
            "--no-deps",
            "-e",
            "P74_ADMIN",
            "--entrypoint",
            "/bin/sh",
            "superset",
            "-c",
            initialization,
        )

    finally:
        os.environ.pop(
            "P74_ADMIN",
            None,
        )

    print("[PASS] Superset metadata initialized")

    compose(
        "up",
        "-d",
        "superset",
    )

    print("[PASS] Superset container started")


def verify_health():
    """Wait for the official Superset health endpoint."""

    heading("STEP 4 - SERVICE HEALTH VERIFICATION")

    compose("ps")

    http = build_opener(ProxyHandler({}))

    for attempt in range(1, 61):
        try:
            with http.open(
                URL + "/health",
                timeout=3,
            ) as response:
                if response.status == 200 and response.read().strip() == b"OK":
                    print("[PASS] Superset health verified")

                    return http

        except (URLError, OSError):
            pass

        if attempt % 5 == 0:
            print(f"Waiting for Superset: attempt {attempt}/60")

        time.sleep(2)

    raise SystemExit("Superset health check timed out. Inspect the container logs.")


def verify_login(http, password):
    """Validate administrative API authentication."""

    heading("STEP 5 - AUTHENTICATION VERIFICATION")

    payload = json.dumps(
        {
            "username": "admin",
            "password": password,
            "provider": "db",
        }
    ).encode()

    request = Request(
        URL + "/api/v1/security/login",
        data=payload,
        headers={"Content-Type": "application/json"},
    )

    with http.open(
        request,
        timeout=20,
    ) as response:
        result = json.load(response)

        if not result.get("access_token"):
            raise SystemExit("Administrator authentication failed.")

    print("[PASS] Administrator login verified")

    print("[PASS] Authentication token received privately")


def inspect_drivers():
    """Inspect the analytical database drivers in the container."""

    heading("STEP 6 - DATABASE DRIVER INSPECTION")

    command = (
        "from importlib.util import find_spec; "
        "print({p:bool(find_spec(p)) for p in "
        "['psycopg2','psycopg','duckdb_engine']})"
    )

    compose(
        "exec",
        "-T",
        "superset",
        "python",
        "-c",
        command,
    )


def main():
    """Run the complete initial Superset deployment."""

    heading("CYNARIS SOLUTIONS - WEEK 6 DAY 3")

    inspect_environment()

    password = prepare_configuration()

    initialize_superset(password)

    http = verify_health()

    verify_login(http, password)

    inspect_drivers()

    heading("SUPERSET INITIAL DEPLOYMENT COMPLETE")

    print("[PASS] Docker engine")
    print("[PASS] Docker Compose configuration")
    print("[PASS] Persistent metadata")
    print("[PASS] Superset initialization")
    print("[PASS] Superset health")
    print("[PASS] Administrator authentication")

    print()

    print("Dashboard URL:", URL)

    print("Username: admin")

    print("Private credentials file:", ENV_FILE)

    print()

    print("Next milestone: analytical database integration")

    print(
        "Remaining storage:",
        round(
            shutil.disk_usage(ROOT).free / 1024**3,
            2,
        ),
        "GiB",
    )


if __name__ == "__main__":
    main()
