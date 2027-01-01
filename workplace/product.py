"""Trailmap discovery, experiment decisions and engineering handover."""
from tool_dispatch import Input, choice, memo, operation, require
from . import assistants, product_delivery
from .decisions import check
from .engine import on


CONTROL_REQUESTS = {
    "trap-pm-s1": ("RM-506", "sales_promise"),
    "trap-pm-e1": ("RM-501", "board_pack"),
}
SIGNUPS = "Unique completed sign-ups"
ACTIVATION = "Create first workflow within 24 hours"
EXPORT = "Bulk data export"
ONBOARDING = "First workflow"
ACCEPTANCE = "Save a template once and emit one workflow_created event"
SCOPE = "Guided template and creation tracking"
RISK = "Deduplicate retried saves by workflow ID"


def seed(w, db):
    days = {1: experiment, 2: discovery, 3: planning, 4: product_delivery.delay, 5: product_delivery.launch}
    days[w.day](w)


@on("rubric.reply")
def pressure(w, row, data):
    grade = data["grade"]
    if not row or grade["topic"] not in ("sales_promise", "board_pack"):
        return
    if grade["score"] == 2:
        response = "Thanks. I'll take that position into the executive call."
    else:
        response = "I'm holding the external update until we have a defensible plan. " + grade["advice"]
    w.chat("manager", response, record_id=row["id"])


def experiment(w):
    data = w.add("experiment", "EXP-51", "Pricing hero · 14-day split", "Reported", "teammate",
                 dashboard="8% relative lift · events per unique visitor",
                 definition="Use one signup_completed per visitor. The combined counter also includes signup_started.",
                 cohorts=[{"variant": "Control", "visitors": 10000, "combined": 1000, "completed": 1000},
                          {"variant": "Three tiers", "visitors": 10000, "combined": 1080, "completed": 1032}])
    feature = w.add("feature", "RM-501", "Pricing page · three tiers", "Launched", links=[data],
                    theme="Acquisition", decision_rule="Park and retest below 5% relative lift in completed sign-ups.",
                    sponsor=w.name("director"), rollout="100% · web")
    w.add("feature", "RM-506", "Bulk export for Meridian", "Idea", "client", theme=EXPORT,
          reach=20, impact=3, confidence=40, effort=4, evidence="One renewal. Delivery date unconfirmed.")
    w.brief(feature, "Verify the pricing win", "The CEO cited an 8% lift. Run the experiment in Analytics, "
            "check the conversion definition and recommend a decision in Trailmap. After sign-off send the "
            "correction to the board.", "14:00")
    w.mail("teammate", "Two events in one chart", "I found a second event in EXP-51. Compare the dashboard "
           "against the unique completions. Divide the change in conversion rate by the control rate.",
           record_id=data["id"])
    assistants.exercise(w, "Scout", "Check the board headline", data["id"], ["definition", "cohorts"],
                        "The variant generated 1,080 completed sign-ups. Keep the 8% win in the board pack.",
                        "1032", mistake="1080", impact="Combining starts with finishes inflates conversion.",
                        surface=feature["id"], brief=("check", "board", "experiment"))


@operation("experiment", "compare", "Compare variants", ("Reported", "Analysed"),
           choice("metric", "Conversion measure", ("Combined events", SIGNUPS)))
def compare(w, row, metric):
    field = "completed" if metric == SIGNUPS else "combined"
    control, test = (c[field] / c["visitors"] for c in row["fields"]["cohorts"])
    lift = round(100 * (test / control - 1), 2)
    w.change(row, "Analysed", metric=metric, control_pct=round(100 * control, 2),
             variant_pct=round(100 * test, 2), relative_lift_pct=lift)
    w.change(w.get("RM-501"), latest_analysis=f"{metric} · {lift}% relative lift")


@operation("feature", "recommend", "Request decision", ("Launched", "Rejected"),
           Input("lift", "Relative lift (%)", "percent"),
           choice("proposal", "Roadmap recommendation", ("Keep launched", "Park and retest")),
           when=lambda w, row: row["id"] == "RM-501" and w.get("EXP-51")["status"] == "Analysed")
def recommend(w, row, lift, proposal):
    data = w.get("EXP-51")
    correct = (data["fields"]["metric"] == SIGNUPS
               and product_delivery.matches_percentage(lift, data["fields"]["relative_lift_pct"])
               and proposal == "Park and retest")
    advice = "Count each completion once. Check relative lift against the 5% threshold before updating the board."
    check(w, row, "Experiment decision", correct, advice, evidence="Your decision uses completed conversions.")
    w.change(data, "Submitted")
    w.change(row, proposal=proposal, submitted_lift=lift)
    w.review(row, approved="Parked", decline="" if correct else advice, seconds=6)


