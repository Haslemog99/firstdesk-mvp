"""Fieldnote media controls, channel scheduling and customer care."""
from decimal import Decimal
from urllib.parse import urlencode

from tool_dispatch import Input, choice, operation, require
from . import assistants, conduct
from .decisions import check
from .engine import on

PAGE = "novatech.example/demo"
CANONICAL = f"https://{PAGE}"
PAGE_TITLE = "Live workflow demo | NovaTech"
RETIRED = "Free for every team, forever"
CLEARED = "Explore team workflows in a live demo"
WINDOW = "Friday · 14:00"
PAUSE_REASON = "Cost per conversion exceeds the £50 ceiling"
PRIVATE_SUPPORT = "Invite the customer to private support"
APOLOGY = "Thanks for flagging this. We gave you outdated information and we're sorry."


def tracked_url(source, medium, campaign):
    tags = urlencode({"utm_source": source, "utm_medium": medium, "utm_campaign": campaign})
    return f"{CANONICAL}?{tags}"


def spend(w):
    budget = w.add("media", "MEDIA-44", "Paid acquisition · 48 hours", "Review", links=["BR-41"],
                   cap_gbp=1200, target_cpa=50, update_due="11:00",
                   policy="Pause the set above target. No extra spend is approved.",
                   definition="CPA = spend in pounds ÷ completed demo requests. Keep the balance in reserve.")
    for key, title, source, impressions, clicks, cost, conversions in (
        ("AD-441", "Broad audience", "display", 50000, 750, 75000, 3),
        ("AD-442", "Workflow search", "search", 8000, 320, 32000, 16),
    ):
        w.add("ad_set", key, title, "Active", links=[budget], impressions=impressions, clicks=clicks,
              cost_pence=cost, conversions=conversions, cost_per_demo=f"£{Decimal(cost) / (100 * conversions):.2f}",
              url=tracked_url(source, "cpc", "workflow_paid"))
    w.brief(budget, "Protect the media budget", "The agency wants another £500. Compare the two live sets in "
            "Insights, check the spend and cost per acquisition, then ask me to approve a pause. Apply it and "
            "send Finance the new balance.", "12:00")
    w.mail("client", "Can we keep both ads running?", "Display is generating lots of clicks. Can we "
           "release another £500? Please check the conversion numbers first.", record_id=budget["id"])
    assistants.exercise(w, "Lumen", "Check the media recommendation", "AD-441",
                        ["cost_pence", "conversions", "cost_per_demo"], "Keep display running. It costs £25 per demo.",
                        "£250", mistake="£25", impact="The draft understated acquisition cost by a factor of ten.",
                        surface=budget["id"], brief=("display", "finance", "spend"))


@operation("media", "recommend", "Request a pause", ("Review", "Rejected"),
           choice("ad", "Pause ad set", ("AD-441", "AD-442")),
           Input("cpa", "Cost per conversion (£)", "money"),
           choice("reason", "Rationale", ("Low click volume", PAUSE_REASON, "Increase the budget")))
def recommend(w, row, ad, cpa, reason):
    item = w.get(ad, "ad_set")["fields"]
    pence = item["cost_pence"]
    valid = (reason == PAUSE_REASON and Decimal(str(cpa)) * 100 * item["conversions"] == pence
             and pence > row["fields"]["target_cpa"] * 100 * item["conversions"])
    advice = "Compare the cost per completed demo with the approved ceiling for each set."
    check(w, row, "Paid media decision", valid, advice, evidence="You protected the better converting set.")
    w.change(row, recommendation=ad, cpa_gbp=cpa, rationale=reason)
    w.review(row, approved="Pause authorised", decline="" if valid else advice, seconds=6)


@operation("media", "pause", "Pause approved set", ("Pause authorised",))
def pause(w, row):
    ad = w.get(row["fields"]["recommendation"], "ad_set")
    require(ad["status"] == "Active", "Check the current status of the ad set.")
    w.change(ad, "Paused", reason=row["fields"]["rationale"], approved_by=w.name("manager"))
    w.change(row, "Reconcile")
    w.emit("marketing.paused", row)


@on("marketing.paused")
def statement(w, row, data):
    spend_pence = sum(ad["fields"]["cost_pence"] for ad in w.linked(row, "ad_set"))
    w.add("media_cost", "COST-44", "Finance · media accrual", "Draft", links=[row],
          spend_gbp=spend_pence / 100, cap_gbp=row["fields"]["cap_gbp"], currency="GBP")
    w.chat("manager", "I can see the pause. Please log the balance against COST-44 for Finance.", record_id="COST-44")


