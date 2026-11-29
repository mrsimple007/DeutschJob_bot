"""Fills the official VIDEX web form in headless Chromium and returns the barcode PDF + the VIDEX save file.

Nothing is submitted to an embassy: VIDEX only prepares the printout. The page itself sends the data to
videx.diplo.de to render the PDF ("Weiter"), exactly as when a person fills the form by hand.
Runs synchronously; call it via asyncio.to_thread. No personal data is logged."""
import re, time
from pathlib import Path

from config import log

NAV_TIMEOUT_MS = 60_000
STEP_TIMEOUT_MS = 15_000
APPEAR_TIMEOUT_MS = 4_000            # conditional blocks render after the trigger is set
MODAL_TIMEOUT_MS = 60_000            # server renders the PDF

_OPTION_JS = ("(el, k) => { const o = [...el.options].find(o => o.value === k || o.value.endsWith(': ' + k));"
              " return o ? o.value : null }")


_INVALID_JS = ("() => [...document.querySelectorAll('input.ng-invalid[id], select.ng-invalid[id], textarea.ng-invalid[id]')]"
               ".filter(e => e.offsetWidth || e.offsetHeight).map(e => e.id)")


class FillError(Exception):
    """VIDEX rejected the data or the page changed. Carries what the user needs to finish by hand."""

    def __init__(self, message: str, screenshot: bytes = b"", problems: list = None):
        super().__init__(message)
        self.screenshot = screenshot
        self.problems = problems or []


def _do(page, op: str, field: str, value: str, problems: list):
    loc = page.locator(f'[id="{field}"]')
    try:
        loc.wait_for(state="visible", timeout=APPEAR_TIMEOUT_MS)
    except Exception:
        problems.append((field, "field not shown on the form"))
        return
    if op == "t":
        loc.fill(value)
        loc.evaluate("e => e.blur()")
        got = loc.input_value()
        if got.upper() != value.upper():
            problems.append((field, f"form kept '{got}' (max length or format)"))
    elif op == "s":
        opt = loc.evaluate(_OPTION_JS, value)
        if opt is None:
            problems.append((field, f"option '{value}' not offered"))
            return
        loc.select_option(value=opt)
    elif op == "on":
        if not loc.is_checked():
            loc.check()
    elif op == "off":
        # a never-touched checkbox can be "unanswered" (null): tick and untick to record "no"
        if loc.is_checked():
            loc.uncheck()
        elif "ng-invalid" in (loc.get_attribute("class") or ""):
            loc.check()
            loc.uncheck()
    elif op == "r":
        loc.check()


def fill(url: str, steps: list, debug_dir: str = None) -> dict:
    """steps: [(op, field_id, value)] from videx_spec.actions.
    Returns {'pdf': bytes, 'save': bytes, 'save_name': str, 'problems': [(field, why)]}. Raises FillError."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise FillError("Playwright is not installed on the server (pip install playwright && "
                        "playwright install --with-deps chromium).")
    problems: list = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            ctx = browser.new_context(locale="de-DE", viewport={"width": 1366, "height": 2000},
                                      accept_downloads=True)
            page = ctx.new_page()
            page.set_default_timeout(STEP_TIMEOUT_MS)
            page.goto(url, wait_until="networkidle", timeout=NAV_TIMEOUT_MS)
            if page.locator("iframe[src*=captcha], .g-recaptcha, .h-captcha, [class*=captcha]").count():
                raise FillError("VIDEX now shows a CAPTCHA, so the bot can't fill it.",
                                page.screenshot(full_page=True))
            t0 = time.time()
            for op, field, value in steps:
                try:
                    _do(page, op, field, value, problems)
                except Exception as e:
                    problems.append((field, f"could not set ({type(e).__name__})"))
            log.info("[videx] filled %d steps in %.1fs, %d problem(s)", len(steps), time.time() - t0, len(problems))

            page.get_by_role("button", name=re.compile(r"^\s*Weiter")).click()
            modal = page.locator("ngb-modal-window").first
            modal.wait_for(state="visible", timeout=MODAL_TIMEOUT_MS)
            link = modal.locator("a[href^='blob:']")
            try:
                link.first.wait_for(state="visible", timeout=5_000)
            except Exception:
                text = re.sub(r"\s+", " ", modal.inner_text().replace("×", "")).strip()
                modal.locator(".modal-close").click()
                bad = page.evaluate(_INVALID_JS)
                problems += [(f, "VIDEX marks this field as missing or invalid") for f in bad]
                shot = page.screenshot(full_page=True)
                raise FillError(f"VIDEX says: {text[:600]}", shot, problems)
            with page.expect_download(timeout=MODAL_TIMEOUT_MS) as di:
                link.first.click()
            pdf = Path(di.value.path()).read_bytes()
            modal.locator(".modal-close").click()
            modal.wait_for(state="hidden", timeout=STEP_TIMEOUT_MS)
            save, save_name = b"", ""
            try:
                with page.expect_download(timeout=STEP_TIMEOUT_MS) as di:
                    page.get_by_role("button", name="Speichern").click()
                save, save_name = Path(di.value.path()).read_bytes(), di.value.suggested_filename
            except Exception:
                log.warning("[videx] PDF ok, but the save file could not be downloaded", exc_info=True)
            if debug_dir:
                page.screenshot(path=str(Path(debug_dir) / "videx_done.png"), full_page=True)
            if not pdf.startswith(b"%PDF"):
                raise FillError("VIDEX returned something that is not a PDF.", page.screenshot(full_page=True),
                                problems)
            return {"pdf": pdf, "save": save, "save_name": save_name, "problems": problems}
        finally:
            browser.close()
