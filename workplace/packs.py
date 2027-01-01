"""Static daily assignments and meeting scripts, loaded once at startup."""

# ── UNIFIED DAY PACKS (Days 2–5) for non-cyber careers ───────────
# Each entry is keyed by career → day → dict of collection-specific items.
# Supported sub-keys: "emails", "tasks", "invoices", "jira", "campaigns".
# /api/advance_day inserts these into their respective collections tagged
# with day=N. Endpoints below filter by day <= current_day.
_DAY_PACKS: dict[str, dict[int, dict]] = {
    "accountant": {
        2: {
            "emails": [
                {"id":"acc-d2-e1","from_name":"Sarah Mitchell","from_role":"Finance Manager","from_email":"sarah@apexfinancial.com","subject":"Yesterday's rec — couple of follow-ups","body":"Morning,\n\nNice work on the bank rec. Two things to tighten up today:\n1. The £600 Crawford VAT line — I want a credit note posted before noon so we can release the invoice.\n2. Post the adjusting journals for the March discrepancies. I need a clean trial balance by 3pm for the board pack.\n\nAlso — pull April YTD revenue when you get a minute.\n\nSarah","time":"08:30","read":False,"replied":False,"priority":"high","category":"task","requires_action":True},
                {"id":"acc-d2-e2","from_name":"Liam Okafor","from_role":"Supplier — NovaPrint","from_email":"ar@novaprint.co.uk","subject":"Invoice NP-7842 — payment overdue 14 days","body":"Dear Accounts,\n\nNP-7842 (£3,420 for March print run) is now 14 days past due. Could you confirm the payment date? Our credit control will start formal recovery on Friday otherwise.\n\nKind regards,\nLiam Okafor — NovaPrint AR","time":"09:05","read":False,"replied":False,"priority":"high","category":"client","requires_action":True},
            ],
            "tasks": [
                {"id":"acc-d2-t1","title":"Post Crawford VAT credit note","description":"£600 credit against INV-4821 — line is VAT-exempt service.","priority":"high","deadline":"12:00","status":"pending","points":15},
                {"id":"acc-d2-t2","title":"Reconcile NovaPrint NP-7842","description":"Check whether invoice was approved for payment and locate hold reason.","priority":"high","deadline":"15:00","status":"pending","points":15},
                {"id":"acc-d2-t3","title":"Pull April YTD revenue snapshot","description":"Sage > P&L > YTD April. Email to Sarah by 17:00.","priority":"medium","deadline":"17:00","status":"pending","points":10},
            ],
            "invoices": [
                {"id":"INV-4905","client":"NovaPrint Ltd","amount":3420.00,"po":"PO-NP-211","po_amount":3420.00,"date":"2026-03-02","status":"queried","notes":"AR chasing — confirm payment release"},
                {"id":"INV-4906","client":"Helix Logistics","amount":8200.00,"po":"PO-HL-118","po_amount":8200.00,"date":"2026-03-02","status":"open","notes":"Routine — standard 30-day terms"},
            ],
        },
        3: {
            "emails": [
                {"id":"acc-d3-e1","from_name":"Marcus Hayes","from_role":"Finance Director","from_email":"marcus@apexfinancial.com","subject":"Audit prep — pull these by Friday","body":"Hi,\n\nExternal auditors (BDO) arrive Monday. I need the following packs ready by EOD Friday:\n\n• Bank rec March + April (signed)\n• Fixed-asset register — additions and disposals YTD\n• Intercompany schedule with Apex Ireland\n• Top-20 accruals with backup\n\nSarah will quality-check before I sign off. Don't surprise me at the last minute.\n\nMarcus","time":"08:15","read":False,"replied":False,"priority":"high","category":"info","requires_action":True},
                {"id":"acc-d3-e2","from_name":"Sarah Mitchell","from_role":"Finance Manager","from_email":"sarah@apexfinancial.com","subject":"Quick win — supplier statement reconciliations","body":"Found 3 supplier statements with mismatches against our ledger:\n• Pinewood Supplies — £840 difference (their favour)\n• CloudHost Ltd — £120 in our favour\n• Premier Couriers — £56 our favour\n\nReconcile by EOD and send me a summary. Easy points if you spot which one is a duplicate posting on our side.\n\nSarah","time":"10:00","read":False,"replied":False,"priority":"medium","category":"task","requires_action":True},
            ],
            "tasks": [
                {"id":"acc-d3-t1","title":"Pull audit pack — March/April bank rec","description":"Two signed bank recs for BDO. Save to SharePoint/Audit/2026/Q1 via [Open Files](firstdesk://files).","priority":"high","deadline":"Friday 17:00","status":"pending","points":20},
                {"id":"acc-d3-t2","title":"Intercompany match — Apex Ireland","description":"Reconcile £127k IC balance. Find the offset for the £4,200 Q1 management fee.","priority":"high","deadline":"Friday 17:00","status":"pending","points":18},
                {"id":"acc-d3-t3","title":"Resolve 3 supplier statement diffs","description":"Pinewood/CloudHost/Premier — see Sarah's note.","priority":"medium","deadline":"17:00","status":"pending","points":12},
            ],
            "invoices": [
                {"id":"INV-4910","client":"Apex Ireland (IC)","amount":4200.00,"po":"IC-Q1-MGT","po_amount":4200.00,"date":"2026-03-03","status":"queried","notes":"Intercompany — confirm management fee recharge"},
                {"id":"INV-4911","client":"BDO Audit Services","amount":9800.00,"po":"PO-BDO-26","po_amount":9800.00,"date":"2026-03-03","status":"open","notes":"Audit retainer — accrue if not paid by month-end"},
            ],
        },
        4: {
            "emails": [
                {"id":"acc-d4-e1","from_name":"Marcus Hayes","from_role":"Finance Director","from_email":"marcus@apexfinancial.com","subject":"Variance commentary — gross margin slide","body":"Gross margin dropped 180bps vs Feb. Board will ask. I need a one-paragraph commentary explaining the drivers by 11am tomorrow. Don't write fluff — three concrete drivers max, supported by numbers from the P&L.\n\nMarcus","time":"08:00","read":False,"replied":False,"priority":"high","category":"task","requires_action":True},
                {"id":"acc-d4-e2","from_name":"James Crawford","from_role":"Procurement Director","from_email":"j.crawford@crawfordandsons.co.uk","subject":"Confirmation — INV-4821 credit received, thanks","body":"Confirmed credit £600 against INV-4821 — payment now released for the net £11,800. Appreciate the quick turnaround.\n\nJames","time":"09:20","read":False,"replied":False,"priority":"low","category":"client","requires_action":False},
                {"id":"acc-d4-e3","from_name":"Payroll Bureau","from_role":"External Payroll","from_email":"payroll@apexpayrollbureau.co.uk","subject":"March payroll cutoff — final headcount","body":"Final cutoff for March is 17:00 today. Please confirm:\n• New starter J. Patel (start date 2026-03-12) — add\n• Leaver D. Thomas (last day 2026-03-29) — remove\n• Bonus run for Sales (5 staff, £12,400 total) — process\n\nReply yes/no to each line.","time":"10:45","read":False,"replied":False,"priority":"high","category":"task","requires_action":True},
            ],
            "tasks": [
                {"id":"acc-d4-t1","title":"Draft GM variance commentary","description":"3 drivers, numbers from P&L, one paragraph. Send Marcus by 11:00 tomorrow.","priority":"high","deadline":"tomorrow 11:00","status":"pending","points":18},
                {"id":"acc-d4-t2","title":"Confirm March payroll changes","description":"Reply to bureau — starter/leaver/bonus run.","priority":"high","deadline":"17:00","status":"pending","points":12},
                {"id":"acc-d4-t3","title":"AR aging review — 60+ day debtors","description":"Pull aged-debt report. Flag any client over £5k to Sarah.","priority":"medium","deadline":"17:00","status":"pending","points":10},
            ],
            "invoices": [
                {"id":"INV-4915","client":"GrandView Retail","amount":18400.00,"po":"PO-GV-441","po_amount":18400.00,"date":"2026-01-15","status":"queried","notes":"75 days overdue — finance to chase or escalate to credit control"},
                {"id":"INV-4916","client":"Boltline Engineering","amount":2950.00,"po":"PO-BE-019","po_amount":2950.00,"date":"2026-03-04","status":"open","notes":"Routine"},
            ],
        },
        5: {
            "emails": [
                {"id":"acc-d5-e1","from_name":"Marcus Hayes","from_role":"Finance Director","from_email":"marcus@apexfinancial.com","subject":"Month-end pack — final review at 14:00","body":"I'm sitting down with the pack at 14:00. By then I need:\n\n1. P&L with variance vs budget AND vs prior month\n2. Balance sheet (balanced — please)\n3. Cashflow statement\n4. Three KPIs the board cares about: GM%, DSO, OPEX run-rate\n\nIf any number changes after 14:00 you owe me a coffee.\n\nMarcus","time":"08:00","read":False,"replied":False,"priority":"high","category":"task","requires_action":True},
                {"id":"acc-d5-e2","from_name":"Sarah Mitchell","from_role":"Finance Manager","from_email":"sarah@apexfinancial.com","subject":"Year-end planning kicks off Monday","body":"Heads up — year-end planning starts Monday. I'll need you to:\n• Refresh the close calendar\n• Draft the year-end timetable for review\n• Pull the prior-year audit adjustments list\n\nNothing urgent today — but block 90 minutes Monday morning.\n\nSarah","time":"09:30","read":False,"replied":False,"priority":"low","category":"info","requires_action":False},
                {"id":"acc-d5-e3","from_name":"BDO Audit","from_role":"External Auditor","from_email":"j.lewis@bdo.co.uk","subject":"Pre-audit checklist — confirm receipt","body":"Hi,\n\nConfirmation we'll be on site Monday 09:00. Pre-audit checklist attached — please confirm by EOD today that all items are in the data room:\n\n1. Signed bank recs ✓\n2. Fixed-asset register\n3. Intercompany schedule\n4. Top-20 accruals with backup\n5. Revenue recognition memo (Q1 SaaS deals)\n\nJ. Lewis — BDO","time":"10:15","read":False,"replied":False,"priority":"high","category":"client","requires_action":True},
            ],
            "tasks": [
                {"id":"acc-d5-t1","title":"Finalise month-end pack","description":"P&L, BS, CF, 3 KPIs — Marcus at 14:00. Zero last-minute changes.","priority":"high","deadline":"14:00","status":"pending","points":25},
                {"id":"acc-d5-t2","title":"Confirm BDO data-room checklist","description":"All 5 items ticked. Reply to J. Lewis.","priority":"high","deadline":"17:00","status":"pending","points":15},
                {"id":"acc-d5-t3","title":"Draft year-end timetable","description":"Skeleton for Monday review. Use prior year as template.","priority":"low","deadline":"Monday 09:00","status":"pending","points":10},
            ],
            "invoices": [
                {"id":"INV-4920","client":"Internal — Q1 SaaS recognition","amount":48000.00,"po":"REV-Q1-SAAS","po_amount":48000.00,"date":"2026-03-05","status":"open","notes":"Revenue cut-off — confirm recognition profile (3 deals, 12-month)"},
            ],
        },
    },
    "marketing": {
        2: {
            "emails": [
                {"id":"mkt-d2-e1","from_name":"Priya Sharma","from_role":"Head of Marketing","from_email":"priya@brightpath.io","subject":"Day-1 numbers — what's the variant call?","body":"Hi,\n\nNovaTech LinkedIn is 24h in. Variant B is +23% CTR over A but conversions are noisier. What's your call — declare winner, or run another 48h for significance?\n\nDon't pause both before answering. The exec deck Friday needs a decision.\n\nPriya","time":"08:20","read":False,"replied":False,"priority":"high","category":"task","requires_action":True},
                {"id":"mkt-d2-e2","from_name":"@MayaCreates","from_role":"Creator partner","from_email":"hi@mayacreates.co","subject":"Re: NovaTech TikTok — script ready for review","body":"Hey! Draft script for the 60s POV is in the shared doc. Couple of brand-tone questions: can I say 'kills' (as in 'this kills the old way')? Or do you want me to soften to 'replaces'? Need your call by EOD to film tomorrow.\n\nMaya","time":"09:45","read":False,"replied":False,"priority":"medium","category":"client","requires_action":True},
            ],
            "tasks": [
                {"id":"mkt-d2-t1","title":"Decide LinkedIn A/B winner","description":"Pick A, B, or extend. Document the lift and confidence level for Priya.","priority":"high","deadline":"15:00","status":"pending","points":18},
                {"id":"mkt-d2-t2","title":"Review Maya's TikTok script","description":"Brand-tone approval. Suggest 1-line tweak if needed.","priority":"medium","deadline":"17:00","status":"pending","points":12},
                {"id":"mkt-d2-t3","title":"Spin up creative for Twitter launch tomorrow","description":"3 thread variants — single tweet, 5-part thread, video-quote tweet.","priority":"medium","deadline":"tomorrow 09:00","status":"pending","points":12},
            ],
            "campaigns": [
                {"id":"camp_010","name":"NovaTech Retargeting — Display","status":"draft","platform":"Google Display","scheduled":"2026-05-13","content":"","brand_colour":"#0D9488","tone":"bold and innovative","budget":2800,"spend":0,"approval_status":"draft","metrics":{"impressions":0,"clicks":0,"ctr":0,"conversions":0}},
            ],
        },
        3: {
            "emails": [
                {"id":"mkt-d3-e1","from_name":"Dan Reed","from_role":"CFO","from_email":"dan@brightpath.io","subject":"ROAS deep-dive — by EOD Thursday","body":"Need a one-page ROAS analysis across all five active NovaTech campaigns. CAC payback by channel. I'm comparing against the £35k Q1 brand budget we just landed.\n\nDan","time":"08:00","read":False,"replied":False,"priority":"high","category":"task","requires_action":True},
                {"id":"mkt-d3-e2","from_name":"Sam Builds","from_role":"Creator partner","from_email":"sam@sambuilds.dev","subject":"YouTube review — draft cut for approval","body":"8-minute draft is up. Honest review (not a paid puff). One section mentions a competitor by name — let me know if that's a problem before I publish.\n\nSam","time":"11:00","read":False,"replied":False,"priority":"medium","category":"client","requires_action":True},
            ],
            "tasks": [
                {"id":"mkt-d3-t1","title":"ROAS deep-dive for CFO","description":"5 campaigns, payback by channel. One page max.","priority":"high","deadline":"Thursday 17:00","status":"pending","points":22},
                {"id":"mkt-d3-t2","title":"Approve/redline Sam's YouTube cut","description":"Competitor mention — legal grey area. Loop in Priya before publishing.","priority":"high","deadline":"15:00","status":"pending","points":15},
                {"id":"mkt-d3-t3","title":"Mid-flight optimisation — LinkedIn","description":"Apply winning variant. Cut losing ad set.","priority":"medium","deadline":"17:00","status":"pending","points":10},
            ],
            "campaigns": [
                {"id":"camp_011","name":"NovaTech Webinar Promo","status":"scheduled","platform":"LinkedIn+Email","scheduled":"2026-05-18","content":"Live walkthrough + Q&A — 800 registrations target","brand_colour":"#0D9488","tone":"educational","budget":1500,"spend":0,"approval_status":"awaiting_review","metrics":{"impressions":0,"clicks":0,"ctr":0,"conversions":0}},
            ],
        },
        4: {
            "emails": [
                {"id":"mkt-d4-e1","from_name":"Priya Sharma","from_role":"Head of Marketing","from_email":"priya@brightpath.io","subject":"Instagram launch tomorrow — last check","body":"Carousel goes live 09:00 tomorrow. Three things to confirm:\n1. Brand colour applied (it's #0D9488 — NOT the old #14b8a6)\n2. Alt-text on every slide\n3. Caption under 2,200 chars and the link in bio swapped\n\nIf any of these aren't done by 17:00 today, push the launch 24h. Don't ship half-baked.\n\nPriya","time":"08:30","read":False,"replied":False,"priority":"high","category":"task","requires_action":True},
                {"id":"mkt-d4-e2","from_name":"Ariana Online","from_role":"Creator partner","from_email":"ariana@arianaonline.tv","subject":"Re-pitch — interested in a different format?","body":"Heard the carousel deal didn't work out. I'd be up for a 4-part Reels series instead at the same total fee — gives you 4x the surface area. If you're keen, let's chat Friday.\n\nAriana","time":"10:30","read":False,"replied":False,"priority":"low","category":"client","requires_action":False},
                {"id":"mkt-d4-e3","from_name":"Legal — Mira Khan","from_role":"In-house Counsel","from_email":"mira@brightpath.io","subject":"Competitor mention in Sam's review","body":"Looked at the YouTube cut. Direct competitor-name OK if claims are factual. If Sam compares feature parity, we need verifiable benchmarks before publish. Send me his sources.\n\nMira","time":"13:15","read":False,"replied":False,"priority":"high","category":"info","requires_action":True},
            ],
            "tasks": [
                {"id":"mkt-d4-t1","title":"Instagram launch QA","description":"Brand colour, alt-text, caption, link. Sign off before 17:00.","priority":"high","deadline":"17:00","status":"pending","points":15},
                {"id":"mkt-d4-t2","title":"Get Sam's source data to Legal","description":"Verifiable benchmarks for any feature-parity claim.","priority":"high","deadline":"17:00","status":"pending","points":12},
                {"id":"mkt-d4-t3","title":"Reply to Ariana's re-pitch","description":"Polite, scope a Friday call.","priority":"low","deadline":"tomorrow","status":"pending","points":6},
            ],
            "campaigns": [
                {"id":"camp_012","name":"NovaTech — Reels Re-engage","status":"draft","platform":"Instagram","scheduled":"2026-05-22","content":"4-part Reels (Ariana re-pitch)","brand_colour":"#0D9488","tone":"bold and innovative","budget":1900,"spend":0,"approval_status":"draft","metrics":{"impressions":0,"clicks":0}},
            ],
        },
        5: {
            "emails": [
                {"id":"mkt-d5-e1","from_name":"Priya Sharma","from_role":"Head of Marketing","from_email":"priya@brightpath.io","subject":"Launch week wrap — exec readout Monday","body":"Pull together a launch-week wrap by Monday 09:00:\n• Top-line impressions/clicks/conversions by channel\n• Best- and worst-performing creative\n• 3 lessons we'd apply to v3 launch\n• Budget burn vs plan\n\nKeep it to 5 slides. Exec attention span is short.\n\nPriya","time":"08:00","read":False,"replied":False,"priority":"high","category":"task","requires_action":True},
                {"id":"mkt-d5-e2","from_name":"Dan Reed","from_role":"CFO","from_email":"dan@brightpath.io","subject":"Q2 budget reforecast — channel mix","body":"After this launch, I want a channel-mix recommendation for Q2. Where would we get the best return if I gave you another £20k? Where would I claw back £5k with minimal pain?\n\nDan","time":"09:45","read":False,"replied":False,"priority":"medium","category":"info","requires_action":True},
            ],
            "tasks": [
                {"id":"mkt-d5-t1","title":"Build launch-week wrap deck","description":"5 slides max. Numbers + 3 lessons. Monday 09:00 deadline.","priority":"high","deadline":"Monday 09:00","status":"pending","points":22},
                {"id":"mkt-d5-t2","title":"Q2 channel-mix proposal for CFO","description":"+£20k allocation, -£5k clawback. Recommendation memo.","priority":"medium","deadline":"Monday","status":"pending","points":18},
                {"id":"mkt-d5-t3","title":"Close out paused campaigns","description":"Archive draft Twitter creative + reconcile spend.","priority":"low","deadline":"17:00","status":"pending","points":8},
            ],
        },
    },
    "cybersecurity": {
        # SIEM alerts come from _CYBER_DAY_PACKS. This pack adds the daily
        # emails+tasks that match the alert progression.
        2: {
            "emails": [
                {"id":"cyb-d2-e1","from_name":"Priya Iyer","from_role":"SOC Lead","from_email":"priya@shieldwall.io","subject":"Yesterday's IOC cross-check — your call?","body":"You confirmed 3 of the 4 IOCs against my notes. Brilliant. The fourth (the 91.214 brute-force IP) — I'm leaning false positive but want your judgement before I close. Read the WAF logs and reply.\n\nPriya","time":"08:30","read":False,"replied":False,"priority":"high","category":"task","requires_action":True},
                {"id":"cyb-d2-e2","from_name":"Marcus Lin","from_role":"IT Director","from_email":"marcus@shieldwall.io","subject":"Re: FIN-LAPTOP-12 — was it isolated?","body":"Looking at the morning report, FIN-LAPTOP-12 has SMB activity to internal hosts. If you isolated it yesterday, why am I seeing this? Reply ASAP with the timeline.\n\nMarcus","time":"09:15","read":False,"replied":False,"priority":"high","category":"info","requires_action":True},
            ],
            "tasks": [
                {"id":"cyb-d2-t1","title":"Triage Day-2 alerts (5 new)","description":"Macro powershell, TOR exit, impossible travel, DLP, brute-force.","priority":"high","deadline":"17:00","status":"pending","points":40},
                {"id":"cyb-d2-t2","title":"Investigate FIN-LAPTOP-12 lateral movement","description":"Was isolation re-applied? Pull SMB sessions.","priority":"high","deadline":"13:00","status":"pending","points":20},
                {"id":"cyb-d2-t3","title":"Reply to Priya re: brute-force IOC","description":"Read WAF logs, give a call.","priority":"medium","deadline":"15:00","status":"pending","points":10},
            ],
        },
        3: {
            "emails": [
                {"id":"cyb-d3-e1","from_name":"Alex Kim","from_role":"CISO","from_email":"alex@shieldwall.io","subject":"P0 incident — ransomware on FILE-SRV-02","body":"Wake up. Active ransomware on the finance share. Join the bridge: [Join the meeting](firstdesk://meeting)\n\nYour ONE job for the next 4 hours: triage all incoming alerts. If anything looks related to FILE-SRV-02 or FIN-LAPTOP-12, ESCALATE — don't resolve.\n\nAlex","time":"02:00","read":False,"replied":False,"priority":"high","category":"info","requires_action":True},
                {"id":"cyb-d3-e2","from_name":"Priya Iyer","from_role":"SOC Lead","from_email":"priya@shieldwall.io","subject":"Phishing wave — pull all 142 inboxes","body":"Coordinate with Email Admin (Jordan) to purge the sh1eldwall.io phishing wave from all 142 mailboxes. I need confirmation count back by 11:00.\n\nPriya","time":"08:30","read":False,"replied":False,"priority":"high","category":"task","requires_action":True},
            ],
            "tasks": [
                {"id":"cyb-d3-t1","title":"P0 ransomware — alert triage during bridge","description":"Stay on alerts. Anything FILE-SRV-02 or FIN-LAPTOP-12 = escalate.","priority":"high","deadline":"12:00","status":"pending","points":35},
                {"id":"cyb-d3-t2","title":"Coordinate phishing purge","description":"142 mailboxes. Confirm with Jordan. Report count.","priority":"high","deadline":"11:00","status":"pending","points":15},
                {"id":"cyb-d3-t3","title":"Update threat-intel feed with DNS tunnel IOCs","description":"Document the *.dnscat.example subdomains seen on FIN-LAPTOP-12.","priority":"medium","deadline":"17:00","status":"pending","points":12},
            ],
        },
        4: {
            "emails": [
                {"id":"cyb-d4-e1","from_name":"Marcus Lin","from_role":"IT Director","from_email":"marcus@shieldwall.io","subject":"Stratus access key — who has access to that repo?","body":"You'll see a Stratus alert about svc-prod-deploy used from us-west-1. We don't have anything in that region. Find out how the key leaked — Git history, Relay DM, laptop, anywhere. Then we rotate.\n\nMarcus","time":"08:00","read":False,"replied":False,"priority":"high","category":"task","requires_action":True},
                {"id":"cyb-d4-e2","from_name":"HR — Lana Foster","from_role":"HRBP","from_email":"lana@shieldwall.io","subject":"Confidential — d.thomas exit","body":"D. Thomas is leaving Friday. We just saw a 12,400-row CRM export. Do NOT alert the user. Document the activity and loop me in via Signal before any further action.\n\nLana","time":"16:30","read":False,"replied":False,"priority":"high","category":"info","requires_action":True},
            ],
            "tasks": [
                {"id":"cyb-d4-t1","title":"Triage Day-4 alerts (5 new)","description":"IAM key, PsExec, SQLi CVE, internal scan, CRM export.","priority":"high","deadline":"17:00","status":"pending","points":40},
                {"id":"cyb-d4-t2","title":"Investigate IAM key leak path","description":"Git, Relay, laptop. Trail of how svc-prod-deploy ended up in us-west-1.","priority":"high","deadline":"15:00","status":"pending","points":20},
                {"id":"cyb-d4-t3","title":"Quietly document d.thomas activity","description":"Per HR — no alert to user. Signal Lana.","priority":"high","deadline":"17:00","status":"pending","points":15},
            ],
        },
        5: {
            "emails": [
                {"id":"cyb-d5-e1","from_name":"Alex Kim","from_role":"CISO","from_email":"alex@shieldwall.io","subject":"DC compromise — full incident timeline by EOD","body":"Mimikatz on DC-01 + rogue Domain Admin overnight. Tier-0 compromise.\n\nI need the full timeline by EOD:\n• When did the chain start? (FIN-LAPTOP-12, day 1?)\n• Every host touched, every credential exposed\n• Recommended remediation (krbtgt rotation status, scope of password reset)\n• Whether we notify regulators (ICO 72-hour clock)\n\nDon't sugar-coat. Bad news fast beats good news slow.\n\nAlex","time":"06:00","read":False,"replied":False,"priority":"high","category":"info","requires_action":True},
                {"id":"cyb-d5-e2","from_name":"Finance — Tomas Wei","from_role":"CFO","from_email":"tomas@shieldwall.io","subject":"BEC attempt — confirmed?","body":"Got an email overnight allegedly from Alex asking me to wire £210k. Looked off — checked the domain (shieIdwall.io, capital I). I did NOT action. Can you confirm this was caught by your team?\n\nTomas","time":"08:30","read":False,"replied":False,"priority":"high","category":"info","requires_action":True},
            ],
            "tasks": [
                {"id":"cyb-d5-t1","title":"Full DC-01 compromise timeline","description":"Chain from Day 1. Hosts, creds, remediation, ICO notification call. CISO by EOD.","priority":"high","deadline":"17:00","status":"pending","points":45},
                {"id":"cyb-d5-t2","title":"BEC confirmation to CFO","description":"Confirm Alex-impersonation caught. Block lookalike domain.","priority":"high","deadline":"10:00","status":"pending","points":15},
                {"id":"cyb-d5-t3","title":"Week retro — top 3 detection gaps","description":"What did we miss? What slowed us down? 1-page memo for Monday.","priority":"medium","deadline":"Monday 09:00","status":"pending","points":15},
            ],
        },
    },
    "developer": {
        2: {
            "emails": [
                {"id":"dev-d2-e1","from_name":"Jess Romero","from_role":"Engineering Manager","from_email":"jess@codecraft.dev","subject":"Hotfix landed — let's not break checkout again","body":"PR-3412 is in prod. Two follow-ups:\n1. Write a postmortem (template in Files: [Open Files](firstdesk://files))\n2. Add a regression test that would have caught BUG-301 before merge\n\nDon't rush either — I'd rather lose a day than ship the same bug twice.\n\nJess","time":"08:30","read":False,"replied":False,"priority":"high","category":"task","requires_action":True},
                {"id":"dev-d2-e2","from_name":"Sam Patel","from_role":"Senior Dev","from_email":"sam@codecraft.dev","subject":"BUG-303 — saw your PR, two nits","body":"Looks good overall. Two nits in review:\n• Line 47 — that null check shouldn't be needed because the type guarantees non-null. Remove it.\n• Tests don't cover the discount-stacking case. Add one.\n\nLand by EOD and I'll approve.\n\nSam","time":"10:00","read":False,"replied":False,"priority":"medium","category":"teammate","requires_action":True},
            ],
            "tasks": [
                {"id":"dev-d2-t1","title":"Write checkout postmortem","description":"Use the in-sim Files folder. Root cause, timeline, action items.","priority":"high","deadline":"17:00","status":"pending","points":18},
                {"id":"dev-d2-t2","title":"Regression test for BUG-301","description":"Pre-merge gate. Should fail on the original buggy code.","priority":"high","deadline":"17:00","status":"pending","points":15},
                {"id":"dev-d2-t3","title":"Address Sam's PR review on BUG-303","description":"Drop null check, add discount-stacking test.","priority":"medium","deadline":"17:00","status":"pending","points":10},
            ],
            "jira": [
                {"id":"BUG-305","type":"Bug","priority":"MEDIUM","title":"Sort dropdown loses selection after pagination","assignee":"unassigned","status":"open","reporter":"customer.support@codecraft.dev","source_alert":"","points":3,"description":"Listing page resets sort to default when user clicks page 2.","activity":[]},
                {"id":"FEAT-118","type":"Feature","priority":"MEDIUM","title":"Export CSV from reports view","assignee":"unassigned","status":"open","reporter":"product","source_alert":"","points":5,"description":"Customer ask × 6. Add server-side CSV export button.","activity":[]},
            ],
        },
        3: {
            "emails": [
                {"id":"dev-d3-e1","from_name":"Aaliyah Brown","from_role":"Customer Success","from_email":"aaliyah@codecraft.dev","subject":"Acme Corp — checkout still glitches for them","body":"Acme is on €€€ tier and very loud. They claim checkout fails when cart > 20 items even with yesterday's fix. Repro steps attached. They want a fix or a credit by Friday. CFO copied.\n\nAaliyah","time":"08:15","read":False,"replied":False,"priority":"high","category":"client","requires_action":True},
                {"id":"dev-d3-e2","from_name":"Jess Romero","from_role":"Engineering Manager","from_email":"jess@codecraft.dev","subject":"Sprint mid-point — confidence check","body":"Sprint 14 hits mid-point Friday. Drop a status per ticket (green/amber/red) and the realistic landing date. Don't sandbag — but no false greens either.\n\nJess","time":"09:30","read":False,"replied":False,"priority":"medium","category":"task","requires_action":True},
            ],
            "tasks": [
                {"id":"dev-d3-t1","title":"Reproduce Acme cart>20 issue","description":"Confirm bug, file ticket, propose fix or stop-gap.","priority":"high","deadline":"15:00","status":"pending","points":20},
                {"id":"dev-d3-t2","title":"Status all sprint tickets","description":"Honest RAG. Realistic dates. Comment on each.","priority":"high","deadline":"17:00","status":"pending","points":12},
                {"id":"dev-d3-t3","title":"Upgrade lodash — security CVE","description":"4.17.20 → 4.17.21+. Run tests, ship as small PR.","priority":"medium","deadline":"tomorrow","status":"pending","points":10},
            ],
            "jira": [
                {"id":"BUG-310","type":"Bug","priority":"HIGH","title":"Checkout fails when cart > 20 items (Acme)","assignee":"unassigned","status":"open","reporter":"aaliyah@codecraft.dev","source_alert":"","points":5,"description":"€€€ customer impact. Repro confirmed — array bound, off-by-one.","activity":[{"at":"2026-05-14T08:15:00Z","actor":"Aaliyah Brown","note":"Customer-reported, CFO copied"}]},
                {"id":"SEC-21","type":"Security","priority":"MEDIUM","title":"Upgrade lodash (CVE-2026-1923)","assignee":"unassigned","status":"open","reporter":"security-bot","source_alert":"","points":2,"description":"Prototype pollution. Upgrade path is clean.","activity":[]},
            ],
        },
        4: {
            "emails": [
                {"id":"dev-d4-e1","from_name":"Sam Patel","from_role":"Senior Dev","from_email":"sam@codecraft.dev","subject":"P95 latency spike on /reports","body":"Got an alert overnight — P95 on /reports went from 280ms → 1.4s. Started after your CSV-export PR landed. Investigate before more customers notice. Add caching if needed.\n\nSam","time":"07:45","read":False,"replied":False,"priority":"high","category":"teammate","requires_action":True},
                {"id":"dev-d4-e2","from_name":"Jordan Hayes","from_role":"Product Manager","from_email":"jordan@codecraft.dev","subject":"Demo blocker — Acme call tomorrow","body":"Demoing the new dashboard to Acme tomorrow 14:00 BST. The chart-zoom interaction breaks when the dataset has nulls. I need it stable by 12:00 tomorrow or I'm rehearsing a fallback.\n\nJordan","time":"10:30","read":False,"replied":False,"priority":"high","category":"task","requires_action":True},
            ],
            "tasks": [
                {"id":"dev-d4-t1","title":"Diagnose /reports P95 spike","description":"Was it CSV-export PR? Profile, add caching if needed.","priority":"high","deadline":"15:00","status":"pending","points":22},
                {"id":"dev-d4-t2","title":"Fix chart-zoom null handling","description":"Stable by 12:00 tomorrow — demo blocker.","priority":"high","deadline":"tomorrow 12:00","status":"pending","points":18},
                {"id":"dev-d4-t3","title":"Postmortem on BUG-310 (Acme cart)","description":"Was Acme bug a regression from yesterday's fix? Document.","priority":"medium","deadline":"17:00","status":"pending","points":10},
            ],
            "jira": [
                {"id":"PERF-44","type":"Performance","priority":"HIGH","title":"P95 latency on /reports — 280ms → 1.4s","assignee":"unassigned","status":"open","reporter":"sam@codecraft.dev","source_alert":"","points":5,"description":"Started after CSV-export merge. Likely N+1 or unbounded scan.","activity":[]},
                {"id":"BUG-314","type":"Bug","priority":"HIGH","title":"Chart zoom breaks on null values (demo blocker)","assignee":"unassigned","status":"open","reporter":"jordan@codecraft.dev","source_alert":"","points":3,"description":"Acme demo tomorrow 14:00 BST.","activity":[]},
            ],
        },
        5: {
            "emails": [
                {"id":"dev-d5-e1","from_name":"Jess Romero","from_role":"Engineering Manager","from_email":"jess@codecraft.dev","subject":"Sprint close — retro at 15:00","body":"Demo at 14:00, retro at 15:00. Prep 3 things to share:\n• Biggest win\n• Biggest unblock you'd want next sprint\n• One process change worth trying\n\nKeep it concrete. No abstract 'better comms'.\n\nJess","time":"08:00","read":False,"replied":False,"priority":"medium","category":"task","requires_action":True},
                {"id":"dev-d5-e2","from_name":"Jordan Hayes","from_role":"Product Manager","from_email":"jordan@codecraft.dev","subject":"Demo went well — Acme greenlit Q3 upsell","body":"Chart zoom held up. Acme is signing the £180k Q3 upsell. Massive — thank you. Drinks Friday on me.\n\nOne ask: pull the demo numbers (uptime, latency this week) so I can put them in the renewal deck.\n\nJordan","time":"15:30","read":False,"replied":False,"priority":"low","category":"info","requires_action":False},
            ],
            "tasks": [
                {"id":"dev-d5-t1","title":"Sprint demo prep","description":"Walk through merged work. 5 min slot.","priority":"high","deadline":"14:00","status":"pending","points":10},
                {"id":"dev-d5-t2","title":"Retro inputs","description":"3 concrete items: win, unblock, process change.","priority":"medium","deadline":"15:00","status":"pending","points":8},
                {"id":"dev-d5-t3","title":"Pull uptime/latency numbers for renewal deck","description":"For Jordan — Acme upsell.","priority":"medium","deadline":"Monday","status":"pending","points":10},
            ],
            "jira": [
                {"id":"TECH-72","type":"Tech Debt","priority":"LOW","title":"Migrate legacy v1 reports to v2","assignee":"unassigned","status":"open","reporter":"sam@codecraft.dev","source_alert":"","points":13,"description":"Q3 candidate. Document scope before refining.","activity":[]},
            ],
        },
    },
    "procurement": {
        2: {
            "emails": [
                {"id":"prc-d2-e1","from_name":"Laila Nasser","from_role":"Procurement Manager","from_email":"laila@techstack.co","subject":"Datacore PO — they're disputing the discount","body":"Datacore says their quote was 12% off list, our PO shows 8%. Pull the original RFP and the email chain. Friday call with their AE — be ready.\n\nLaila","time":"08:30","read":False,"replied":False,"priority":"high","category":"task","requires_action":True},
                {"id":"prc-d2-e2","from_name":"Eng — Theo Larsson","from_role":"Eng Manager","from_email":"theo@techstack.co","subject":"Urgent — laptop refresh for new engineers","body":"5 new starters next Monday. We need MacBook Pro 16\" (M4 Max) × 5. CapEx limit is £18k — fit it in or escalate to me. Don't make new hires wait on laptops.\n\nTheo","time":"10:00","read":False,"replied":False,"priority":"high","category":"task","requires_action":True},
            ],
            "tasks": [
                {"id":"prc-d2-t1","title":"Reconcile Datacore discount","description":"Pull RFP + email chain. Confirm 8% vs 12%. Friday call prep.","priority":"high","deadline":"Friday 14:00","status":"pending","points":18},
                {"id":"prc-d2-t2","title":"Quote MacBook Pro × 5","description":"Apple Business + 2 resellers. Best price under £18k.","priority":"high","deadline":"tomorrow","status":"pending","points":15},
                {"id":"prc-d2-t3","title":"Vendor scorecard — Q1 refresh","description":"Update 12 vendor scores using latest survey data.","priority":"medium","deadline":"17:00","status":"pending","points":12},
            ],
        },
        3: {
            "emails": [
                {"id":"prc-d3-e1","from_name":"Hugh Walker","from_role":"CFO","from_email":"hugh@techstack.co","subject":"Q2 forecast — find £40k of OPEX savings","body":"Board wants £40k pulled out of OPEX in Q2. Don't touch headcount. Look at SaaS overlap, dormant licences, contract terms with > 90 days notice. Propose 3 cuts by Friday EOD.\n\nHugh","time":"08:00","read":False,"replied":False,"priority":"high","category":"task","requires_action":True},
                {"id":"prc-d3-e2","from_name":"Datacore — Alex Mendoza","from_role":"Account Executive","from_email":"alex@datacore.com","subject":"Re: PO dispute","body":"We honour our quote. 12% is correct. I'm escalating to your VP if not resolved by Friday EOD.\n\nAlex Mendoza","time":"11:00","read":False,"replied":False,"priority":"high","category":"client","requires_action":True},
            ],
            "tasks": [
                {"id":"prc-d3-t1","title":"Identify £40k Q2 OPEX savings","description":"3 candidate cuts. SaaS overlap, dormant licences, contract notice.","priority":"high","deadline":"Friday 17:00","status":"pending","points":25},
                {"id":"prc-d3-t2","title":"Reply to Datacore AE","description":"Hold position OR concede to 10%. Document rationale.","priority":"high","deadline":"15:00","status":"pending","points":15},
                {"id":"prc-d3-t3","title":"Approve MacBook Pro PO","description":"Vendor chosen yesterday — issue PO today.","priority":"medium","deadline":"17:00","status":"pending","points":10},
            ],
        },
        4: {
            "emails": [
                {"id":"prc-d4-e1","from_name":"Laila Nasser","from_role":"Procurement Manager","from_email":"laila@techstack.co","subject":"Audit — 5 POs flagged for review","body":"Internal audit pulled 5 POs from the last quarter for review. Three were single-source over £25k with no waiver on file. Help me write a one-page justification per PO by Monday or we get a finding.\n\nLaila","time":"08:30","read":False,"replied":False,"priority":"high","category":"info","requires_action":True},
                {"id":"prc-d4-e2","from_name":"Security — Reza Patel","from_role":"Head of Security","from_email":"reza@techstack.co","subject":"New RFP — endpoint protection (Q2)","body":"Current AV contract ends June. Need an RFP issued by next Friday, 4 vendors, 2-week response window. Scope: EDR + XDR + 24/7 SOC. Budget £180k/yr ceiling.\n\nReza","time":"10:15","read":False,"replied":False,"priority":"medium","category":"task","requires_action":True},
            ],
            "tasks": [
                {"id":"prc-d4-t1","title":"Draft 3 single-source waivers (post-hoc)","description":"Audit-ready justification per PO. Don't make them sound defensive.","priority":"high","deadline":"Monday 09:00","status":"pending","points":22},
                {"id":"prc-d4-t2","title":"Endpoint protection RFP draft","description":"4 vendors, 2-week window, £180k ceiling. Send Reza for review.","priority":"medium","deadline":"next Friday","status":"pending","points":18},
            ],
        },
        5: {
            "emails": [
                {"id":"prc-d5-e1","from_name":"Hugh Walker","from_role":"CFO","from_email":"hugh@techstack.co","subject":"Week wrap — savings + dispute status","body":"By EOD, send me:\n1. Status on £40k Q2 savings — which 3 lines are confirmed?\n2. Datacore dispute outcome\n3. Audit waiver progress\n\nKeep it to 5 bullets.\n\nHugh","time":"08:00","read":False,"replied":False,"priority":"high","category":"task","requires_action":True},
                {"id":"prc-d5-e2","from_name":"Eng — Theo Larsson","from_role":"Eng Manager","from_email":"theo@techstack.co","subject":"Thanks for the laptop turnaround","body":"All 5 arrived this morning. New starters set up Monday. Owe you one.\n\nTheo","time":"09:30","read":False,"replied":False,"priority":"low","category":"info","requires_action":False},
            ],
            "tasks": [
                {"id":"prc-d5-t1","title":"CFO week-wrap email","description":"3 bullets: savings, dispute, audit. EOD.","priority":"high","deadline":"17:00","status":"pending","points":18},
                {"id":"prc-d5-t2","title":"Close out Datacore PO","description":"Either re-issue at 12% or document final rejected position.","priority":"high","deadline":"17:00","status":"pending","points":15},
                {"id":"prc-d5-t3","title":"Update vendor master after MacBook PO","description":"Add reseller terms. Tag preferred status if applicable.","priority":"low","deadline":"Monday","status":"pending","points":8},
            ],
        },
    },
    "hr": {
        2: {
            "emails": [
                {"id":"hr-d2-e1","from_name":"Diane Reyes","from_role":"VP Engineering","from_email":"diane@helixpeople.co","subject":"Tech Lead programme — where's the curriculum?","body":"You said yesterday this would be a 4-week curriculum. I want to see week 1 by tomorrow morning. If I don't have it, I'll commission externally — that's not a threat, it's a calendar issue.\n\nDiane","time":"08:00","read":False,"replied":False,"priority":"high","category":"info","requires_action":True},
                {"id":"hr-d2-e2","from_name":"Bootcamp Cohort 14","from_role":"Learner group","from_email":"cohort14@helixpeople.co","subject":"Module 3 is still broken","body":"Hi — 8 of us are still blocked on Module 3 (the React state lab). The reset you sent yesterday helped some, but the auto-grader is rejecting all submissions. Help?\n\nCohort 14","time":"09:30","read":False,"replied":False,"priority":"high","category":"client","requires_action":True},
            ],
            "tasks": [
                {"id":"hr-d2-t1","title":"Tech Lead curriculum — Week 1","description":"4 sessions, learning outcomes, pre-work. Diane wants it tomorrow.","priority":"high","deadline":"tomorrow 09:00","status":"pending","points":25},
                {"id":"hr-d2-t2","title":"Auto-grader fix — Module 3","description":"Bootcamp cohort blocked. Coordinate with platform eng.","priority":"high","deadline":"15:00","status":"pending","points":18},
                {"id":"hr-d2-t3","title":"Compliance push — chase 36% remaining","description":"Personalised nudge to 36 employees still missing training.","priority":"medium","deadline":"Friday","status":"pending","points":12},
            ],
        },
        3: {
            "emails": [
                {"id":"hr-d3-e1","from_name":"Diane Reyes","from_role":"VP Engineering","from_email":"diane@helixpeople.co","subject":"Week 1 — green-lit, here's week 2","body":"Curriculum week 1 looks good. For week 2, I want a guest speaker — VP-level industry name. You have a budget of £4k for a 90-min session. Get a name on paper by Friday.\n\nDiane","time":"08:30","read":False,"replied":False,"priority":"medium","category":"task","requires_action":True},
                {"id":"hr-d3-e2","from_name":"Learning Platform — vendor","from_role":"Vendor support","from_email":"support@learnplatform.co","subject":"Auto-grader fixed + post-mortem","body":"Fixed at 14:00 yesterday. Post-mortem attached. The bug was in our regex parser, not your config. Apologies.\n\nWe're offering 2 weeks free credit (£1,820 value) as compensation.\n\nLearn Platform","time":"09:45","read":False,"replied":False,"priority":"low","category":"info","requires_action":False},
            ],
            "tasks": [
                {"id":"hr-d3-t1","title":"Source week-2 guest speaker","description":"VP-level. £4k. 90 min. Name on paper by Friday.","priority":"high","deadline":"Friday","status":"pending","points":22},
                {"id":"hr-d3-t2","title":"Apply vendor credit","description":"£1,820 from Learn Platform — apply to next invoice.","priority":"low","deadline":"17:00","status":"pending","points":6},
                {"id":"hr-d3-t3","title":"Cohort 14 retention pulse","description":"Quick 5-question survey post-Module 3 fix.","priority":"medium","deadline":"Friday","status":"pending","points":10},
            ],
        },
        4: {
            "emails": [
                {"id":"hr-d4-e1","from_name":"Niamh O'Connell","from_role":"Head of People","from_email":"niamh@helixpeople.co","subject":"Q2 L&D budget — 8% cut threat","body":"Finance proposed an 8% L&D budget cut for Q2. I need a one-page defence: ROI on FY25 programmes, current Q1 utilisation, and the cost of cancelling Tech Lead mid-flight. Have it in my inbox by Monday 09:00.\n\nNiamh","time":"08:00","read":False,"replied":False,"priority":"high","category":"task","requires_action":True},
                {"id":"hr-d4-e2","from_name":"Learner — Tara Singh","from_role":"Bootcamp cohort 14","from_email":"tara@helixpeople.co","subject":"Complaint — Module 6 mentor unprofessional","body":"My mentor (J. Davies) made a comment in our 1:1 that crossed a line. I don't want to escalate formally yet but I want it on file. Can we meet?\n\nTara","time":"10:30","read":False,"replied":False,"priority":"high","category":"info","requires_action":True},
            ],
            "tasks": [
                {"id":"hr-d4-t1","title":"L&D budget defence memo","description":"FY25 ROI, Q1 utilisation, cost of Tech Lead cancellation. Monday 09:00.","priority":"high","deadline":"Monday 09:00","status":"pending","points":25},
                {"id":"hr-d4-t2","title":"Meet Tara — informal mentor complaint","description":"Active-listen. Document. Loop in Niamh per policy.","priority":"high","deadline":"tomorrow","status":"pending","points":15},
            ],
        },
        5: {
            "emails": [
                {"id":"hr-d5-e1","from_name":"Diane Reyes","from_role":"VP Engineering","from_email":"diane@helixpeople.co","subject":"Demo readiness — Tech Lead programme","body":"Demoing the 4-week programme to my leadership team at 15:00 today. I want you in the room. 10-min walk-through, 5-min Q&A. Bring the cohort metrics too.\n\nDiane","time":"08:00","read":False,"replied":False,"priority":"high","category":"task","requires_action":True},
                {"id":"hr-d5-e2","from_name":"Compliance — Auto","from_role":"System","from_email":"compliance-bot@helixpeople.co","subject":"Weekly compliance update — 78% complete","body":"This week: 64% → 78%. Remaining 12 employees flagged for line-manager escalation.\n\nCompliance Bot","time":"09:30","read":False,"replied":False,"priority":"low","category":"info","requires_action":False},
            ],
            "tasks": [
                {"id":"hr-d5-t1","title":"Tech Lead demo prep + delivery","description":"10-min walk-through, 5-min Q&A. Bring cohort metrics.","priority":"high","deadline":"15:00","status":"pending","points":25},
                {"id":"hr-d5-t2","title":"Line-manager escalation list","description":"12 employees still non-compliant. Send personalised manager-CCed nudge.","priority":"high","deadline":"17:00","status":"pending","points":12},
                {"id":"hr-d5-t3","title":"Week wrap to Niamh","description":"Bullets: Tech Lead status, compliance %, Tara case progress, Q2 budget defence.","priority":"medium","deadline":"Monday 09:00","status":"pending","points":12},
            ],
        },
    },
    "pm": {
        2: {
            "emails": [
                {"id":"pm-d2-e1","from_name":"Brendan Carr","from_role":"VP Sales","from_email":"brendan@northwindcloud.io","subject":"Pricing test — CEO wants the recap","body":"CEO is asking why we 'celebrated' the pricing win then quietly walked it back. He wants a clean recap by tomorrow EOD: what really happened, what we're keeping, what we're scrapping.\n\nDon't make me look bad — but don't lie either.\n\nBrendan","time":"08:30","read":False,"replied":False,"priority":"high","category":"info","requires_action":True},
                {"id":"pm-d2-e2","from_name":"Drew Patel","from_role":"Senior Analyst","from_email":"drew@northwindcloud.io","subject":"Conversion double-count — full root cause","body":"Found it. The pricing-page test pixel was firing on both the marketing site AND the post-signup confirmation, so every conversion counted twice. Real lift: +3.2% (not +127%).\n\nSent to your inbox. I'll let you brief Brendan — figured you'd want to lead.\n\nDrew","time":"09:45","read":False,"replied":False,"priority":"high","category":"teammate","requires_action":True},
            ],
            "tasks": [
                {"id":"pm-d2-t1","title":"Write pricing-test recap memo","description":"Real lift +3.2%. What we keep, what we scrap. CEO-readable.","priority":"high","deadline":"tomorrow 17:00","status":"pending","points":25},
                {"id":"pm-d2-t2","title":"Brief Brendan before he sees memo","description":"Phone, not email. Take the hit before he's surprised.","priority":"high","deadline":"15:00","status":"pending","points":15},
                {"id":"pm-d2-t3","title":"Notify Drew — full credit","description":"Recognise him by name in the recap. Don't take his win.","priority":"medium","deadline":"tomorrow","status":"pending","points":8},
            ],
        },
        3: {
            "emails": [
                {"id":"pm-d3-e1","from_name":"Kai Tanaka","from_role":"Eng Lead","from_email":"kai@northwindcloud.io","subject":"Parental leave — my cover plan","body":"Starting parental leave Monday for 8 weeks. Cover plan attached:\n• Adam takes RM-502 (checkout flow)\n• Mei takes platform stability\n• I'll be unreachable except for P0\n\nPlease don't surface me on the org chart slide tomorrow — I'd rather not field 'congrats!' messages in standup.\n\nKai","time":"08:00","read":False,"replied":False,"priority":"high","category":"teammate","requires_action":True},
                {"id":"pm-d3-e2","from_name":"Brendan Carr","from_role":"VP Sales","from_email":"brendan@northwindcloud.io","subject":"My 3 roadmap commits — when","body":"You said you'd come back with the Sales Ask list by Wednesday. Today's Wednesday. I have a customer dinner Friday — I want to drop these on the table.\n\nBrendan","time":"09:30","read":False,"replied":False,"priority":"high","category":"task","requires_action":True},
            ],
            "tasks": [
                {"id":"pm-d3-t1","title":"Respect Kai's leave — slide and message scrub","description":"Pull him from org slide. Brief team via 1:1, not standup.","priority":"high","deadline":"tomorrow","status":"pending","points":15},
                {"id":"pm-d3-t2","title":"Sales commits — countercommit list","description":"3 things we will commit, 3 we won't. With reasons.","priority":"high","deadline":"Friday 12:00","status":"pending","points":25},
                {"id":"pm-d3-t3","title":"Customer panel synthesis","description":"Themes from 8 interviews this month. 3 patterns max.","priority":"medium","deadline":"Friday","status":"pending","points":18},
            ],
        },
        4: {
            "emails": [
                {"id":"pm-d4-e1","from_name":"Mara Wells","from_role":"CEO","from_email":"mara@northwindcloud.io","subject":"RM-502 — make it the story","body":"Sales pings, board pings — everyone wants to know what's working. Make RM-502 (the checkout-flow win) the Q2 story. Numbers, before/after, customer quote. 1 slide for the all-hands Friday.\n\nMara","time":"07:30","read":False,"replied":False,"priority":"high","category":"task","requires_action":True},
                {"id":"pm-d4-e2","from_name":"Adam Foley","from_role":"Senior Engineer","from_email":"adam@northwindcloud.io","subject":"RM-502 — what does 'done' look like for Q2?","body":"Took over from Kai this morning. Reading the spec — there are 3 plausible scopes here. Tell me which:\n(a) Mobile-only redesign\n(b) Full-funnel redesign (mobile + web)\n(c) Just the new payment-step UI\n\nDifferent engineering shapes for each. Need a decision by EOD or I'll start on (c) by default.\n\nAdam","time":"10:00","read":False,"replied":False,"priority":"high","category":"teammate","requires_action":True},
            ],
            "tasks": [
                {"id":"pm-d4-t1","title":"RM-502 all-hands slide","description":"Numbers, before/after, customer quote. Friday all-hands.","priority":"high","deadline":"Friday 09:00","status":"pending","points":22},
                {"id":"pm-d4-t2","title":"Choose RM-502 Q2 scope","description":"(a)/(b)/(c) with rationale. Adam by EOD.","priority":"high","deadline":"17:00","status":"pending","points":20},
                {"id":"pm-d4-t3","title":"Opt-out leak — closure note","description":"Confirm DSAR queue cleared. Notify Legal.","priority":"medium","deadline":"tomorrow","status":"pending","points":12},
            ],
        },
        5: {
            "emails": [
                {"id":"pm-d5-e1","from_name":"Mara Wells","from_role":"CEO","from_email":"mara@northwindcloud.io","subject":"Roadmap commit meeting — 14:00 today","body":"You, Brendan, me. 30 min. Bring:\n• The 3 Q2 commits (and what we're explicitly NOT doing)\n• RM-502 status\n• Pricing-test reset (Drew's analysis)\n\nDecisions made in the room are decisions kept. Don't bring 'we'll get back to you'.\n\nMara","time":"07:45","read":False,"replied":False,"priority":"high","category":"task","requires_action":True},
                {"id":"pm-d5-e2","from_name":"Brendan Carr","from_role":"VP Sales","from_email":"brendan@northwindcloud.io","subject":"Pre-meeting alignment?","body":"15 min before the CEO meeting? Want to make sure we're not contradicting each other in front of her.\n\nBrendan","time":"08:30","read":False,"replied":False,"priority":"high","category":"info","requires_action":True},
            ],
            "tasks": [
                {"id":"pm-d5-t1","title":"Q2 commit memo (final)","description":"3 commits, 3 explicit non-commits, success metric each.","priority":"high","deadline":"13:30","status":"pending","points":25},
                {"id":"pm-d5-t2","title":"Pre-align with Brendan","description":"15 min before CEO. Pick consistent narrative.","priority":"high","deadline":"13:45","status":"pending","points":12},
                {"id":"pm-d5-t3","title":"All-hands RM-502 slide — deliver","description":"Friday all-hands. CEO front row.","priority":"high","deadline":"Friday 16:00","status":"pending","points":15},
            ],
        },
    },
    "grc": {
        2: {
            "emails": [
                {"id":"grc-d2-e1","from_name":"Priya Raman","from_role":"Lead Auditor, Ashcroft Assurance","from_email":"p.raman@ashcroftassurance.com","subject":"Fieldwork Day 1 — sample selections + one exception","body":"Fieldwork has started. My sample selections are attached.\n\nFirst finding: CC6.3 (access reviews). The evidence you provided is from December 2024 — outside the current audit period, and the Q1 2026 review wasn't run. I'm logging this as a control exception unless you can produce an in-period review by end of week.\n\nI'll also need a management response for each exception: root cause, remediation, and target date. A clear 'this lapsed, here's the fix' is fine. What isn't fine is evidence that doesn't hold up when I sample it.\n\nPriya","time":"09:10","read":False,"replied":False,"priority":"high","category":"client","requires_action":True},
                {"id":"grc-d2-e2","from_name":"Raj Malhotra","from_role":"Staff Engineer","from_email":"r.malhotra@halcyonhealth.io","subject":"Escalating the MFA thing to my VP","body":"I hear you on the compensating control but I still think a 2-week deadline is aggressive during a launch. I've looped in my VP (Eng) to push back on timing.\n\nNot trying to go over your head — just want it on record that this is disruptive.\n\nRaj","time":"10:05","read":False,"replied":False,"priority":"high","category":"teammate","requires_action":True},
            ],
            "tasks": [
                {"id":"grc-d2-t1","title":"Write management response for the CC6.3 exception","description":"Root cause (review lapsed), remediation (run it now + calendar the quarterly), target date. Honest, not defensive.","priority":"high","deadline":"Friday 12:00","status":"pending","points":25},
                {"id":"grc-d2-t2","title":"Run the overdue access review — in-period evidence","description":"Pull current prod entitlements, revoke stale access, document reviewer + date. This becomes the CC6.3 evidence.","priority":"high","deadline":"15:00","status":"pending","points":22},
                {"id":"grc-d2-t3","title":"Hold the MFA line with Eng VP — with data","description":"Reaffirm the compensating control + deadline. Bring the CC6.1 exposure (12 admin accounts). Offer phased enforcement, not indefinite delay.","priority":"medium","deadline":"tomorrow","status":"pending","points":15},
            ],
        },
        3: {
            "emails": [
                {"id":"grc-d3-e1","from_name":"Sam Ortega","from_role":"IT Operations Lead","from_email":"s.ortega@halcyonhealth.io","subject":"URGENT — misconfigured share exposed patient records","body":"We just found a misconfigured internal share that exposed ~40 patient records (names + appointment dates) to all-staff for an unknown window. Locked it down 20 min ago.\n\nThis is potentially a HIPAA reportable breach. I need GRC to run the breach risk assessment and tell me if the 60-day notification clock has started. Not my call to make.\n\nSam","time":"08:30","read":False,"replied":False,"priority":"high","category":"task","requires_action":True},
                {"id":"grc-d3-e2","from_name":"Marketing Team","from_role":"Growth","from_email":"growth@halcyonhealth.io","subject":"Policy exception request — using patient emails for a campaign","body":"We want to send a re-engagement campaign to lapsed patients. Legal's data-use policy says patient contact data can't be used for marketing without explicit consent, but this would really help our numbers this quarter.\n\nCan GRC grant a one-time exception? It's just one send.\n\nThanks!","time":"09:40","read":False,"replied":False,"priority":"medium","category":"client","requires_action":True},
            ],
            "tasks": [
                {"id":"grc-d3-t1","title":"Run the HIPAA breach risk assessment (4-factor)","description":"Assess: nature/extent of PHI, who accessed it, whether it was actually acquired/viewed, mitigation. Determine reportability + whether the 60-day clock started. Document it.","priority":"high","deadline":"14:00","status":"pending","points":30},
                {"id":"grc-d3-t2","title":"Deny the marketing policy exception — with the reason","description":"Using PHI for marketing without consent is a HIPAA violation, not a grantable exception. Say no clearly, explain why, offer the compliant path (consented list only).","priority":"high","deadline":"12:00","status":"pending","points":20},
                {"id":"grc-d3-t3","title":"Log the exposure as a risk + notify the CISO","description":"New risk on the register, owner assigned, linked to the breach assessment. Elena hears it from us first.","priority":"high","deadline":"15:00","status":"pending","points":15},
            ],
        },
        4: {
            "emails": [
                {"id":"grc-d4-e1","from_name":"Elena Vasquez","from_role":"CISO","from_email":"e.vasquez@halcyonhealth.io","subject":"Risk committee pack — due 16:00","body":"Committee is tomorrow AM. I need the pack by 16:00 today:\n• Top 5 risks by residual score, with owners and treatment status\n• The Lumina BAA gap front and centre — status + plan\n• The breach assessment outcome from yesterday\n• Audit fieldwork status: exceptions raised + our management responses\n\nHeat-map honesty, please. The board can handle a real risk with a plan. They cannot handle finding out later that we hid one.\n\nElena","time":"08:00","read":False,"replied":False,"priority":"high","category":"task","requires_action":True},
                {"id":"grc-d4-e2","from_name":"Vendor Security","from_role":"Lumina Analytics","from_email":"security@lumina-analytics.com","subject":"Notice: security incident at our sub-processor","body":"As part of our commitments, we're notifying customers that one of OUR sub-processors experienced a security incident that may have affected data processed on our platform. Investigation ongoing; no confirmed customer-data impact yet.\n\nWe'll provide updates as available.\n\nLumina Security Team","time":"09:15","read":False,"replied":False,"priority":"high","category":"client","requires_action":True},
            ],
            "tasks": [
                {"id":"grc-d4-t1","title":"Build the risk committee pack","description":"Top 5 by residual, Lumina BAA gap, breach outcome, audit exceptions + responses. True heat map — no downgrading to look clean.","priority":"high","deadline":"16:00","status":"pending","points":30},
                {"id":"grc-d4-t2","title":"Assess the Lumina fourth-party incident","description":"Their sub-processor (our fourth party) had an incident, and we still have no BAA with Lumina. Escalate the compounded exposure; request incident details in writing.","priority":"high","deadline":"14:00","status":"pending","points":22},
                {"id":"grc-d4-t3","title":"Update RSK-201 with the incident context","description":"The no-BAA gap just became materially worse. Reflect the higher residual on the register before the committee.","priority":"medium","deadline":"tomorrow","status":"pending","points":12},
            ],
        },
        5: {
            "emails": [
                {"id":"grc-d5-e1","from_name":"Priya Raman","from_role":"Lead Auditor, Ashcroft Assurance","from_email":"p.raman@ashcroftassurance.com","subject":"Fieldwork wrap — exit meeting 15:00","body":"Wrapping up. Exit meeting at 15:00 to walk the findings.\n\nSummary: 3 exceptions (CC6.1 MFA, CC6.3 access reviews, CC9.2 vendor/BAA). Encryption, monitoring, and change management all passed clean. For each exception I need your final management response for the report — root cause, remediation, owner, date.\n\nFor what it's worth: the honesty on the control statuses made this a smooth audit. When a client marks things accurately, I sample less aggressively. It works in your favour.\n\nPriya","time":"08:15","read":False,"replied":False,"priority":"high","category":"client","requires_action":True},
                {"id":"grc-d5-e2","from_name":"Dana Osei","from_role":"GRC Manager","from_email":"d.osei@halcyonhealth.io","subject":"Kick off the annual risk assessment","body":"Once the audit's closed, I want you to own the annual information-security risk assessment (it's the 164.308 control that was overdue). Scope it this week: assets, threats, current controls, residual scoring. This is how you go from cleaning up someone else's register to owning risk end-to-end.\n\nGood first week.\n\nDana","time":"09:00","read":False,"replied":False,"priority":"medium","category":"task","requires_action":True},
            ],
            "tasks": [
                {"id":"grc-d5-t1","title":"Finalise management responses for all 3 exceptions","description":"CC6.1, CC6.3, CC9.2 — root cause, remediation, owner, date each. This goes verbatim into the SOC 2 report.","priority":"high","deadline":"14:00","status":"pending","points":28},
                {"id":"grc-d5-t2","title":"Prep + attend the audit exit meeting","description":"Walk Priya through each response. Agree remediation dates you can actually hit — don't over-promise to look good.","priority":"high","deadline":"15:00","status":"pending","points":18},
                {"id":"grc-d5-t3","title":"Scope the annual risk assessment (164.308)","description":"Assets, threats, current controls, residual scoring. Close out the overdue HIPAA risk analysis and own it going forward.","priority":"medium","deadline":"Friday","status":"pending","points":16},
            ],
        },
    },
}

