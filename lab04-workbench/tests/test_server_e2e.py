"""Перевірка живого сервера Streamlit, браузерний сценарій Playwright і структура docker-compose.yml."""

import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("localhost", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def demo_server():
    port = _free_port()
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "streamlit",
            "run",
            "tests/demo_app.py",
            "--server.port",
            str(port),
            "--server.headless",
            "true",
            "--browser.gatherUsageStats",
            "false",
        ],
        cwd=ROOT,
        env={**os.environ, "PYTHONPATH": "."},
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    url = f"http://localhost:{port}"
    try:
        for _ in range(80):
            try:
                if (
                    urllib.request.urlopen(f"{url}/_stcore/health", timeout=1).status
                    == 200
                ):
                    break
            except OSError:
                time.sleep(0.5)
        else:
            pytest.fail("Streamlit server did not start")
        yield url
    finally:
        proc.terminate()
        proc.wait(timeout=15)


def test_demo_server_is_healthy_and_serves_the_page(demo_server):
    assert (
        urllib.request.urlopen(f"{demo_server}/_stcore/health", timeout=5)
        .read()
        .strip()
        == b"ok"
    )
    assert urllib.request.urlopen(demo_server, timeout=5).status == 200


@pytest.mark.e2e
def test_browser_flow_with_screenshots(demo_server):
    """НЕ перевірено в цьому середовищі (немає Chromium): вибірники написано за відомою структурою Streamlit."""
    sync_api = pytest.importorskip("playwright.sync_api")
    shots = ROOT / "docs" / "screenshots"
    shots.mkdir(parents=True, exist_ok=True)
    with sync_api.sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception as exc:  # noqa: BLE001 — немає встановленого браузера
            pytest.skip(
                f"Chromium is not installed (uv run playwright install chromium): {type(exc).__name__}"
            )
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(demo_server)
        page.get_by_role("heading", name="Робоче місце DevOps-інженера").wait_for(
            timeout=30000
        )
        page.screenshot(path=str(shots / "01_kb_tab.png"))
        page.get_by_test_id("stChatInputTextArea").fill(
            "Як закріпити версії дій у workflow?"
        )
        page.keyboard.press("Enter")
        page.get_by_text("Джерела:").wait_for(timeout=30000)
        page.screenshot(path=str(shots / "02_kb_answer.png"))
        page.get_by_role("tab", name="Команда агентів").click()
        page.get_by_label("Опис проєкту").fill("Python-проєкт: pytest на push, кеш pip")
        page.get_by_role("button", name="Запустити команду").click()
        page.get_by_text("Перевірка YAML: структура коректна").wait_for(timeout=60000)
        page.screenshot(path=str(shots / "03_team_result.png"), full_page=True)
        page.get_by_role("tab", name="Історія і метрики").click()
        page.get_by_text("Запусків команди").wait_for(timeout=15000)
        page.screenshot(path=str(shots / "04_history.png"))
        browser.close()


def test_compose_file_is_valid_and_contains_no_secrets():
    text = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    compose = yaml.safe_load(text)
    svc = compose["services"]["workbench"]
    assert "8501:8501" in svc["ports"]
    assert (
        svc["environment"]["GEMINI_API_KEY"] == "${GEMINI_API_KEY}"
    )  # лише посилання, не значення
    assert {"OBSIDIAN_VAULT", "CHROMA_PATH", "WORKBENCH_DB"} <= set(svc["environment"])
    assert not any(token in text for token in ("AIza", "AQ.A", "ghp_"))
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "USER app" in dockerfile and "EXPOSE 8501" in dockerfile  # не root
