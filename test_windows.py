"""Desktop controls, persisted geometry and concurrent apps in Chromium."""
import os

from playwright.sync_api import expect, sync_playwright

from career_browser import audit_screen, record
from test_desktop import desktop, open_app, review, screenshot


def drag(page, handle, dx, dy):
    bounds = handle.bounding_box()
    x = bounds["x"] + min(80, bounds["width"] / 2)
    y = bounds["y"] + bounds["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + dx, y + dy, steps=6)
    page.mouse.up()


def position(page, frame, x, y, width, height):
    previous = frame.bounding_box()
    drag(page, frame.locator(".os-grip.se"), width - previous["width"], height - previous["height"])
    drag(page, frame.locator(".os-caption"), x - previous["x"], y - previous["y"])
    assert frame.bounding_box() == {"x": x, "y": y, "width": width, "height": height}, frame.bounding_box()


def touch_and_corners(page):
    mail = page.locator("[data-app=inbox]")
    caption = mail.locator(".os-caption")
    touch = page.context.new_cdp_session(page)

    def swipe(handle, dx, dy):
        rect = handle.bounding_box()
        x = rect["x"] + min(80, rect["width"] / 2)
        y = rect["y"] + rect["height"] / 2
        touch.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]})
        touch.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x + dx, "y": y + dy}]})
        touch.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})

    original = mail.bounding_box()
    swipe(caption, 52, 24)
    assert mail.bounding_box() == {**original, "x": original["x"] + 52, "y": original["y"] + 24}
    swipe(mail.locator(".os-grip.se"), -90, -70)
    assert mail.bounding_box()["width"] == original["width"] - 90
    assert mail.bounding_box()["height"] == original["height"] - 70
    area = page.locator("#windows").bounding_box()
    width, height = area["width"], area["height"]
    for side in ("top-left", "top-right", "bottom-left", "bottom-right"):
        rect = caption.bounding_box()
        right = side.endswith("right")
        bottom = side.startswith("bottom")
        page.mouse.move(rect["x"] + 80, rect["y"] + 16)
        page.mouse.down()
        page.mouse.move(width - 4 if right else 4, height - 4 if bottom else 4, steps=5)
        preview = page.locator("#snapHint").bounding_box()
        page.mouse.up()
        expect(mail).to_have_attribute("data-mode", side)
        assert mail.bounding_box() == preview == {
            "x": width // 2 if right else 0, "y": height // 2 if bottom else 0,
            "width": width - width // 2 if right else width // 2,
            "height": height - height // 2 if bottom else height // 2,
        }
    mail.locator(".app-content").press("Alt+ArrowLeft")
    with page.expect_response("**/workspace/layout") as saved:
        page.keyboard.press("Alt+ArrowUp")
    assert saved.value.ok
    page.reload(wait_until="domcontentloaded")
    page.locator("[data-click=continueDesk]").click()
    expect(mail).to_have_attribute("data-mode", "top-left")


def minimized_conversation(page):
    open_app(page, "chat")
    chat = page.locator("[data-app=chat]")
    chat.get_by_role("button", name="Open in new window").click()
    team = page.locator("[data-app=direct-team]")
    team.locator("textarea").fill("One question for the team")
    team.get_by_label("Minimise").click()
    page.wait_for_function("() => !desk.windows.saveTimer && !desk.windows.saving")
    page.reload(wait_until="domcontentloaded")
    page.locator("[data-click=continueDesk]").click()
    expect(chat.locator("textarea")).to_have_value("One question for the team")
    expect(team).to_be_hidden()
    chat.locator("textarea").fill("Updated question for the team")
    chat.get_by_role("button", name="Open in new window").click()
    expect(team.locator("textarea")).to_have_value("Updated question for the team")
    team.get_by_label("Close", exact=True).click()