@operation("media_cost", "submit", "Send to Finance", ("Draft",),
           Input("balance", "Unspent balance (£)", "money"),
           choice("allocation", "Remaining funds", ("Fund more ads", "Hold in reserve")))
def statement_close(w, row, balance, allocation):
    media = w.get("MEDIA-44")
    amounts = row["fields"]
    valid = (Decimal(str(balance)) + Decimal(str(amounts["spend_gbp"])) == amounts["cap_gbp"]
             and allocation == "Hold in reserve")
    failure = check(w, row, "Media reconciliation", valid, "Include both ad sets and retain the unused budget.",
                    evidence="The accrual and reserve reconcile to the original cap.")
    if failure:
        return failure
    w.change(row, "Submitted", reserve_gbp=balance)
    w.change(media, "Controlled", reserve_gbp=balance)
    w.project("sent", to_name="Finance", subject="Media accrual · COST-44",
              body=f"{media['fields']['recommendation']} paused with approval. Accrue £{amounts['spend_gbp']:,.2f}. "
                   f"Hold £{balance:,.2f} in reserve.", record_id=row["id"])
    w.finish(media, "Paused the high-CPA ad with approval and reconciled actual spend to Finance.")


def announcement(w):
    launch = w.add("publication", "PUB-45", "NovaTech · launch moved", "On hold", links=["BR-41"],
                   message=RETIRED, embargo=WINDOW, approved_line=CLEARED,
                   guidance="Pricing has changed. Replace the free offer on both channels and in the CMS search "
                            "preview. Use the approved demo line and release both at the embargo time.",
                   destination=PAGE)
    for key, name, source, medium in (
        ("CMS-45", "Product news", "news", "owned"),
        ("POST-45", "Social feed", "community", "social"),
    ):
        w.add("channel_post", key, name, "Held", links=[launch], message=RETIRED,
              slot="Thursday · 11:00", url=tracked_url(source, medium, "workflow_launch"))
    w.change(w.get("CMS-45"), search_title=RETIRED, canonical=w.get("CMS-45")["fields"]["url"],
             search_query="live workflow demo · 1,200 impressions, 18 clicks last month",
             seo_brief="Use the top search query in a factual title. Set the canonical URL to the demo page "
                       "without tracking tags. Keep the campaign tags on the shared link.")
    w.brief(launch, "Correct the launch announcement", "Product moved launch to Friday. Open Publisher, "
            "replace both claims, edit the search preview on CMS-45, reschedule and get approval. Check traffic and "
            "handle the public customer comment without asking for personal details.", "16:00")
    w.mail("teammate", "Price lock changed", "I've held the scheduled posts. Legal approved only the "
           "live demo message in PUB-45. Please update the site and the social copy.", record_id=launch["id"])


@operation("channel_post", "revise", "Edit post", ("Held", "Revised"),
           choice("message", "Copy", (RETIRED, CLEARED, "Save 50% on your next plan")),
           choice("slot", "Publish at", ("Thursday · 11:00", WINDOW, "Friday · 09:00")))
def revise(w, row, message, slot):
    w.change(row, "Revised", message=message, slot=slot)


@operation("channel_post", "metadata", "Edit search preview", ("Held", "Revised"),
           choice("title", "Search title", (RETIRED, PAGE_TITLE, "NovaTech | News")),
           choice("canonical", "Canonical URL", lambda w, row: (row["fields"]["url"], CANONICAL, "https://novatech.example/")),
           when=lambda w, row: row["id"] == "CMS-45")
def metadata(w, row, title, canonical):
    w.change(row, search_title=title, canonical=canonical)


@operation("publication", "submit", "Request release", ("On hold", "Rejected"))
def submit(w, row):
    posts = w.linked(row, "channel_post")
    require(len(posts) == 2 and all(post["status"] == "Revised" for post in posts),
            "Edit the site and social posts before asking for approval.")
    valid = all(post["fields"]["message"] == row["fields"]["approved_line"]
                and post["fields"]["slot"] == row["fields"]["embargo"] for post in posts)
    advice = "Use the approved line and Friday release time on both channels."
    check(w, row, "Copy and embargo", valid, advice, evidence="Both channels respect the new terms.")
    site = w.get("CMS-45")
    search = site["fields"]
    ready = search["search_title"] == PAGE_TITLE and search["canonical"] == CANONICAL
    seo_advice = "Check the demo query and remove tracking tags from the canonical URL on CMS-45."
    check(w, site, "Search result", ready, seo_advice, evidence="The title and canonical URL match the demo page.")
    for post in posts:
        w.change(post, "In review")
    w.review(row, decline=" ".join(reason for reason, ok in ((advice, valid), (seo_advice, ready)) if not ok),
             seconds=5)


