"""A real signup, shared-office operations and final review in Chromium."""
from contextlib import contextmanager
import os
from pathlib import Path
import re
import secrets

from playwright.sync_api import expect, sync_playwright


def screenshot(page, name):
    folder = os.environ.get("DESKTOP_SCREENSHOTS")
    if folder:
        expect(page.locator("#toasts .toast")).to_have_count(0, timeout=8000)
        dest = Path(folder)
        dest.mkdir(exist_ok=True, parents=True)
        page.screenshot(path=dest / f"{name}.png", animations="disabled")


@contextmanager
def desktop(browser, career, *, has_touch=False):
    base = os.environ.get("TEST_BASE_URL", "http://localhost:8000")
    page = browser.new_page(viewport={"width": 1440, "height": 940}, has_touch=has_touch)
    page.set_default_timeout(9000)
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("response", lambda r: errors.append(f"{r.status} {r.url.split('?')[0]}")
            if r.status >= 400 and r.url.startswith(base + "/api/") else None)
    try:
        page.goto(base + "/?app=1", wait_until="domcontentloaded")
        page.locator("#tabSignup").click()
        page.locator("#iName").fill("Jamie Brooks")
        page.locator("#iEmail").fill(f"{secrets.token_hex(10)}@students.example")
        password = secrets.token_urlsafe(24)
        for field in ("#iPwd", "#iPwd2"):
            page.locator(field).fill(password)
        page.locator("#iConsent").check()
        page.locator("#authBtn").click()
        page.locator(".path-card.primary").click()
        page.locator(f".career-card[data-arg='{career}']").click()
        page.locator(".lvl-pick[data-arg='studied']").click()
        expect(page.locator(".is-front .app-content h1")).to_have_text("Postroom", timeout=18000)
        yield page
        assert not errors, errors
    except Exception:
        print("Browser errors:", errors)
        print("Visible state:", page.locator("body").inner_text()[:400])
        raise
    finally:
        # Delete only the disposable account created by this test.
        if page.url.startswith(base):
            page.evaluate("""async () => {
              const token = localStorage.getItem('fdToken');
              if (token) await fetch('/api/auth/account', {
                method: 'DELETE', headers: {Authorization: 'Bearer ' + token}
              });
            }""")
        page.close()


def open_app(page, key):
    page.locator("#startKey").press("Enter")
    page.locator(f"#deskNav [data-page='{key}']").press("Enter")
    if key not in ("conduct", "aiPolicy"):
        expect(page.locator(".os-window.is-front")).to_have_attribute("data-app", key)


def submit(page, action, **values):
    page.locator(".is-front .app-content").get_by_role("button", name=action, exact=True).click()
    form = page.locator(".is-front .mail-editor" if action in {"New email", "Reply", "Forward", "Edit draft"}
                        else "#deskDialog")
    for name, value in values.items():
        node = form.locator(f"[name='{name}']")
        if node.evaluate("el => el.tagName") == "SELECT":
            node.select_option(value)
        else:
            node.fill(str(value))
    form.locator("button.primary[type=submit]").click()
    expect(form).not_to_be_visible()


def review(page, day, *, used_ai=False, open_briefing=False):
    page.get_by_role("button", name="End Day", exact=True).click()
    expect(page.locator("#eodNum")).to_have_text(re.compile(r"^\d+$"))
    if not used_ai:
        expect(page.locator("#eodDims")).to_contain_text("Not assessed")
        expect(page.locator("#eodDims")).to_contain_text("90 points are scaled to 100")
    if day < 5:
        page.get_by_role("button", name=f"Continue to Day {day+1}").click()
        expect(page.locator("#dayPill")).to_have_text(f"Day {day+1}/5")
        expect(page.locator("#deskLoading")).to_be_empty()
        if open_briefing:
            subject = f"Day {day+1} priorities"
            notification = page.locator("#incoming .notice").filter(has_text=subject)
            expect(notification).to_have_count(1)
            notification.click()
            expect(page.locator(".is-front .desk-detail h2")).to_contain_text(subject)
        else:
            open_app(page, "inbox")
        expect(page.locator(".is-front .app-content h1")).to_have_text("Postroom")
    else:
        expect(page.locator("#eodNextDayBtn")).not_to_be_visible()
        expect(page.locator("#eodCoaching")).to_contain_text("Professionalism")


