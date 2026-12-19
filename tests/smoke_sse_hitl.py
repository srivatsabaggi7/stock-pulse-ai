"""End-to-end live FastAPI SSE + LangGraph HITL interrupt/resume smoke test."""

from __future__ import annotations

import json
import subprocess
import sys
import time
import urllib.request
from typing import Any

import httpx

PORT = 18080
BASE = f"http://127.0.0.1:{PORT}/api/v1"


def main() -> None:
    """Boot uvicorn locally, stream SSE through HITL interrupt, and resume via Command."""
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "backend.app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(PORT),
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )

    try:
        for _ in range(30):
            try:
                with urllib.request.urlopen(f"{BASE}/health", timeout=2) as resp:
                    if resp.status == 200:
                        health = json.loads(resp.read().decode())
                        print("HEALTH:", health)
                        break
            except Exception:
                time.sleep(0.5)
        else:
            raise RuntimeError("Uvicorn server did not become healthy in time")

        with httpx.Client(timeout=30.0) as client:
            run_resp = client.post(
                f"{BASE}/runs/triage",
                json={
                    "target_stores": ["BLR-KRM-01"],
                    "target_skus": ["SKU-COLA-ZERO", "SKU-MILK-500"],
                    "covariate_overrides": {"is_match_night": True, "rain_mm": 8.0},
                },
            )
            run_resp.raise_for_status()
            run_info: dict[str, Any] = run_resp.json()
            thread_id = str(run_info["thread_id"])
            print("STARTED RUN:", run_info)

            seen_events: list[tuple[str, Any]] = []
            interrupt_data: dict[str, Any] | None = None
            with client.stream("GET", f"{BASE}/runs/{thread_id}/stream") as stream:
                current_event: str | None = None
                for line in stream.iter_lines():
                    if line.startswith("event:"):
                        current_event = line.split(":", 1)[1].strip()
                    elif line.startswith("data:") and current_event:
                        payload = json.loads(line.split(":", 1)[1].strip())
                        seen_events.append((current_event, payload.get("node")))
                        print(f"SSE [{current_event}] node={payload.get('node')} msg={payload.get('message')}")
                        if current_event == "interrupt":
                            interrupt_data = payload.get("data")
                            break
                        if current_event in ("completed", "error"):
                            break

            if interrupt_data is not None:
                escalated = interrupt_data.get("escalated_pos", [])
                print("ESCALATED POS:", len(escalated))
                decisions = [
                    {
                        "po_id": po["po_id"],
                        "action": "APPROVE",
                        "approved_qty": po["recommended_qty"],
                    }
                    for po in escalated
                ]
                res_resp = client.post(
                    f"{BASE}/runs/{thread_id}/resume",
                    json={"decisions": decisions, "reviewer": "Smoke Test Commander"},
                )
                res_resp.raise_for_status()
                res_json = res_resp.json()
                print("RESUMED STATUS:", res_json["status"], "FINAL POS:", len(res_json["draft_pos"]))
                assert res_json["status"] == "COMPLETED"
            else:
                print("COMPLETED WITHOUT INTERRUPT:", seen_events)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    main()