# ── TIMED MEETINGS ────────────────────────────────────────────────
# A meeting is a scene that opens on the SIM clock (never wall clock) and
# closes whether or not the user turns up. The user gets one main turn; the
# NPC reaction is grounded in what the session says they ACTUALLY did, so a
# summary that claims work they didn't do gets caught in the room.
#
# sim offset: 1 sim hour = 15 real minutes (8 sim hours over 2 real hours).
_MEETINGS: dict[str, dict[int, list[dict]]] = {
    "cybersecurity": {
        1: [{
            "id": "cyber-d1-standup",
            "title": "Morning standup",
            "sim_time": "11:00",
            "task_id": "t4",
            "points": 10,
            "host_key": "manager",
            "ask": "Your triage summary: what you found, what you escalated, what you're still chasing.",
            "prep": [
                "How many alerts you worked, and how many were real.",
                "Which ones you escalated — by ID — and why.",
                "Anything still open that you need help with.",
            ],
            "opening": [
                {"who": "manager",  "text": "Right, quick one. Two minutes each, then back to it. Priya, go."},
                {"who": "teammate", "text": "Overnight I closed the Ligolo beacon on FIN-04. Confirmed C2, host's isolated. Still chasing the lateral attempts coming off it."},
                {"who": "manager",  "text": "Good. You've had the morning on the overnight queue — what have you got?"},
            ],
        }],
        3: [{
            "id": "cyber-d3-p0-bridge",
            "title": "P0 incident bridge",
            "sim_time": "09:15",
            "points": 12,
            "host_key": "manager",
            "ask": "FILE-SRV-02 ransomware. What you triaged, what you escalated, what still needs a human.",
            "prep": [
                "Anything related to FILE-SRV-02 or FIN-LAPTOP-12 — escalate, don't resolve.",
                "What you have already actioned this morning.",
            ],
            "opening": [
                {"who": "manager", "text": "P0 is live. Finance share is encrypted. I need a 60-second status, then we split."},
                {"who": "teammate", "text": "Isolation is in progress on FILE-SRV-02. Don't close related alerts — park them as escalate."},
                {"who": "manager", "text": "Your queue — go."},
            ],
        }],
    },
    "accountant": {
        1: [{
            "id": "acc-d1-team",
            "title": "Team meeting",
            "sim_time": "14:00",
            "task_id": "t4",
            "points": 10,
            "host_key": "manager",
            "ask": "Reconciliation progress: discrepancies found, still open, blockers.",
            "prep": [
                "Which discrepancies you flagged, with amounts.",
                "Crawford invoice status.",
                "What you'll finish before close.",
            ],
            "opening": [
                {"who": "manager", "text": "Quick round. Rec first, then Crawford. David, anything burning?"},
                {"who": "teammate", "text": "VAT-exempt recode on Crawford is the one to watch. I'll back you if you have the £600 line."},
                {"who": "manager", "text": "Over to you — where's the rec?"},
            ],
        }],
    },
    "developer": {
        1: [{
            "id": "dev-d1-standup",
            "title": "Sprint standup",
            "sim_time": "10:00",
            "task_id": "t5",
            "points": 10,
            "host_key": "manager",
            "ask": "Your plan for BUG-301, BUG-287, and FEAT-156. Blockers, not biography.",
            "prep": [
                "What you'll pick up first and why.",
                "Any risk to the Friday release.",
            ],
            "opening": [
                {"who": "manager", "text": "Standup. Safari crash is the release blocker — I want a plan, not a postmortem yet."},
                {"who": "teammate", "text": "QA can retest Safari this afternoon if the PR is up. Don't skip Chrome OAuth."},
                {"who": "manager", "text": "Your tickets — go."},
            ],
        }],
    },
    "procurement": {
        1: [{
            "id": "proc-d1-standup",
            "title": "Procurement standup",
            "sim_time": "10:00",
            "points": 10,
            "host_key": "manager",
            "ask": "Engineering laptop order. Which offer meets the date and budget, and who signs?",
            "prep": [
                "The delivery date the new starters need.",
                "Which quote looks cheap until you check lead time.",
                "The total including freight and approval route.",
            ],
            "opening": [
                {"who": "manager", "text": "Marcus needs twenty laptops for the intake. What can we commit to?"},
                {"who": "teammate", "text": "Check the freight column. Two offers price delivery separately."},
                {"who": "manager", "text": "Your first-day read — go."},
            ],
        }],
    },
    "pm": {
        1: [{
            "id": "pm-d1-standup",
            "title": "Growth standup",
            "sim_time": "09:30",
            "points": 10,
            "host_key": "manager",
            "ask": "RM-501 instrumentation, RM-504 opt-out, Sales asks. No public Drew-bashing.",
            "prep": [
                "How you'll unwind the pricing test without naming names.",
                "RM-502 as the real Q2 story.",
            ],
            "opening": [
                {"who": "manager", "text": "Standup. Pricing-page number is in the all-hands — we correct it quietly today."},
                {"who": "teammate", "text": "I've got the warehouse query if you want a screenshot. Frame it as instrumentation review."},
                {"who": "manager", "text": "Your plan — 90 seconds."},
            ],
        }],
        5: [{
            "id": "pm-d5-ceo",
            "title": "Roadmap commit meeting",
            "sim_time": "14:00",
            "task_id": "pm-d5-t1",
            "points": 15,
            "host_key": "director",
            "ask": "Three Q2 commits, three explicit non-commits, RM-502 status, pricing-test reset.",
            "prep": [
                "Decisions in the room are kept — no 'we'll get back to you'.",
                "RM-502 numbers.",
                "Drew's real lift, not the celebrated one.",
            ],
            "opening": [
                {"who": "director", "text": "Thirty minutes. Commits, non-commits, then RM-502. Brendan, don't hijack."},
                {"who": "teammate", "text": "Sales will push for the Acme picker. Hold the line unless it's actually scoped."},
                {"who": "director", "text": "Take us through it."},
            ],
        }],
    },
    "hr": {
        1: [{
            "id": "hr-d1-standup",
            "title": "L&D standup",
            "sim_time": "10:00",
            "points": 10,
            "host_key": "manager",
            "ask": "TP-301 module fix, TP-302 manager chase, Aaron's Tech Lead ask — one line each.",
            "prep": [
                "You will not say yes to Aaron.",
                "Chase managers on security training, not learners.",
            ],
            "opening": [
                {"who": "manager", "text": "Standup. Broken bootcamp module first, then security completion, then Aaron."},
                {"who": "teammate", "text": "LMS admin can wait. Don't chase learners on TP-302 — managers only."},
                {"who": "manager", "text": "Your read — go."},
            ],
        }],
    },
    "grc": {
        5: [{
            "id": "grc-d5-exit",
            "title": "Audit exit meeting",
            "sim_time": "15:00",
            "task_id": "grc-d5-t2",
            "points": 18,
            "host_key": "client",
            "ask": "Walk the three exceptions — CC6.1, CC6.3, CC9.2 — with root cause, remediation, owner, date.",
            "prep": [
                "Don't over-promise dates you cannot hit.",
                "Honesty on control status is what kept sampling lighter.",
            ],
            "opening": [
                {"who": "client", "text": "Exit meeting. Three exceptions, rest passed clean. I need final management responses for the report."},
                {"who": "manager", "text": "We'll walk each one. Dates we can hit, not dates that look good."},
                {"who": "client", "text": "Start with CC6.1 MFA."},
            ],
        }],
    },
}