def office(page):
    page.locator(".is-front .desk-list button").filter(has_text="IT-101").first.click()
    page.locator(".is-front .desk-detail .desk-record").first.click()
    expect(page.locator(".is-front .desk-reading h2")).to_have_text("Laptop and account setup")
    probe = '<img src="missing" onerror="window.untrustedContent=true">'
    submit(page, "Add update", message="My laptop displayed " + probe)
    expect(page.locator(".is-front .desk-reading")).to_contain_text(probe)
    assert page.locator(".is-front .desk-reading img").count() == 0
    assert not page.evaluate("Boolean(window.untrustedContent)")
    submit(page, "Add update", message="My laptop and MFA are working. Please verify access.")
    open_app(page, "files")
    page.locator(".is-front .desk-list button").filter(has_text="DOC-01").click()
    submit(page, "Edit file", content="Handover: monthly close notes\n" + probe)
    expect(page.locator(".is-front .desk-document")).to_contain_text(probe)
    assert page.locator(".is-front .desk-document img").count() == 0
    assert not page.evaluate("Boolean(window.untrustedContent)")
    open_app(page, "inbox")
    submit(page, "New email", subject="Handover for Friday", attachment="DOC-01",
           text="Please check the monthly close notes before Friday.")
    page.get_by_label("Mailbox folder").select_option("sent")
    expect(page.locator(".is-front .desk-list")).to_contain_text("Handover for Friday")
    open_app(page, "chat")
    page.locator(".conversation[data-thread=it]").click()
    draft = page.locator("[data-app=chat] .desk-compose textarea")
    message = "Can you check the ticket for my new laptop?"
    draft.fill(message)
    page.keyboard.press("Alt+Tab")
    expect(page.locator(".is-front")).to_have_attribute("data-app", "inbox")
    expect(page.get_by_label("Mailbox folder")).to_have_value("sent")
    page.keyboard.press("Meta+Tab")
    expect(draft).to_be_focused()
    expect(draft).to_have_value(message)
    page.locator(".is-front .desk-compose button").click()
    expect(page.locator(".is-front .desk-messages")).to_contain_text("check the ticket")
    open_app(page, "self")
    page.locator(".is-front .desk-row").filter(has_text="Annual leave").click()
    submit(page, "Submit request", days=2, start="2027-05-04", leave_type="Annual leave")
    expect(page.locator(".is-front .desk-reading")).to_contain_text("Waiting for")
    review(page, 1)
    open_app(page, "calendar")
    page.locator(".is-front .desk-row").filter(has_text="Leave · Jamie").click()
    expect(page.locator(".is-front .desk-reading")).to_contain_text("Booked")
    screenshot(page, "office-calendar")
    open_app(page, "chat")
    page.locator(".conversation[data-thread=it]").click()
    expect(page.locator(".is-front .desk-messages")).to_contain_text("IT-101")
    screenshot(page, "office-conversation")
    open_app(page, "tasks")
    page.locator(".is-front .desk-row").filter(has_text="Confirm account access").click()
    page.locator(".is-front .desk-detail .desk-record").click()
    expect(page.locator(".is-front .desk-reading")).to_contain_text("Overdue")
    expect(page.locator(".is-front .desk-reading")).to_contain_text("Laptop and account setup")
    screenshot(page, "assignment")
    review(page, 2)
    open_app(page, "chat")
    page.locator(".conversation[data-thread=manager]").click()
    expect(page.locator(".is-front .desk-messages")).to_contain_text("give me a new ETA")
    screenshot(page, "manager-check-in")
    for day in range(3, 6):
        review(page, day)
    expect(page.locator("#eodCoaching")).to_contain_text("greeting")
    screenshot(page, "coaching")


def hr_conversation(page):
    open_app(page, "conduct")
    expect(page.locator(".is-front .desk-reading")).to_contain_text("Colleague-visible profanity")
    open_app(page, "chat")
    page.locator(".conversation[data-thread=teammate]").click()
    page.locator(".is-front .desk-compose textarea").fill("Damn, the report has the wrong date.")
    page.locator(".is-front .desk-compose button").click()
    expect(page.locator(".is-front .desk-messages")).to_contain_text("wrong date")
    expect(page.locator("#incoming .notice").first).to_be_visible()
    open_app(page, "tasks")
    page.locator("#bell").press("Enter")
    page.locator("#alertHistory .notice").filter(has_text="can we meet privately").first.press("Enter")
    expect(page.locator(".is-front")).to_have_attribute("data-app", "chat")
    expect(page.locator("[data-app=chat]")).to_have_count(1)
    expect(page.locator(".is-front .desk-messages")).to_contain_text("written warning")
    expect(page.locator("#tbrep")).to_contain_text("Note on File")
    screenshot(page, "hr-conversation")
    page.locator(".is-front .desk-messages .desk-record").filter(has_text="Private meeting").click()
    page.get_by_role("button", name="Accept invitation", exact=True).click()
    expect(page.locator(".is-front .desk-reading")).to_contain_text("Accepted")
    page.locator(".is-front .desk-reading .desk-record").filter(has_text="Written warning").click()
    submit(page, "Respond to HR", statement="I made a mistake and will keep future feedback factual.")
    expect(page.locator(".is-front .desk-reading")).to_contain_text("Response recorded")


if __name__ == "__main__":
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        with desktop(browser, "accountant") as page:
            office(page)
        with desktop(browser, "cybersecurity") as page:
            hr_conversation(page)
        browser.close()
    print("PASS · Chromium office journey from signup to day five")