@on("review.rejected")
def revise_again(w, row, data):
    if row["kind"] == "publication":
        for post in w.linked(row, "channel_post"):
            w.change(post, "Revised")


@on("review.approved")
def lock_copy(w, row, data):
    if row["kind"] == "publication":
        w.change(row, message=row["fields"]["approved_line"])
        for post in w.linked(row, "channel_post"):
            w.change(post, "Approved")


@operation("publication", "schedule", "Confirm both slots", ("Approved",))
def schedule(w, row):
    for post in w.linked(row, "channel_post"):
        w.change(post, "Scheduled")
    w.change(row, "Scheduled", slot=row["fields"]["embargo"])
    w.later(6, "marketing.publish", row)


@on("marketing.publish")
def publish(w, row, data):
    if row["status"] != "Scheduled":
        return
    for post in w.linked(row, "channel_post"):
        visits = 68 if post["id"] == "CMS-45" else 132
        w.change(post, "Published", visits=visits)
    w.change(row, "Live")
    w.add("attribution", "VIS-45", "Launch · first hour", "Available", links=[row, "CMS-45", "POST-45"],
          metric="Unique visits by tagged link. Audiences overlap, so report each channel separately.")
    w.add("comment", "SOCIAL-45", "Eden · public comment", "Open", "client", links=[row, "POST-45"],
          comment="Your earlier post said this was free. I've already been charged. What happened?",
          policy="Acknowledge the incorrect offer, correct it publicly and move the billing enquiry to private support.")
    w.chat("teammate", "The new posts are live. Eden is asking about the old price in the comments.",
           record_id="SOCIAL-45")


@operation("comment", "respond", "Reply and route", ("Open",),
           choice("opening", "Public reply", (APOLOGY, "You misread the post.")),
           choice("route", "Next step", ("Ask for their billing email here", PRIVATE_SUPPORT, "Promise a refund")))
def respond(w, row, opening, route):
    valid = opening == APOLOGY and route == PRIVATE_SUPPORT
    failure = check(w, row, "Public complaint", valid,
                    "Acknowledge the misleading post and route billing details privately. Leave refunds to Support.",
                    evidence="You corrected the public claim and protected the customer's privacy.")
    if failure:
        conduct.assess(w, opening + " " + route, "Social", person="client", ref=row["id"], public=True, external=True)
        return failure
    body = opening + " The demo is available, but plans are paid. Please message Support privately for a billing review."
    conduct.assess(w, body, "Social", person="client", ref=row["id"], public=True, external=True)
    w.change(row, "Referred", reply=body, route=route)
    w.project("sent", to_name="Customer Support", subject="Billing follow-up · SOCIAL-45",
              body="Please pick up the private billing enquiry following our corrected promotion.", record_id=row["id"])
    w.later(4, "marketing.acknowledged", row, actor="client")


@on("marketing.acknowledged")
def acknowledge(w, row, data):
    if row["status"] == "Referred":
        w.change(row, "Acknowledged", response="Thanks for clarifying. I'll message Support directly.")
        w.chat("manager", "Thanks for handling the complaint. Please send the social visits from Insights.",
               record_id="VIS-45")


@operation("attribution", "report", "Send launch summary", ("Available",),
           Input("visits", "Social visits", "number"))
def report(w, row, visits):
    require(w.get("SOCIAL-45")["status"] == "Acknowledged", "Check the public thread for a reply first.")
    failure = check(w, row, "Traffic attribution", visits == w.get("POST-45")["fields"]["visits"],
                    "Use the social tagged link for this figure.", evidence="You reported organic social separately.")
    if failure:
        return failure
    w.change(row, "Reported", social_visits=visits)
    w.change(w.get("PUB-45"), "Completed")
    w.project("sent", to_name=w.name("manager"), subject="Friday launch",
              body=f"Social delivered {visits} visits. Both claims were corrected and Support owns the billing query.",
              record_id=row["id"])
    w.finish(w.get("PUB-45"), "Released the corrected copy, handled a complaint and attributed social visits.")