def independent_windows(page):
    mail = page.locator("[data-app=inbox]")
    front = page.locator(".os-window.is-front")
    messages = {}
    for index in (0, 1):
        open_app(page, "inbox")
        item = mail.locator(".desk-row").nth(index)
        subject = item.locator(".mail-subject").inner_text()
        item.click()
        mail.get_by_role("button", name="Open in new window").click()
        key = "message-" + item.get_attribute("data-id")
        expect(front).to_have_attribute("data-app", key)
        expect(front.locator("h2")).to_have_text(subject)
        messages[key] = subject
    assert len(messages) == 2

    drafts = {}
    for person, subject in (("manager", "Audit schedule"), ("it", "Device setup")):
        open_app(page, "inbox")
        mail.get_by_role("button", name="New email").click()
        editor = front.locator(".mail-editor")
        editor.locator("[name=person]").select_option(person)
        editor.locator("[name=subject]").fill(subject)
        editor.locator("textarea").fill("Please check " + subject)
        expect(front).to_have_attribute("aria-label", subject)
        drafts[front.get_attribute("data-app")] = (person, subject)
    assert len(drafts) == 2
    audit_screen(page)
    front.get_by_label("Minimise").click()
    for ref in ("DOC-01", "XL-01"):
        record(page, "files", ref)
        front.get_by_role("button", name="Open in new window").click()
        expect(front).to_have_attribute("data-app", "record-" + ref)
        expect(front.locator(".desk-ref").first).to_have_text(ref)
    for person in ("manager", "it"):
        open_app(page, "chat")
        front.locator(f".conversation[data-thread={person}]").click()
        front.get_by_role("button", name="Open in new window").click()
        expect(front).to_have_attribute("data-app", "direct-" + person)
        front.locator("textarea").fill("Hello " + person)
    expect(page.locator("[data-app=direct-manager] textarea")).to_have_value("Hello manager")
    expect(page.locator("[data-app=direct-it] textarea")).to_have_value("Hello it")
    page.wait_for_function("() => !desk.windows.saveTimer && !desk.windows.saving")
    page.reload(wait_until="domcontentloaded")
    page.locator("[data-click=continueDesk]").click()
    expect(front).to_have_attribute("data-app", "direct-it")
    expect(page.locator("[data-app^=direct-]")).to_have_count(2)
    expect(front.locator("textarea")).to_have_value("Hello it")
    expect(page.locator("[data-app=direct-manager] textarea")).to_have_value("Hello manager")
    front.locator("textarea").press("Enter")
    expect(front.locator(".desk-messages")).to_contain_text("Hello it")
    expect(front.locator("textarea")).to_have_value("")
    expect(page.locator("[data-app=direct-manager] textarea")).to_have_value("Hello manager")
    expect(page.locator("[data-app=direct-manager] .desk-messages")).not_to_contain_text("Hello it")
    for key, subject in messages.items():
        expect(page.locator(f"[data-app='{key}'] h2")).to_have_text(subject)
    for ref in ("DOC-01", "XL-01"):
        expect(page.locator(f"[data-app=record-{ref}] .desk-ref").first).to_have_text(ref)
    for key, (person, subject) in drafts.items():
        page.locator(f"#running [data-page='{key}']").press("Enter")
        expect(front.locator("[name=person]")).to_have_value(person)
        expect(front.locator("textarea")).to_have_value("Please check " + subject)
        front.get_by_role("button", name="Save draft").click()
        expect(page.locator(f"[data-app='{key}']")).to_have_count(0)
    open_app(page, "inbox")
    mail.get_by_label("Mailbox folder").select_option("drafts")
    for _, subject in drafts.values():
        mail.locator(".desk-row").filter(has_text=subject).press("Enter")
        mail.get_by_role("button", name="Edit draft").click()
        expect(front.locator("textarea")).to_have_value("Please check " + subject)
        front.locator("textarea").fill("Updated " + subject)
    expect(page.locator("[data-app^=draft-]")).to_have_count(2)
    front.locator("[name=subject]").press("Enter")
    expect(page.locator("[data-app^=draft-]")).to_have_count(1)
    expect(page.locator("[data-app^=draft-] textarea")).to_have_value("Updated Audit schedule")
    open_app(page, "inbox")
    mail.get_by_label("Mailbox folder").select_option("sent")
    expect(mail.locator(".desk-list")).to_contain_text("Updated Device setup")


