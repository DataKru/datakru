from __future__ import annotations

from pathlib import Path
from typing import Any

from playwright.sync_api import Page, sync_playwright

from qa_bot.config import QaConfig
from qa_bot.gemini_vision import review_screenshot
from qa_bot.models import RunReport, StepResult, StepStatus


def _parse_session_cookie(raw: str) -> tuple[str, str]:
    raw = raw.strip()
    if "=" in raw:
        name, value = raw.split("=", 1)
        return name.strip(), value.strip()
    return "session_token", raw


def _login_if_needed(page: Page, cfg: QaConfig) -> None:
    if cfg.session_cookie:
        name, value = _parse_session_cookie(cfg.session_cookie)
        host = cfg.base_url.replace("https://", "").replace("http://", "").split("/")[0]
        page.context.add_cookies(
            [{"name": name, "value": value, "domain": host, "path": "/"}]
        )
        return
    if not cfg.username or not cfg.password:
        return
    page.goto(f"{cfg.base_url}/auth/login", wait_until="networkidle")
    page.fill('input[name="username"]', cfg.username)
    page.fill('input[name="password"]', cfg.password)
    page.click('button[type="submit"]')
    page.wait_for_url("**/auth/dashboard**", timeout=30000)


def _check_expect_text(page: Page, texts: list[str]) -> str | None:
    content = page.content()
    for t in texts:
        if t not in content:
            return f"Missing text: {t}"
    return None


def run_browser_pack(
    cfg: QaConfig,
    report: RunReport,
    *,
    public_pages: list[dict],
    auth_pages: list[dict],
    use_vision: bool,
    disha_ui: bool = False,
) -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=cfg.headless, slow_mo=cfg.slow_mo_ms)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()

        for step in public_pages:
            sid = step.get("id", "page")
            path = step.get("path", "/")
            url = f"{cfg.base_url}{path}"
            try:
                page.goto(url, wait_until="networkidle", timeout=60000)
                err = _check_expect_text(page, step.get("expect_text") or [])
                if err:
                    report.steps.append(StepResult(sid, "browser", StepStatus.FAIL, err))
                    continue
                shot_path = cfg.screenshot_dir / f"{sid}.png"
                page.screenshot(path=str(shot_path), full_page=True)
                if use_vision and step.get("vision_criteria"):
                    png = shot_path.read_bytes()
                    report.steps.append(
                        review_screenshot(
                            cfg,
                            step_id=sid,
                            png_bytes=png,
                            criteria=step["vision_criteria"],
                            page_url=url,
                        )
                    )
                else:
                    report.steps.append(StepResult(sid, "browser", StepStatus.PASS, f"Loaded {path}"))
            except Exception as exc:
                report.steps.append(StepResult(sid, "browser", StepStatus.FAIL, str(exc)))

        if auth_pages:
            if not cfg.session_cookie and not (cfg.username and cfg.password):
                for step in auth_pages:
                    report.steps.append(
                        StepResult(
                            step.get("id", "auth"),
                            "browser",
                            StepStatus.SKIP,
                            "Set DATAKRU_QA_USERNAME/PASSWORD or DATAKRU_SESSION_COOKIE",
                        )
                    )
            else:
                page.goto(cfg.base_url, wait_until="domcontentloaded")
                _login_if_needed(page, cfg)
                for step in auth_pages:
                    sid = step.get("id", "auth_page")
                    path = step.get("path", "/auth/dashboard")
                    url = f"{cfg.base_url}{path}"
                    try:
                        page.goto(url, wait_until="networkidle", timeout=60000)
                        err = _check_expect_text(page, step.get("expect_text") or [])
                        if err:
                            report.steps.append(StepResult(sid, "browser", StepStatus.FAIL, err))
                            continue
                        shot_path = cfg.screenshot_dir / f"{sid}.png"
                        page.screenshot(path=str(shot_path), full_page=True)
                        if use_vision and step.get("vision_criteria"):
                            report.steps.append(
                                review_screenshot(
                                    cfg,
                                    step_id=sid,
                                    png_bytes=shot_path.read_bytes(),
                                    criteria=step["vision_criteria"],
                                    page_url=url,
                                )
                            )
                        else:
                            report.steps.append(
                                StepResult(sid, "browser", StepStatus.PASS, f"Auth page OK: {path}")
                            )
                    except Exception as exc:
                        report.steps.append(StepResult(sid, "browser", StepStatus.FAIL, str(exc)))
                if disha_ui:
                    run_disha_ui_smoke(page, cfg, report)

        browser.close()


def run_disha_ui_smoke(page: Page, cfg: QaConfig, report: RunReport) -> None:
    """Optional: type into Disha and assert DOM hints (no vision)."""
    sid = "disha_ui_help"
    try:
        page.goto(f"{cfg.base_url}/auth/dashboard", wait_until="networkidle")
        page.fill("#voice-transcript", "help")
        page.click("#voice-send-btn")
        page.wait_for_timeout(5000)
        chat = page.locator("#voice-response").inner_text()
        if "quality" not in chat.lower() and "pipeline" not in chat.lower():
            report.steps.append(StepResult(sid, "browser", StepStatus.FAIL, "Disha help reply missing"))
        else:
            report.steps.append(StepResult(sid, "browser", StepStatus.PASS, "Disha help in chat"))
    except Exception as exc:
        report.steps.append(StepResult(sid, "browser", StepStatus.FAIL, str(exc)))
