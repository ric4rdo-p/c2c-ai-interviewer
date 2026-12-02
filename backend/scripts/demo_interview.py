"""Run a complete fake interview through the API, start to finish.

uv run python -m scripts.demo_interview     # in-process, throwaway database
uv run python -m scripts.demo_interview --url URL --code CODE --user USER_ID
                                            # against a running server; asks for the password
"""

import argparse
import getpass

import httpx
from fastapi.testclient import TestClient

from app.core.settings import Settings
from app.main import create_app

CANNED = "This is a placeholder answer for the demo."
DEMO_CODE = "demo-code"  # fake access code for the in-process demo
DEMO_PASSWORD = "demo-password"  # fake password for the in-process demo's throwaway account


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", help="base URL of a running server; default runs in-process")
    parser.add_argument("--code", help="an access code from ACCESS_CODES; needed with --url")
    parser.add_argument("--user", help="a user ID from scripts.create_user; needed with --url")
    args = parser.parse_args()
    if args.url and not (args.code and args.user):
        parser.error("--code and --user are required with --url")

    if args.url:
        client = httpx.Client(base_url=args.url)
        _log_in(client, args.code, args.user, getpass.getpass("Password: "))
    else:
        client, user_id = _in_process_client()
        _log_in(client, DEMO_CODE, user_id, DEMO_PASSWORD)
    _run_interview(client)
    return 0


def _in_process_client() -> tuple[TestClient, str]:
    settings = Settings(_env_file=None, database_url="sqlite://", access_codes={DEMO_CODE})
    app = create_app(settings)
    app.state.repository.create_schema()
    return TestClient(app), app.state.logins.create_user(DEMO_PASSWORD)


def _log_in(client: httpx.Client, code: str, user_id: str, password: str) -> None:
    response = client.post(
        "/auth/login", json={"access_code": code, "user_id": user_id, "password": password}
    )
    response.raise_for_status()  # the login cookie stays in the client for later requests
    print(f"logged in as {user_id}")


def _run_interview(client: httpx.Client) -> None:
    response = client.post("/sessions")
    response.raise_for_status()
    start = response.json()
    session_id = start["session_id"]
    print(f"started session {session_id[:8]}... state={start['state']}")
    print(f"  Q: {start['next']['text']}")

    while True:
        response = client.post(f"/sessions/{session_id}/answers", json={"text": CANNED})
        response.raise_for_status()
        body = response.json()
        item = body["next"]
        print(f"  A{body['turn_count']}: {CANNED}")
        if item["type"] == "end":
            print(f"interview over after {body['turn_count']} answers, state={body['state']}")
            break
        label = "Follow-up" if item["type"] == "follow_up" else "Q"
        print(f"  {label}: {item['text']}")

    response = client.post(f"/sessions/{session_id}/feedback")
    response.raise_for_status()
    body = response.json()
    print(f"feedback ready, state={body['state']}:")
    for dimension in body["feedback"]["dimensions"]:
        print(f"  - {dimension['dimension']}: {dimension['level']}")
    print("DEMO OK")


if __name__ == "__main__":
    raise SystemExit(main())