def long_forward(page):
    open_app(page, "inbox")
    mail = page.locator("[data-app=inbox]")
    mail.get_by_role("button", name="New email").click()
    editor = page.locator(".is-front .mail-editor")
    subject = "Quarterly update " + "Q" * 163
    message = "a" * 1995 + " END."
    editor.locator("[name=subject]").fill(subject)
    editor.locator("textarea").fill(message)
    editor.get_by_role("button", name="Send", exact=True).click()
    expect(editor).to_have_count(0)
    open_app(page, "inbox")
    mail.get_by_label("Mailbox folder").select_option("sent")
    mail.locator(".desk-row").filter(has_text="Quarterly update").click()
    mail.get_by_role("button", name="Forward", exact=True).click()
    expect(editor).to_contain_text("2,000 characters")
    expect(editor.locator("[name=subject]")).to_have_value("Fwd: " + subject)
    assert editor.locator("textarea").input_value().endswith(message)
    editor.get_by_role("button", name="Send", exact=True).click()
    editor.locator("[name=subject]").fill("Fwd: Quarterly update")
    editor.get_by_role("button", name="Save draft").click()
    page.wait_for_function("() => !desk.windows.saveTimer && !desk.windows.saving")
    page.reload(wait_until="domcontentloaded")
    page.locator("[data-click=continueDesk]").click()
    expect(editor.locator("[name=subject]")).to_have_value("Fwd: Quarterly update")
    assert editor.locator("textarea").input_value().endswith(message)
    editor.locator("textarea").fill("Edited quote END.")
    expect(editor.locator("[role=alert]")).to_be_empty()
    page.wait_for_function("() => !desk.windows.saveTimer && !desk.windows.saving")
    page.reload(wait_until="domcontentloaded")
    page.locator("[data-click=continueDesk]").click()
    expect(editor.locator("textarea")).to_have_value("Edited quote END.")
    expect(editor.locator("[name=subject]")).to_have_value("Fwd: Quarterly update")
    editor.get_by_role("button", name="Send", exact=True).click()
    expect(editor).to_have_count(0)


def evidence_across_windows(page):
    open_app(page, "tasks")
    tasks = page.locator("[data-app=tasks]")
    tasks.locator("[data-id=t2]").click()
    evidence = tasks.get_by_label("Shared file", exact=True)
    evidence.select_option("DOC-01")
    evidence.focus()
    with page.expect_response("**/api/tasks"):
        page.evaluate("async () => { desk.loaded = 0; await desk.refresh(true); }")
    expect(evidence).to_be_focused()
    expect(evidence).to_have_value("DOC-01")
    open_app(page, "chat")
    page.locator(".conversation[data-thread=manager]").click()
    draft = page.locator("[data-app=chat] textarea")
    draft.fill("I'm reviewing the BAA gap before I escalate it.")
    for shortcut in ("Meta+ArrowLeft", "Alt+ArrowRight", "Alt+Shift+ArrowUp", "Meta+ArrowDown"):
        draft.press(shortcut)
        expect(page.locator("[data-app=chat]")).to_have_attribute("data-mode", "float")
        expect(draft).to_be_focused()
    channel = page.locator('.conversation[data-thread="#security-incidents"]')
    expect(channel).to_have_count(0)
    page.evaluate("""() => api.post('/api/slack/post', {
        channel: '#security-incidents', text: 'Please check the new incident.'
    })""")
    page.locator("#startKey").press("Enter")
    page.locator("#deskRefresh").click()
    expect(channel).to_be_visible()
    page.keyboard.press("Escape")
    expect(draft).to_have_value("I'm reviewing the BAA gap before I escalate it.")
    with page.expect_response("**/api/slack"):
        draft.press("Enter")
    expect(page.locator(".is-front .desk-messages")).to_contain_text("reviewing the BAA")
    channel.click()
    expect(page.locator(".is-front .desk-messages")).to_contain_text("Please check the new incident")
    open_app(page, "tasks")
    expect(evidence).to_have_value("DOC-01")
    tasks.locator("[data-id=t3]").click()
    expect(evidence).to_have_value("")


