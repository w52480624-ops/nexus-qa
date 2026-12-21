#!/usr/bin/env python3
"""用真实浏览器登录 NEXUS QA 工作台并截图关键页面，用于交付证据。"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.config import settings  # noqa: E402
OUT_DIR = Path(os.environ.get("QA_SCREENSHOT_DIR", ROOT / "docs" / "evidence" / "screenshots"))
BASE = os.environ.get("QA_APP_URL", f"http://{settings.qa_host}:{settings.qa_port}")
EMAIL = os.environ.get("QA_APP_EMAIL", settings.qa_admin_email)
PASSWORD = os.environ.get("QA_APP_PASSWORD", settings.qa_admin_password)
CHROME = os.environ.get(
    "QA_BROWSER_EXECUTABLE", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
)


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path=CHROME)
        context = browser.new_context(viewport={"width": 1440, "height": 960})
        page = context.new_page()
        console_errors: list[str] = []
        page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
        page.goto(f"{BASE}/", wait_until="domcontentloaded")
        page.locator('input[autocomplete="username"]').fill(EMAIL)
        page.locator('input[type="password"]').fill(PASSWORD)
        page.get_by_role("button", name="登 录").click()
        page.wait_for_selector(".qa-shell", timeout=15000)
        page.wait_for_timeout(800)
        shots: list[dict[str, str]] = []

        def shot(name: str, path: str) -> None:
            page.goto(f"{BASE}{path}", wait_until="domcontentloaded")
            page.wait_for_timeout(900)
            target = OUT_DIR / f"{name}.png"
            page.screenshot(path=str(target), full_page=True)
            shots.append({"name": name, "path": str(target), "url": f"{BASE}{path}"})

        shot("01-dashboard", "/")
        shot("02-scenarios", "/scenarios")
        shot("03-simulated-users", "/users")
        shot("04-execution", "/execution")
        shot("05-runs", "/runs")
        shot("06-defects", "/defects")
        shot("07-compare", "/compare")
        shot("08-environments", "/environments")

        # 场景详情抽屉
        page.goto(f"{BASE}/scenarios", wait_until="domcontentloaded")
        page.wait_for_timeout(600)
        page.locator("table a").first.click()
        page.wait_for_selector(".ant-drawer", timeout=8000)
        page.wait_for_timeout(600)
        page.screenshot(path=str(OUT_DIR / "09-scenario-detail.png"), full_page=True)
        shots.append({"name": "09-scenario-detail", "path": str(OUT_DIR / "09-scenario-detail.png"), "url": f"{BASE}/scenarios"})

        runs = page.evaluate("async () => (await (await fetch('/api/v1/runs?limit=50')).json())")
        run_id = next((r["id"] for r in runs if r["status"] == "completed"), None)
        if run_id:
            page.goto(f"{BASE}/runs/{run_id}", wait_until="domcontentloaded")
            page.wait_for_timeout(1000)
            page.screenshot(path=str(OUT_DIR / "10-run-detail.png"), full_page=True)
            shots.append({"name": "10-run-detail", "path": str(OUT_DIR / "10-run-detail.png"), "url": f"{BASE}/runs/{run_id}"})
            try:
                page.get_by_role("button", name="查看证据").first.click()
                page.wait_for_selector(".ant-drawer", timeout=8000)
                page.wait_for_timeout(1000)
                page.screenshot(path=str(OUT_DIR / "11-case-evidence.png"), full_page=False)
                shots.append({"name": "11-case-evidence", "path": str(OUT_DIR / "11-case-evidence.png"), "url": f"{BASE}/runs/{run_id}"})
                page.keyboard.press("Escape")
                page.wait_for_timeout(300)
            except Exception as exc:
                print(f"case drawer capture skipped: {exc}", file=sys.stderr)
        defects = page.evaluate("async () => (await (await fetch('/api/v1/defects')).json())")
        if defects:
            page.goto(f"{BASE}/defects/{defects[0]['id']}", wait_until="domcontentloaded")
            page.wait_for_timeout(900)
            page.screenshot(path=str(OUT_DIR / "12-defect-detail.png"), full_page=True)
            shots.append({"name": "12-defect-detail", "path": str(OUT_DIR / "12-defect-detail.png"), "url": f"{BASE}/defects/{defects[0]['id']}"})
        ctx_bad = [t for t in console_errors if "401" not in t]
        meta = {"base": BASE, "shots": shots, "console_errors": ctx_bad, "run_id": run_id}
        (OUT_DIR / "ui-capture.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({"shots": len(shots), "run_id": run_id, "console_errors": ctx_bad}, ensure_ascii=False))
        browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