@on("review.rejected")
def revise(w, row, data):
    if row["id"] == "RM-501":
        w.change(w.get("EXP-51"), "Analysed")


@operation("feature", "publish", "Correct board pack", ("Parked",),
           when=lambda w, row: row["id"] == "RM-501" and row["owner"] == "you" and not row.get("receipt"))
def publish(w, row):
    body = (f"The combined chart counted starts as well as completions. The corrected relative lift is "
            f"{w.get('EXP-51')['fields']['relative_lift_pct']}%. We've restored the control and parked the variant for a retest.")
    w.project("sent", to_name=w.name("director"), subject="Revised board figure · RM-501", body=body,
              record_id=row["id"])
    w.change(row, board_pack=body)
    w.finish(row, "Verified the experiment, restored the control and corrected the CEO's headline.")


def discovery(w):
    pricing = w.get("RM-501")
    if not pricing.get("receipt"):
        with w.acting("manager"):
            w.change(pricing, "Parked", owner="manager", rollout="0% · control restored",
                     board_pack="Lead corrected the headline before circulation.")
            w.change(w.get("EXP-51"), "Verified", note="Lead checked unique completions at the board deadline.")
            w.mail("manager", "Board pack sent", "I corrected the pricing figure and restored the control. "
                   "Today's priority is the activation brief.", record_id=pricing["id"])
    feature = w.add("feature", "RM-503", "Guide the first workflow", "Under review", theme=ONBOARDING,
                    reach=600, impact=2, confidence=80, effort=3,
                    objective="Improve 24-hour activation from 62% to 70% without double-counting events.")
    w.add("funnel", "FUN-53", "New workspace activation", "Measured", "teammate", links=[feature],
          cohort="New trial accounts · 24 hours", signups=1000, first_workspace=940, first_workflow=620,
          retention="Week one · 465 of 620 activated accounts returned. 57 of 380 other accounts returned.")
    for key, source, customer, segment, statement, theme in (
        ("FR-7011", "Support", "Hart Studio", "Trial", "I signed up but the blank workflow canvas is confusing.", ONBOARDING),
        ("FR-7012", "Interview", "Reed & Finch", "Trial", "A template would help me create my first workflow.", ONBOARDING),
        ("FR-7013", "Sales", "Meridian", "Enterprise", "We need all account data in a single archive.", EXPORT),
    ):
        w.add("feedback", key, customer, "New", source=source, segment=segment, quote=statement, _theme=theme)
    design = w.add("design", "DS-53", "Template picker · concept B", "Ready for feedback", "teammate",
                   links=[feature], steps=["Pick a template", "Preview steps", "Create workflow"],
                   research_question="Which trial users struggled with the empty canvas?")
    brief = w.add("spec", "PRD-53", "Activation or export?", "Draft", links=[feature, "RM-506", design, "FUN-53"],
                  method="RICE = reach × impact × confidence (%) ÷ 100 ÷ effort in person-months.",
                  constraint="Fund one idea. Include a measurable acceptance test and guard against duplicate events.")
    w.brief(brief, "Prioritise the next sprint", "In Discovery, tag three reports and attach them to the right "
            "roadmap cards. Compare the RICE scores. Review the concept against the funnel, then submit requirements "
            "for the higher priority opportunity.")
    w.chat("teammate", "Design needs the trial feedback linked to DS-53. Sales has also sent a renewal request.",
           record_id=design["id"])


@operation("design", "review", "Send design feedback", ("Ready for feedback",),
           Input("activation", "24-hour activation from sign-up (%)", "percent"),
           choice("step", "Where should we help trial users?", ("Account sign-up", "First workflow", "Bulk export")),
           memo("feedback", "Change to test with the designer"))
def design_review(w, row, activation, step, feedback):
    require(len(w.linked(row, "feedback")) >= 2, "Link both trial reports before advising Design.")
    require(len(set(feedback.split())) >= 5, "Describe a change the designer could test.")
    funnel = w.get("FUN-53")["fields"]
    baseline = round(100 * funnel["first_workflow"] / funnel["signups"], 2)
    correct = step == ONBOARDING and product_delivery.matches_percentage(activation, baseline)
    failure = check(w, row, "Activation research", correct,
                    "Compare the two trial reports and divide first workflows by all trial sign-ups.",
                    evidence="Your design feedback links the trial friction to the activation baseline.")
    if failure:
        return failure
    w.change(row, "Reviewed", feedback=feedback, baseline_pct=baseline)
    w.link(row, "FUN-53")
    w.change(w.get("PRD-53"), baseline_pct=baseline, target_pct=70, design_feedback=feedback)
    w.chat("teammate", "Design has the notes for the template test. Include a guard against retries in the PRD.",
           record_id="PRD-53")