def next_day_notifications(page):
    badge = page.locator("#bell .app-counter")
    incoming = page.locator("#incoming .notice")
    briefing = "Day 2 priorities"
    expect(incoming).to_have_count(0)
    expect(badge).to_be_empty()
    page.set_viewport_size({"width": 1680, "height": 1000})
    position(page, page.locator("[data-app=inbox]"), 118, 43, 598, 501)
    open_app(page, "chat")
    position(page, page.locator("[data-app=chat]"), 166, 492, 545, 428)
    record(page, "audit", "TEST-101")
    position(page, page.locator("[data-app=audit]"), 651, 94, 974, 780)
    review(page, 1)
    expect(incoming.filter(has_text=briefing)).to_have_count(1)
    page.locator("#running [data-page=audit]").click()
    expect(page.locator(".os-window:visible")).to_have_count(3)
    page.mouse.move(26, 17)
    screenshot(page, "windows-notification")
    expect(incoming.filter(has_text=briefing)).to_be_visible()
    count = badge.inner_text()
    assert int(count) >= 1
    page.reload(wait_until="domcontentloaded")
    page.locator("[data-click=continueDesk]").click()
    expect(badge).to_have_text(count)
    expect(incoming).to_have_count(0)
    with page.expect_response("**/notifications/read"):
        page.locator("#bell").press("Enter")
    expect(badge).to_be_empty()
    history = page.locator("#alertHistory .notice").filter(has_text=briefing)
    expect(history).to_have_count(1)
    history.press("Enter")
    expect(page.locator(".is-front .desk-detail")).to_contain_text(briefing)
    page.locator("#bell").press("Enter")
    with page.expect_response("**/notifications/read"):
        page.locator("#clearAlerts").click()
    expect(history).to_have_count(0)
    page.reload(wait_until="domcontentloaded")
    page.locator("[data-click=continueDesk]").click()
    expect(page.locator(".is-front .app-content h1")).to_have_text("Postroom")
    page.locator("#bell").press("Enter")
    expect(page.locator("#alertHistory")).to_contain_text("All clear")
    expect(badge).to_be_empty()
    expect(incoming).to_have_count(0)


def legacy_switches(page):
    switches = []
    page.evaluate("""() => {
        const start = window.setInterval;
        const stop = window.clearInterval;
        window.queueTimers = new Set();
        window.setInterval = (fn, ms, ...args) => {
            const timer = start(fn, ms, ...args);
            if (ms === 30000) queueTimers.add(timer);
            return timer;
        };
        window.clearInterval = timer => {
            queueTimers.delete(timer);
            stop(timer);
        };
    }""")
    page.on("request", lambda req: switches.append(req.post_data_json)
            if req.url.endswith("/api/track") else None)
    for key in ("siem", "edr", "siem"):
        with page.expect_response("**/api/track") as tracked:
            open_app(page, key)
        assert tracked.value.ok
    page.evaluate("() => desk.refresh()")
    assert switches == [{"kind": "tool_switch", "ref": key} for key in ("siem", "edr", "siem")]
    queue = page.locator("[data-app=siem]")
    expect(queue.locator(".alert-row").first).to_be_visible()
    assert page.evaluate("queueTimers.size") == 1
    queue.get_by_label("Close", exact=True).press("Enter")
    assert page.evaluate("queueTimers.size") == 0


def legacy_text(page):
    probe = '<img src=x onerror="window.markupRan=true">'
    editor = {"name": "Project files", "tool_id": "project", "tool_type": "editor",
              "data": {"files": [{"name": probe, "content": probe}]}}
    terminal = {"name": "Shell", "tool_id": "shell", "tool_type": "terminal",
                "data": {"scrollback": [{"output": probe}]}}
    page.route("**/api/tools", lambda route: route.fulfill(json={"tools": [editor, terminal]}))
    page.route("**/api/tool/project", lambda route: route.fulfill(json={"tool": editor}))
    page.route("**/api/tool/shell", lambda route: route.fulfill(json={"tool": terminal}))
    page.evaluate("() => desk.refresh()")
    open_app(page, "tool-project")
    filename = page.locator(".gt-editor .files .f")
    expect(filename).to_have_text(probe)
    expect(filename).to_have_attribute("data-item", probe)
    expect(page.get_by_label("Source code")).to_have_value(probe)
    open_app(page, "tool-shell")
    expect(page.locator(".gt-term .scrl")).to_have_text(probe)
    expect(page.locator(".gt-body img, .gt-body [onerror]")).to_have_count(0)
    assert not page.evaluate("Boolean(window.markupRan)")


