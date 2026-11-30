"""Run a complete fake interview through the API, start to finish.

uv run python -m scripts.demo_interview              # in-process, throwaway database
uv run python -m scripts.demo_interview --url URL    # against a running server
"""

import argparse

import httpx
from fastapi.testclient import TestClient

from app.core.settings import Settings
from app.main import create_app

CANNED = "This is a placeholder answer for the demo."


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", help="base URL of a running server; default runs in-process")
    parser.add_argument("--track", default="back_end", choices=["front_end", "back_end", "ml"])
    args = parser.parse_args()

    client = httpx.Client(base_url=args.url) if args.url else _in_process_client()
    _run_interview(client, args.track)
    return 0


def _in_process_client() -> TestClient:
    app = create_app(Settings(database_url="sqlite://"))
    app.state.repository.create_schema()
    return TestClient(app)


def _run_interview(client: httpx.Client, track: str) -> None:
    response = client.post("/sessions", json={"student_id": "demo-student", "track": track})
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

    response = client.get(f"/sessions/{session_id}/feedback")
    response.raise_for_status()
    body = response.json()
    print(f"feedback ready, state={body['state']}:")
    for dimension in body["feedback"]["dimensions"]:
        print(f"  - {dimension['dimension']}: {dimension['level']}")
    print("DEMO OK")


if __name__ == "__main__":
    raise SystemExit(main())
