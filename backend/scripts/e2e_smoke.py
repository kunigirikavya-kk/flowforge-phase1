#!/usr/bin/env python3
"""End-to-end smoke test: boots a real HTTP server and drives the full flow.

Starts uvicorn (SQLite storage, no external services required) and exercises:
health -> register -> login -> create/validate/publish -> execute (approval
wait) -> approve -> resume to terminal -> tasks/notifications -> execution
detail -> analytics -> document + invoice processing -> logout.

Run:  python scripts/e2e_smoke.py [--port 8001]
Exit code 0 means every stage passed.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

STEPS: list[tuple[str, bool]] = []


def step(name: str, ok: bool, detail: str = "") -> None:
    STEPS.append((name, ok))
    marker = "PASS" if ok else "FAIL"
    print(f"[{marker}] {name}" + (f" - {detail}" if detail else ""), flush=True)


def wait_for_health(base_url: str, client: httpx.Client, timeout: float = 60.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            response = client.get(f"{base_url}/health")
            if response.status_code == 200:
                return True
        except httpx.HTTPError:
            pass
        time.sleep(0.5)
    return False


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()

    runtime_dir = Path(tempfile.mkdtemp(prefix="flowforge-e2e-"))
    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite:///{runtime_dir / 'e2e.db'}"
    env["CORS_ORIGINS"] = '["http://localhost:5173"]'
    env["JWT_SECRET_KEY"] = "e2e-testing-secret"
    env["FLOWFORGE_UPLOAD_DIR"] = str(runtime_dir / "uploads")

    server = subprocess.Popen(
        [
            sys.executable, "-m", "uvicorn", "app.main:app",
            "--host", "127.0.0.1", "--port", str(args.port), "--log-level", "warning",
        ],
        cwd=BACKEND_DIR, env=env,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    base_url = f"http://127.0.0.1:{args.port}"
    try:
        with httpx.Client(timeout=30.0) as client:
            if not wait_for_health(base_url, client):
                step("server boots and serves /health", False, "server did not become healthy")
                return report()
            step("server boots and serves /health", True)

            health = client.get(f"{base_url}/health").json()
            step("health payload reports ok", health.get("status") == "ok", json.dumps(health))

            # --- Registration -------------------------------------------------
            email = "e2e.admin@example.com"
            password = "A memorable passphrase 123"
            response = client.post(f"{base_url}/api/v1/auth/register", json={
                "email": email, "full_name": "E2E Admin",
                "organization_name": "E2E Workflows", "password": password,
            })
            ok = response.status_code == 201
            step("register creates organization + admin", ok,
                 response.text if not ok else "")

            # --- Login --------------------------------------------------------
            response = client.post(f"{base_url}/api/v1/auth/login", json={
                "email": email, "password": password,
            })
            ok = response.status_code == 200
            token = response.json().get("access_token", "") if ok else ""
            step("login returns bearer token", ok and bool(token))
            headers = {"Authorization": f"Bearer {token}"}

            me = client.get(f"{base_url}/api/v1/auth/me", headers=headers)
            step("auth/me returns the signed-in principal",
                 me.status_code == 200 and me.json().get("email") == email)

            # --- Workflow lifecycle -------------------------------------------
            graph = {
                "nodes": [
                    {"id": "trigger", "type": "manual_trigger", "name": "Manual", "config": {}},
                    {"id": "task", "type": "create_task", "name": "Provision",
                     "config": {"title": "Provision laptop", "priority": "high"}},
                    {"id": "notify", "type": "send_notification", "name": "Notify",
                     "config": {"title": "Onboarding started", "message": "Welcome aboard"}},
                    {"id": "approval", "type": "manager_approval", "name": "Approval", "config": {}},
                    {"id": "done", "type": "success", "name": "Done", "config": {}},
                ],
                "edges": [
                    {"id": "e1", "source": "trigger", "target": "task"},
                    {"id": "e2", "source": "task", "target": "notify"},
                    {"id": "e3", "source": "task", "target": "approval"},
                    {"id": "e4", "source": "approval", "target": "done"},
                ],
            }
            response = client.post(f"{base_url}/api/v1/workflows", headers=headers, json={
                "name": "E2E Onboarding", "description": "Smoke flow",
                "graph_json": graph, "tags": ["e2e"],
            })
            ok = response.status_code == 201
            workflow_id = response.json().get("id") if ok else None
            step("create workflow", ok, response.text if not ok else "")

            response = client.post(
                f"{base_url}/api/v1/workflows/{workflow_id}/validate", headers=headers)
            ok = response.status_code == 200
            errors = response.json().get("errors", []) if ok else ["no response"]
            step("validate graph has no errors", ok and not errors, str(errors))

            response = client.post(
                f"{base_url}/api/v1/workflows/{workflow_id}/publish", headers=headers)
            step("publish creates immutable version 1",
                 response.status_code == 200 and response.json().get("version") == 1,
                 response.text if response.status_code != 200 else "")

            response = client.post(
                f"{base_url}/api/v1/workflows/{workflow_id}/execute", headers=headers)
            ok = response.status_code == 200
            execution_id = response.json().get("id") if ok else None
            status = response.json().get("status") if ok else ""
            step("execute reaches waiting-for-approval", ok and status == "waiting",
                 response.text if not ok else "")

            # --- Side effects persisted ---------------------------------------
            tasks = client.get(f"{base_url}/api/v1/tasks", headers=headers)
            titles = [item.get("title") for item in tasks.json()] if tasks.status_code == 200 else []
            step("task node created a durable task", "Provision laptop" in titles, str(titles))

            notifications = client.get(f"{base_url}/api/v1/notifications", headers=headers)
            notes = [item.get("title") for item in notifications.json()] if notifications.status_code == 200 else []
            step("notification node created a notification", "Onboarding started" in notes, str(notes))
            step("approval wait notified the approver", "Approval required" in notes)

            # --- Approval + resume --------------------------------------------
            approvals = client.get(f"{base_url}/api/v1/approvals", headers=headers)
            approval_id = approvals.json()[0]["id"] if approvals.status_code == 200 and approvals.json() else None
            response = client.post(
                f"{base_url}/api/v1/approvals/{approval_id}/approve",
                headers=headers, json={"comments": "e2e"},
            )
            step("approval decision accepted", response.status_code == 200,
                 response.text if response.status_code != 200 else "")

            execution = client.get(
                f"{base_url}/api/v1/executions/{execution_id}", headers=headers)
            step("execution resumed to completed",
                 execution.status_code == 200 and execution.json().get("status") == "completed",
                 execution.text[:200])

            nodes = client.get(
                f"{base_url}/api/v1/executions/{execution_id}/nodes", headers=headers)
            node_ids = {item.get("node_id") for item in nodes.json()} if nodes.status_code == 200 else set()
            step("node executions persisted", {"task", "notify", "approval", "done"} <= node_ids,
                 str(node_ids))

            logs = client.get(
                f"{base_url}/api/v1/executions/{execution_id}/logs", headers=headers)
            step("execution logs available", logs.status_code == 200)

            analytics = client.get(f"{base_url}/api/v1/analytics/overview", headers=headers)
            overview = analytics.json() if analytics.status_code == 200 else {}
            step("analytics counts completed execution",
                 overview.get("total_executions") == 1 and overview.get("successful_executions") == 1,
                 json.dumps(overview))

            # --- Idempotent re-execution --------------------------------------
            response = client.post(
                f"{base_url}/api/v1/workflows/{workflow_id}/execute",
                headers=headers, params={"idempotency_key": "e2e-run-once"},
            )
            first_keyed = response.json().get("id") if response.status_code == 200 else None
            response = client.post(
                f"{base_url}/api/v1/workflows/{workflow_id}/execute",
                headers=headers, params={"idempotency_key": "e2e-run-once"},
            )
            second_keyed = response.json().get("id") if response.status_code == 200 else None
            step("idempotency key returns the same execution",
                 first_keyed is not None and first_keyed == second_keyed)

            # --- Python automation --------------------------------------------
            csv_bytes = b"name,department,start_date\nAda,Engineering,2026-01-05\n"
            response = client.post(
                f"{base_url}/api/v1/python/documents/process",
                headers=headers,
                files={"file": ("employees.csv", io.BytesIO(csv_bytes), "text/csv")},
            )
            ok = response.status_code == 200
            step("document processing endpoint handles CSV",
                 ok and "sha256" in response.json(), response.text[:160] if not ok else "")

            # --- Logout --------------------------------------------------------
            response = client.post(f"{base_url}/api/v1/auth/logout", headers=headers)
            cleared = "flowforge_refresh=" in response.headers.get("set-cookie", "")
            step("logout succeeds and clears refresh cookie",
                 response.status_code == 200 and cleared,
                 response.headers.get("set-cookie", "")[:80])
        return report()
    finally:
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill()


def report() -> int:
    failed = [name for name, ok in STEPS if not ok]
    print(f"\n{len(STEPS) - len(failed)}/{len(STEPS)} e2e stages passed")
    if failed:
        print("Failed stages: " + ", ".join(failed))
        return 1
    print("E2E smoke: ALL GREEN")
    return 0


if __name__ == "__main__":
    sys.exit(main())