def reload_during_save(page):
    mail = page.locator("[data-app=inbox]")
    page.wait_for_function("() => !desk.windows.saveTimer && !desk.windows.saving")
    # Let the first write reach the server but delay delivery of its response.
    page.evaluate("""() => {
        const post = api.post;
        api.post = async (path, ...args) => {
            const result = await post.call(api, path, ...args);
            if (path !== '/api/workspace/layout') return result;
            api.post = post;
            window.layoutWritten = true;
            return new Promise(() => {});
        };
    }""")
    drag(page, mail.locator(".os-caption"), 40, 0)
    page.wait_for_function("() => window.layoutWritten")
    drag(page, mail.locator(".os-caption"), 24, 0)
    latest = mail.bounding_box()
    page.wait_for_function("() => !!desk.windows.pending && !desk.windows.saveTimer")
    with page.expect_response("**/workspace/layout") as saved:
        page.evaluate("window.dispatchEvent(new Event('pagehide'))")
    assert saved.value.ok
    page.reload(wait_until="domcontentloaded")
    page.locator("[data-click=continueDesk]").click()
    expect(mail).to_be_visible()
    assert mail.bounding_box() == latest


def controls(page):
    mail = page.locator("[data-app=inbox]")
    files = page.locator("[data-app=files]")
    expect(page.locator(".os-window")).to_have_count(1)
    expect(page.locator("#simClock")).to_be_visible()
    preview = mail.locator(".desk-row[aria-current=true]")
    expect(preview).to_have_class("desk-row unread")
    page.locator("#startKey").press("Enter")
    with page.expect_response("**/api/inbox"):
        page.locator("#deskRefresh").click()
    page.keyboard.press("Escape")
    expect(preview).to_have_class("desk-row unread")
    position(page, mail, 60, 80, 920, 560)
    page.locator("#startKey").press("Enter")
    expect(page.locator("#findApp")).to_be_focused()
    page.locator("#findApp").fill("Files")
    page.keyboard.press("Enter")
    expect(files.locator(".app-content")).to_be_focused()
    expect(page.locator("#running [data-page=files][data-open]")).to_have_attribute("aria-pressed", "true")
    mail.locator(".os-caption").click(position={"x": 30, "y": 18})
    expect(mail).to_have_class("os-window is-front")
    assert int(mail.evaluate("node => node.style.zIndex")) > int(files.evaluate("node => node.style.zIndex"))
    drag(page, mail.locator(".os-caption"), -138, 0)
    expect(mail).to_have_attribute("data-mode", "left")
    assert mail.bounding_box()["width"] == 720
    page.locator("#running [data-page=files]").click()
    page.keyboard.press("Alt+ArrowRight")
    expect(files).to_have_attribute("data-mode", "right")
    assert files.bounding_box()["x"] == 720
    files.get_by_label("Restore", exact=True).press("Enter")
    files.get_by_label("Maximise", exact=True).press("Enter")
    expect(files).to_have_attribute("data-mode", "max")
    assert files.bounding_box() == page.locator("#windows").bounding_box()
    page.keyboard.press("Alt+ArrowDown")
    start = files.bounding_box()
    page.keyboard.press("Control+Alt+ArrowLeft")
    page.keyboard.press("Shift+Alt+ArrowUp")
    assert files.bounding_box()["x"] == start["x"] - 24
    assert files.bounding_box()["height"] == start["height"] - 24
    files.get_by_label("Minimise").press("Enter")
    expect(files).to_be_hidden()
    expect(page.locator("#running [data-page=files][data-open]")).to_have_attribute("aria-pressed", "false")
    page.locator("#viewKey").press("Enter")
    page.locator("#switcher [data-key=files]").press("Enter")
    expect(files).to_be_visible()
    saved = files.bounding_box()
    with page.expect_response(lambda response: response.url.endswith("/workspace/layout") and
                              any(item["key"] == "files" and item["minimized"]
                                  for item in response.request.post_data_json["windows"])):
        files.get_by_label("Minimise").press("Enter")
    page.reload(wait_until="domcontentloaded")
    page.locator("[data-click=continueDesk]").click()
    expect(mail).to_have_attribute("data-mode", "left")
    expect(files).to_be_hidden()
    expect(files.locator(".app-content")).to_be_empty()
    page.locator("#running [data-page=files]").press("Enter")
    expect(files.locator("h1")).to_have_text("Files")
    assert files.bounding_box() == saved
    page.wait_for_function("() => !desk.windows.saveTimer && !desk.windows.saving")
    saves = []
    page.on("request", lambda req: saves.append(req.post_data_json)
            if req.url.endswith("/workspace/layout") else None)
    for key in ("inbox", "files", "inbox", "files"):
        page.locator(f"#running [data-page={key}]").press("Enter")
    page.wait_for_function("() => !desk.windows.saveTimer && !desk.windows.saving")
    assert not saves, "A burst returning to the saved order should skip the write"
    with page.expect_response("**/workspace/layout"):
        for _ in range(3):
            page.keyboard.press("Control+Alt+ArrowRight")
    assert len(saves) == 1 and saves[0]["windows"][-1]["x"] == saved["x"] + 72
    for ref, key, name in (("DOC-01", "docs", "Documents"), ("XL-01", "sheets", "Sheets")):
        files.locator(f".desk-row[data-id={ref}]").click()
        files.get_by_role("button", name="Open in " + name).click()
        expect(page.locator(".is-front")).to_have_attribute("data-app", key)
        expect(page.locator(".is-front .desk-reading .desk-ref").first).to_have_text(ref)
        page.locator("#running [data-page=files]").click()
    expect(page.locator(".os-window:visible")).to_have_count(4)
    files.get_by_label("Close", exact=True).press("Enter")
    expect(files).to_have_count(0)
    expect(page.locator("#running [data-page=files][data-open]")).to_have_count(0)
    page.locator("#showDesktop").click()
    expect(mail).to_be_hidden()
    page.locator("#shortcuts [data-page=calendar]").dblclick()
    expect(page.locator("[data-app=calendar]")).to_have_count(1)
    page.locator("#startKey").press("Enter")
    page.keyboard.press("Escape")
    expect(page.locator("#startKey")).to_be_focused()
    page.set_viewport_size({"width": 390, "height": 844})
    expect(page.locator(".is-front")).to_have_attribute("data-mode", "max")
    open_app(page, "inbox")
    expect(mail).to_be_visible()
    assert mail.bounding_box()["width"] == 390
    assert page.locator("#endShift").bounding_box()["x"] < 390
    audit_screen(page, "#workspace")