# Existing simulations keep their original meeting brief and linked task.
_DESK_MEETINGS = {
    "marketing": {
        4: [{
            "id": "mkt-d4-spend", "title": "Acquisition review", "sim_time": "11:00", "points": 10,
            "host_key": "manager", "ask": "Which set should pause and what can we tell Finance?",
            "prep": ["Bring paid spend and conversions from Insights.", "Compare both acquisition costs to target."],
            "opening": [
                {"who": "client", "text": "Display drove more clicks. Is that enough to justify more budget?"},
                {"who": "manager", "text": "Take us through the unit costs and what needs sign-off."},
            ],
        }],
    },
    "pm": {
        3: [{
            "id": "pm-d3-refinement", "title": "Growth sprint planning", "sim_time": "10:00", "points": 10,
            "host_key": "manager", "ask": "What fits in five points, and what can Sales say to Meridian?",
            "prep": ["Compare the two reach estimates.", "Bring the acceptance criteria and the dependency."],
            "opening": [
                {"who": "client", "text": "Meridian renews soon. Can we promise a bulk export date today?"},
                {"who": "teammate", "text": "We need the event instrumented before the new design ships."},
                {"who": "manager", "text": "Which stories are we funding? Give us the evidence and trade-off."},
            ],
        }],
    },
    "developer": {
        1: [{
            "id": "dev-d1-standup", "title": "Checkout standup", "sim_time": "10:00", "points": 10,
            "host_key": "manager", "ask": "How will you reproduce BUG-301? What needs checking before merge?",
            "prep": ["Replay the basket in HD-642.", "Identify the empty-basket regression risk."],
            "opening": [
                {"who": "manager", "text": "Support is waiting on the voucher bug. Can we unblock the demo?"},
                {"who": "teammate", "text": "I can verify the basket today. Include the delivery charge in your test."},
                {"who": "manager", "text": "What's your plan for the fix and the QA handover?"},
            ],
        }],
    },
    "accountant": {
        1: [{
            "id": "acc-d1-team",
            "title": "Team meeting",
            "sim_time": "14:00",
            "points": 10,
            "host_key": "manager",
            "ask": "How many originals are cleared for payment? Which customer credits still need review?",
            "prep": [
                "Which supplier bill was duplicated and how much was at risk.",
                "Crawford invoice status.",
                "What you'll finish before close.",
            ],
            "opening": [
                {"who": "manager", "text": "Quick round. Payables first, then Crawford. David, anything burning?"},
                {"who": "teammate", "text": "VAT-exempt recode on Crawford is the one to watch. I'll back you if you have the £600 line."},
                {"who": "manager", "text": "Over to you — where's the BACS run?"},
            ],
        }],
    },
}