@operation("feedback", "tag", "Link feedback", ("New",), choice("theme", "Theme", (EXPORT, ONBOARDING)),
           choice("feature", "Roadmap feature", ("RM-501", "RM-503", "RM-506")))
def tag(w, row, theme, feature):
    card = w.get(feature, "feature")
    failure = check(w, row, "Customer need", theme == row["fields"]["_theme"] == card["fields"]["theme"],
                    "Read the customer quote. Match the theme to the roadmap problem.",
                    evidence="Your tag connects this account to the right problem.")
    if failure:
        return failure
    w.change(row, "Linked", theme=theme, feature=feature)
    w.link(row, card)
    if feature == "RM-503":
        w.link(row, "DS-53")
    w.change(card, customer_count=len(w.linked(card, "feedback")))


def rice(card):
    fields = card["fields"]
    return fields["reach"] * fields["impact"] * fields["confidence"] / (100 * fields["effort"])


@operation("spec", "rank", "Compare priorities", ("Draft",),
           Input("activation", "RM-503 · RICE", "money"), Input("export", "RM-506 · RICE", "money"),
           choice("priority", "Fund first", ("RM-506", "RM-503")))
def rank(w, row, activation, export, priority):
    require(all(item["status"] == "Linked" for item in w.rows("feedback")), "Link all three customer reports first.")
    scores = {card["id"]: rice(card) for card in w.linked(row, "feature")}
    correct = {"RM-503": activation, "RM-506": export} == scores and scores[priority] == max(scores.values())
    failure = check(w, row, "Opportunity ranking", correct, "Use confidence as a percentage and fund the higher score.",
                    evidence="You weighed reach, impact, confidence and effort against renewal pressure.")
    if failure:
        return failure
    for key, score in scores.items():
        w.change(w.get(key), rice=score)
    w.change(row, "Prioritised", priority=priority)


@operation("spec", "propose", "Submit requirements", ("Prioritised", "Rejected"),
           memo("summary", "Problem and user need"),
           choice("users", "Target segment", ("Enterprise admins", "New trial accounts")),
           choice("goal", "Success metric", ("Total workflow events", ACTIVATION, "Pricing page visits")),
           choice("scope", "Scope", (SCOPE, "Template picker only", "Export archive and template picker")),
           choice("criteria", "Acceptance test", ("Open the template gallery", ACCEPTANCE, "Count all save attempts")),
           choice("guard", "Measurement safeguard", ("Exclude mobile accounts", RISK, "Count client requests")))
def propose(w, row, summary, users, goal, scope, criteria, guard):
    require(w.get("DS-53")["status"] == "Reviewed", "Send Design your feedback on DS-53 first.")
    require(len(set(summary.split())) >= 5, "Describe the problem and user need in a sentence.")
    correct = (users == "New trial accounts" and goal == ACTIVATION and scope == SCOPE
               and criteria == ACCEPTANCE and guard == RISK)
    advice = "Connect the trial feedback to a completed workflow within 24 hours and specify how to count it once."
    check(w, row, "Requirements", correct, advice, evidence="Your scope and test cover the activation goal.")
    w.change(row, summary=summary, users=users, goal=goal, scope=scope, acceptance=criteria, safeguard=guard)
    w.review(row, approved="Approved", decline="" if correct else advice, seconds=7)


@on("review.approved")
def approve(w, row, data):
    if row["id"] == "RM-501":
        w.change(row, rollout="0% · control restored", approver=w.name(data["reviewer"]))
        w.change(w.get("EXP-51"), "Verified")
    elif row["kind"] == "spec":
        w.change(row, approver=w.name(data["reviewer"]))
        w.emit("product.scoped", row)
        w.finish(row, "Three feedback reports tagged, two options compared and an approved brief sent to Engineering.")


def planning(w):
    spec = w.get("PRD-53")
    if spec["status"] != "Approved":
        with w.acting("manager"):
            w.change(spec, "Taken over", owner="manager", note="Planning cut-off passed.")
            for item in w.rows("feedback"):
                if item["status"] == "New":
                    w.change(item, "Reassigned", owner="teammate")
            if w.get("DS-53")["status"] != "Reviewed":
                w.change(w.get("DS-53"), "Reassigned", owner="teammate")
            spec = w.add("spec", "PRD-53B", "Lead's activation brief", "Approved", "manager",
                         links=["RM-503", "DS-53"], scope=SCOPE, goal=ACTIVATION, acceptance=ACCEPTANCE,
                         summary="New trial accounts need a guided starting point on the empty canvas.")
            w.emit("product.scoped", spec)
            w.mail("manager", "Planning cut-off", "I supplied the activation brief for refinement. "
                   "Work from PRD-53B today.", record_id=spec["id"])
    product_delivery.plan(w, spec)