ROLES = {
    "cybersecurity": ("cases", "SOC-201"),
    "grc": ("audit", "TEST-101"),
    "accountant": ("bills", "AP-302"),
    "procurement": ("buying", "RQ-2401"),
    "developer": ("board", "BUG-301"),
    "pm": ("roadmap", "RM-501"),
    "marketing": ("campaigns", "EM-41"),
}


def simultaneous(page, career):
    page.set_viewport_size({"width": 1680, "height": 1000})
    app, ref = ROLES[career]
    mail = page.locator("[data-app=inbox]")
    related = mail.locator(".desk-row").filter(has_text=ref)
    if related.count():
        related.first.click()
    else:
        mail.locator(".desk-row").first.click()
    position(page, mail, 120, 34, 562, 498)
    open_app(page, "chat")
    page.locator(".conversation[data-thread=manager]").click()
    chat = page.locator("[data-app=chat]")
    update = f"I'm checking {ref} now. I'll send you my findings before the deadline."
    chat.locator("textarea").fill(update)
    position(page, chat, 160, 490, 554, 422)
    record(page, app, ref)
    frame = page.locator(f"[data-app={app}]")
    position(page, frame, 654, 96, 980, 792)
    expect(page.locator(".os-window:visible")).to_have_count(3)
    page.keyboard.press("Alt+Backquote")
    expect(page.locator(".is-front")).to_have_attribute("data-app", "chat")
    expect(chat.locator("textarea")).to_have_value(update)
    page.locator(f"#running [data-page={app}]").click()
    expect(frame.locator(".desk-reading .desk-ref").first).to_have_text(ref)
    page.mouse.move(30, 20)
    audit_screen(page, "#workspace")
    audit_screen(page, "#taskbar")
    screenshot(page, "windows-" + career)


if __name__ == "__main__":
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        with desktop(browser, "grc", has_touch=True) as page:
            touch_and_corners(page)
        with desktop(browser, "grc") as page:
            reload_during_save(page)
            controls(page)
        with desktop(browser, "grc") as page:
            minimized_conversation(page)
            independent_windows(page)
            long_forward(page)
        with desktop(browser, "grc") as page:
            evidence_across_windows(page)
        with desktop(browser, "grc") as page:
            next_day_notifications(page)
        for career in ROLES:
            with desktop(browser, career) as page:
                simultaneous(page, career)
                if career == "cybersecurity":
                    legacy_switches(page)
                    legacy_text(page)
        browser.close()
    print("PASS · Windows, keyboard, restoration, phone layout and simultaneous career tools")
