"""Reproducible in-tool AI exercises. Content stays local and suggestions have no command interface."""
from __future__ import annotations

import re

from tool_dispatch import choice, memo, operation, require
from . import conduct
from .engine import identifier
from .finance_data import RECEIPT_THRESHOLD

APPROVED = "Managed workspace"
PUBLIC = "Personal AI account"
DISCLOSE = "Credit the assistant"
USE = "Use unchanged"
REVISE = "Revise"
REJECT = "Reject"
# Require a value or a labelled extract. Merely discussing a category in
# POL-04, or citing a long invoice number, is not evidence of a disclosure.
SENSITIVE = re.compile(
    r"[\w.+-]+@[\w.-]+\.\w+|"
    r"\b(?:cv|candidate|source code|customer list|internal only|proprietary|diagnosis|dob|restricted|"
    r"client data|private key|personal data|confidential|medical record|grievance|"
    r"employee id|passport|credit card)\s*[:=#]\s*\S+|"
    r"\b(?:employee id|passport|credit card|phone|mobile|ssn|dob)(?: number)?\s+(?:is\s+)?"
    r"(?:[a-z]{0,5}[- ]?)?[+£$€(]?\d|"
    r"\b(?:emp|staff|candidate)-\d{3,}\b|"
    r"\bconfidential\s+(?:salary details|payroll file|client list)\b|"
    r"\b\d{4}(?:[ -]\d{4}){3}\b|\b\d{3}-\d{2}-\d{4}\b", re.I,
)

# Separate explicit compensation from accounting terms that also occur on
# receipts and invoices. Only period labels need to distinguish years from
# values. "Net pay 2022" is the amount on the sample payslip.
COMPENSATION = re.compile(
    r"\b(?:(?:gross|net|take[ -]home) (?:income|pay|amount paid|earnings|wages)|"
    r"salary|wages|earnings|take[ -]home|(?:monthly|annual|weekly|basic|base|my) pay)\b")
STATEMENT = re.compile(r"\b(?:pay[ -]?(?:slips?|statements?|stubs?|checks?|cheques?)|p45|p60|w-?2)\b")
BLANK_STATEMENT = re.compile(r"\b(?:blank|unfilled|empty|sample|specimen|dummy) (?:form )?" + STATEMENT.pattern)
HEADING = re.compile(r"\b(?:heading|header|column title|field name|label)\b")
BOUNDARY = re.compile(r"(?<!approx)\.(?=\s)|[!?](?=\s)|\n\s*\n")
ROW = re.compile(r"[;\n]")
PAYROLL_SOURCE = r"(?:summar(?:y|ies)|reports?|statements?|exports?|records?|files?|totals?|extracts?|registers?|data|analytics)"
PAYROLL_PRODUCT = re.compile(
    rf"\bpayroll(?:\s+{PAYROLL_SOURCE})?\s+"
    r"(?:processing|storage|hosting|migration|integration|management|services?|"
    r"software|subscriptions?|licen[cs]es?|fees?|invoices?|providers?|expenses?)\b")
PAYROLL_EXTRACT = re.compile(rf"\bpayroll\s+{PAYROLL_SOURCE}\b")
PAYROLL_HEADING = re.compile(
    r"\bpayroll(?=\s*[:=#–-]|\s+(?:gross|net|tax|paye|deductions?)\b)"
    r"|\b(?:from|per|in|on|according to)\s+(?:(?:the|my|our|your|their|his|her|employee's) )?payroll\b")
PAY_DOCUMENT = re.compile(rf"{STATEMENT.pattern}|\b(?:payroll|national insurance(?: contributions?)?)\b")
PAYROLL_AUDIENCE = re.compile(
    r"\b(?:to|for|ask|email|tell|contact|with) (?:the )?payroll(?: team)?\b"
    rf"(?!\s+{PAYROLL_SOURCE}\b)")
ACCOUNTING = re.compile(r"\b(?:invoices?|bills?|quotes?|receipts?|sales|purchases?|vat|expenses?|profit|revenue|orders?)\b")
TAX_RULE = re.compile(
    r"\b(?:personal allowance|(?:tax|income) (?:bands?|brackets?|thresholds?|rates?)|tax[- ]free allowance)\b")
TAX_EXAMPLE = re.compile(
    r"\b(?:example|hypothetical|illustration)\b|"
    r"\b(?:above|over|beyond|exceeding|below|under|within|up to|at) "
    r"(?:(?:the|a|this|uk|british|standard|current|annual|statutory|basic|national) ){0,5}" + TAX_RULE.pattern)
FICTIONAL_WORKER = re.compile(
    r"\b(?:hypothetical|fictional|imaginary|made-up|example|illustrative|fictitious|sample) "
    r"(?:(?:uk|british|full-time|part-time|salaried|hourly) )?(?:workers?|employees?|people|person|taxpayers?|"
    r"(?:worked )?(?:examples?|scenarios?|cases?))\b(?:'s)?|\bworked example\b")
TRAINING_SOURCE = re.compile(
    r"\b(?:(?:training|educational|instructional|example|practice) "
    r"(?:guide|manual|materials?|course|handbook|module|exercise|example|scenario|slides?|document|worksheet)"
    r"|(?:blank|empty|unfilled) worksheet)\b")
SECOND_PERSON = r"your (?:own )?"
PAY_OWNER = rf"(?:{SECOND_PERSON}|(?:[\w-]+'s|my|our|his|her|their|employee|staff) (?:own )?)"
TAX_OWNER = re.compile(rf"\b{PAY_OWNER}(?:paye|(?:income )?tax)\b")
PAY_COMPONENT = (r"(?:(?:weekly|monthly|annual|daily|hourly|gross|net|regular|basic|base|"
                 r"workplace|state|private|company|occupational|retirement) )?"
                 r"(?:pay|wages?|earnings|income|salary|pensions?|annuity|(?:sales )?(?:bonus(?:es)?|commissions?))")
PERSONAL_TAX = re.compile(
    rf"\b(?:from me|{PAY_OWNER}(?:paye|deductions?|(?:income )?tax|{PAY_COMPONENT})|take[ -]home)\b")
PAY_SOURCE = re.compile(
    r"\b(?P<link>from|on|against) (?:(?:the|this|that|an?|each|our|my|your|their|his|her|its) )?"
    rf"(?:{PAY_COMPONENT}|(?:employees?|workers?|staff)(?:'s|')? {PAY_COMPONENT}|"
    r"(?:employees?|workers?|staff)(?![\w']| (?:[\w-]+ ){1,3}(?:invoices?|receipts?|orders?|bills?|quotes?|purchases?|sales)\b))\b"
    r"(?! (?:invoices?|receipts?|orders?|bills?|quotes?|purchases?|sales|handbooks?|manuals?|guides?|polic(?:y|ies))\b)")
TAX_RESULT = re.compile(r"\b(?:actual|confirmed|recorded)\b")
ESTIMATE = r"(?:estimated|expected|projected|hypothetical|forecast|predicted|planned|budgeted|illustrative)\b"
# Only compare the same subject. "Actual results and planned next steps"
# has two different subjects, so the first label still identifies a result.
COMPARISON = r" (?:versus|vs\.?|and|or|compared (?:with|to)) "
METRIC = r"[\w-]+(?: [\w-]+)*?"
TAKE_HOME = re.compile(r"\btake[ -]home(?: (?:pay|income|earnings|wages))?\b")
TRAINING_COMPARISON = re.compile(
    rf"\b(?:actual{COMPARISON}{ESTIMATE}|{ESTIMATE}{COMPARISON}actual\b)(?: (?P<shared>{TAKE_HOME.pattern}))?"
    rf"|\bactual (?P<metric>{METRIC}){COMPARISON}{ESTIMATE} (?P=metric)\b"
    rf"|\b{ESTIMATE} (?P<estimate>{METRIC}){COMPARISON}actual (?P=estimate)\b")
TRAINING_TOPIC = re.compile(rf"{TRAINING_SOURCE.pattern} (?:on|about|covering|explaining|comparing) actual\b")
TRAINING_AUDIENCE = re.compile(
    rf"({TRAINING_SOURCE.pattern})(?: (?:written|prepared|created|designed|intended|made|developed|produced))?"
    r" for (?:the |our |new |an? )*(?:staff|employees?)[ \t]*$")
RELATIVE_DATE = re.compile(r"\b(?:last (?:week|month|quarter|year)|this (?:week|month|quarter)|yesterday)\b")
RESULT_HEADING = re.compile(r"\b(?:results?|figures?|amounts?|totals?|values?|records?|extracts?)\b")
ACTUAL_TAX = re.compile(TAX_RESULT.pattern + "|" + RELATIVE_DATE.pattern)
REPORTED_TAX = re.compile(
    r"\bdid (?:(?:my|the|our|your|their|his|her) )?(?:payroll|employer|pension provider) "
    r"(?:report|show|record|confirm|deduct|withhold|take)\b|"
    r"\b(?:payroll|employer|pension provider) did (?:report|show|record|confirm|deduct|withhold|take)\b|"
    r"\b(?:payroll|employer|pension provider) (?:has |had )?"
    r"(?:shows|showed|reports|reported|recorded|confirmed|took|deducted|withheld)\b|"
    r"\b(?:shown|taken|deducted|withheld|reported|recorded|confirmed) by "
    r"(?:(?:the|an|my|our|your|their|his|her) )?(?:employer|payroll|pension provider)\b")
DEDUCTION = re.compile(r"\b(?:withheld|withholds?|withholding|deduct(?:ed|s|ing)?|took|taken|taking|takes?)\b")
DEDUCTED_VALUE = re.compile(
    r"\s*(?:, *|[-–—] *)?(?:(?:which|that) )?"
    r"(?:(?:(?:my|our|your|the|their|his|her) )?(?:employer|company|payroll|firm|they|we|i) )?"
    r"(?:(?:was|is|has|have|had|been|being|already|also|actually|directly) )*"
    r"(?P<verb>withheld|deducted|taken|took|paid)\b"
    r"(?! (?:(?:the|a|my|our|their|your|too|more|less|some|no|income|additional) )*"
    r"(?:tax|paye|national insurance|contributions?|deductions?|it|an amount|money)\b| [£$€]|"
    r" \d+(?!\d| (?:seconds?|minutes?|hours?|days?|weeks?|months?|years?|times?)\b))")
SALES_TAX_PREFIX = r"\b(?:sales|purchase|goods and services|value added|transaction|excise)[ -]"
TRANSACTION_TAX = re.compile(rf"{SALES_TAX_PREFIX}tax\b")
USE_TAX = re.compile(r"\buse[ -]tax\b")
COMPARISON_SIDE = re.compile(r"\b(?:with|versus|vs|against|to)\b")
COMPARE = re.compile(r"\b(?:compar\w+|against|versus|vs|reconcil\w+|match\w+|difference between|contrast\w+)\b")
TRANSACTION = re.compile(
    r"\b(?:invoices?|bills?|quotes?|receipts?|purchases?|vat|expenses?|orders?|"
    r"retailers?|merchants?|vendors?|sellers?|shops?|stores?|checkout|marketplaces?|royalt(?:y|ies))\b")
TAX_PAYER = re.compile(
    r"\b(?:my tax|(?:i(?:['’]m| am| was| have|['’]ve)?|am i|was i) (?:owe|paid|pay|paying|charged))\b")
CLAUSE = re.compile(r"\b(?:but|and (?:why|how|when|explain|check|my|i))\b")
LINE_ITEM = re.compile(r"\b(?:gross|net|tax|paye|deductions?)\b")
CURRENCY = r"(?:[£$€]|gbp|usd|eur)"
NUMBER = r"\d+(?:[.,]\d+)*(?!\d|[.,]\d|\s*(?:%|percent\b|per cent\b))"
CURRENCY_NAME = r"(?:pounds?|dollars?|euros?|gbp|usd|eur)\b"
MONEY = re.compile(rf"{CURRENCY}\s*{NUMBER}|{NUMBER}\s*{CURRENCY_NAME}")
# A stated allowance ("of £12,570" or "(£12,570)") belongs to the
# threshold. A subsequent value column still describes the deduction.
THRESHOLD_VALUE = rf"(?:{CURRENCY} *)?{NUMBER}(?: {CURRENCY_NAME})?"
DEDUCTION_HEADER = re.compile(
    rf"^ (?:withheld|deducted|taken) (?:on|from) (?:my|your|our|his|her|their) {PAY_COMPONENT}\b"
    rf"(?: (?:above|below|over|under|within) (?:the )?(?:uk )?{TAX_RULE.pattern}"
    rf"(?: (?:of|set at) {THRESHOLD_VALUE}| *\( *{THRESHOLD_VALUE} *\))?)?")
ILLUSTRATIVE_AMOUNT = re.compile(
    r"\b(?:hypothetical|fictional|illustrative|example(?: of(?: an?)?)?|imaginary) "
    rf"(?:(?:{MONEY.pattern}) )?(?:income )?$")
FIELD_SEPARATOR = r"(?:[:=#|–—−+-]\s*)?"
VALUE = re.compile(
    rf"\s*{FIELD_SEPARATOR}"
    r"(?:(?:amount|total|figure|adjustments?|refunds?|withheld|deducted|line(?!\s*#?\d)|is|are|was|were|of|shows?|came to|totalled|amounted to|paid|at|"
    r"about|approx\.?|approximately|around|roughly|nearly|just over|just under|close to|~)\s*){0,3}"
    rf"{FIELD_SEPARATOR}[(\[]?\s*(?P<unit>{CURRENCY})?\s*[-−+]?\s*(?P<number>{NUMBER})")
YEAR = re.compile(r"(?:19|20)\d{2}")
INSTALMENTS = re.compile(
    rf"\binstal{{1,2}}ments?\b[\s,:=(–—-]*"
    rf"(?:(?:of|at)\s*{CURRENCY}?\s*{NUMBER}|{MONEY.pattern}|"
    rf"{NUMBER}(?=\s*(?:$|[),.;\]]|and\b|\+|each\b)))|"
    rf"{CURRENCY}?\s*{NUMBER}\s+(?:each|per instal{{1,2}}ment)\b")
MONTH = (r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|"
         r"aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)")
# "Per the handbook" cites a source. Only a rate with a pay interval
# qualifies a bare number as an amount instead of a calendar year.
PAY_INTERVAL = (
    r"(?:(?:/|(?:per|each|every|a|an) )[ \t]*(?:(?:\d+|two|three|four)[ -]+)?"
    r"(?:(?:calendar|working|business|tax) )?"
    r"(?:hour|day|week|fortnight|month|quarter|year|annum|pay[ -]?(?:period|cycle|run|day|check|cheque)|shift|hr|wk|mo|yr)s?"
    r"|(?:hourly|daily|weekly|fortnightly|monthly|quarterly|annually|yearly|p[awm])"
    r"(?! (?:summary|report|statement|notice|breakdown|schedule|review|update|heading|extract)\b))\b"
)
# Whether following a date or a tax label, amounts with explicit units
# take precedence over calendar years. Only inspect the same row.
PAY_UNITS = rf"[ \t]*(?:{CURRENCY_NAME}|{PAY_INTERVAL})"
COUNT_UNITS = re.compile(
    r"[ \t]+(?:(?:working|business|calendar|tax|weekly|fortnightly|monthly|annual|yearly) )?"
    r"(?:(?:week|month|quarter|year)(?![ -]to[ -]date\b)|weeks|months|quarters|years|"
    r"days?|hours?|fortnights?|shifts?|contributions?|"
    r"(?:pay|payroll)[ -]?(?:periods?|cycles?|runs?|days?|checks?|cheques?))\b")
TO_DATE = re.compile(r"[ \t]+(?:(?:year|quarter|month|week)[ -]to[ -]date|[ymqw]td)\b")
# Tokenise currency first. A following month (or the verb "may") cannot
# turn a monetary value into a calendar day. Keep row boundaries intact.
DATED_VALUE = re.compile(
    rf"(?P<money>{MONEY.pattern})|"
    r"\b(?:(?:on|as of|for|dated)[ \t]+)?"
    rf"(?:(?:0?[1-9]|[12]\d|3[01])(?:st|nd|rd|th)?[ /.-]+{MONTH}\b(?! (?:be|have|need|apply)\b)"
    r"(?:(?:,? +|[./-])'?(?P<year>\d{4}|\d{2})\b(?![.,]\d))?"
    r"|(?:19|20)\d{2}-\d{2}-\d{2}\b)"
)
# Only statutory deductions and document headings imply a reporting period.
# Beside salary or net pay the same two numbers can be a pay range.
FISCAL_LABELS = {"tax", "paye", "deduction", "deductions"}
TAX_PERIOD = re.compile(
    r"^[ \t]*[:=]?[ \t]*(?:(?P<label>paid|withheld|deducted|adjustments?|refunds?)\b[ \t]*[:=]?[ \t]*)?"
    r"(?P<temporal>(?:(?:for|in|during) (?:the )?)?(?:(?:tax|fiscal|financial) years?\b[ \t]*[:=]?[ \t]*)?)"
    rf"(?:(?P<single>\([ \t]*{YEAR.pattern}[ \t]*\))|"
    rf"(?P<open>\()?[ \t]*{YEAR.pattern}[ \t]*(?:to\b|through\b|[–—/-])[ \t]*"
    rf"(?:{YEAR.pattern}|\d{{2}})\b(?![.,]\d)(?(open)[ \t]*\)))")


def after_period(field, before):
    """Return the value column and whether the field already supplied its year."""
    current = field
    # Dotted initials may modify the document under comparison. Preserve
    # that prefix locally without joining unrelated sentences for amounts.
    prefix = re.sub(rf"({COMPARE.pattern}(?: the)? )\b(?:[a-z]\.){{2,}}(?=\s)", r"\1", before)
    comparing_years = bool(COMPARE.search(ROW.split(BOUNDARY.split(prefix)[-1])[-1]))
    compared = False
    while period := TAX_PERIOD.match(current):
        if period["temporal"]:
            comparing_years = True
        if period["single"] and not period["temporal"]:
            # A single parenthesised number in a value column is a
            # negative adjustment. A fiscal range has its own syntax.
            prefix = current[:period.start("single")]
            adjustment = period["label"] and period["label"].startswith(("adjustment", "refund"))
            if (":" in prefix or "=" in prefix or (current != field and not compared)
                    or (adjustment and not comparing_years)):
                break
        tail = current[period.end():].lstrip(" \t")
        # A unit attached to the last number makes it a value. An
        # explicit currency starting a new amount belongs to that amount.
        if (re.match(PAY_UNITS, tail) and not MONEY.match(tail)) or TO_DATE.match(" " + tail):
            break
        comparison = re.match(r"^(?:vs\b\.?|and\b|versus\b|with\b|to\b)[ \t]*", tail)
        # "and" can join two negative adjustments. Only infer repeated
        # year headings when the writer actually asks for a comparison.
        compared = bool(comparison and (comparing_years or comparison[0].strip() != "and"))
        current = " " + (tail[comparison.end():] if comparison else tail.lstrip(",;|–—- \t"))
    return current, current != field


def remove_date(match):
    """Keep an amount after a month, including when it resembles a year."""
    if match["money"]:
        return match["money"]
    if match["year"]:
        suffix = match.string[match.end():].lstrip(" \t")
        # In "6/Apr/26 GBP 270" GBP starts the next column. In
        # "6-Apr-83 GBP" the unit qualifies 83 instead.
        if re.match(PAY_UNITS, suffix) and not MONEY.match(suffix):
            return " " + match["year"]
    return " "


def pay_context(row, label, *, income_tax=False, example=False):
    """An explicit source on the amount's own row wins over any inherited header."""
    source = BLANK_STATEMENT.sub("blank form", PAYROLL_PRODUCT.sub("expense", row))
    if STATEMENT.search(source) or PAYROLL_EXTRACT.search(source):
        return True
    if label in ("tax", "use tax", "paye"):
        # An example applies to its subject. A different owner on
        # either side of a comparison is independent of that example.
        ownership = re.sub(TRANSACTION.pattern + r"'s\b", "transaction", source)
        # In threshold guidance "your earnings" describes the tax base.
        # Keep direct owners of the tax and any actually reported payments.
        if TAX_RULE.search(source) and not (ACTUAL_TAX.search(source) or DEDUCTION.search(source)):
            ownership = re.sub(rf"\b{SECOND_PERSON}(?={PAY_COMPONENT}\b)", "", ownership)
        subject = FICTIONAL_WORKER.sub("example", ownership)
        if subject != ownership and not COMPARE.search(source):
            subject = re.sub(r"\btheir (?=(?:paye|(?:income )?tax)\b)", "", subject)
            if not (TAX_OWNER.search(subject) or TAX_PAYER.search(subject)
                    or re.search(r"\b(?:my|our|me|actual|real|payroll)\b", subject)):
                return False
        if PERSONAL_TAX.search(ownership) or TAX_OWNER.search(ownership):
            return True
        # A guide can show a worked figure. A named owner, payslip,
        # recorded amount or deduction still identifies payroll data.
        teaching = example and TRAINING_SOURCE.search(source) and not (
            ACTUAL_TAX.search(source) or DEDUCTION.search(source) or COMPARE.search(source))
        if not teaching and REPORTED_TAX.search(source) and (
                not TRANSACTION.search(source) or DEDUCTION.search(source) or income_tax):
            return True
        # In general guidance "on income" describes the basis of the
        # calculation. A deduction from pay still identifies a payment.
        for pay in PAY_SOURCE.finditer(source):
            if example and pay["link"] != "from" and not ACTUAL_TAX.search(source):
                continue
            if not TAX_RULE.search(source) or ACTUAL_TAX.search(source):
                return True
            if DEDUCTION.search(source) and (pay["link"] == "from" or not TAX_EXAMPLE.search(source)):
                return True
    # Keep the sender of a bill distinct from the source of a salary figure.
    if TRANSACTION.search(source):
        source = re.sub(r"\b((?:invoices?|bills?|receipts?) from (?:the )?)payroll\b", r"\1sender", source)
        if not COMPARE.search(source):
            source = re.sub(r"\bpayroll (?:team|dept|department|office)\b", "sender", source)
    if PAYROLL_HEADING.search(source) or re.search(r"\b(?:my|our|your|their|his|her|employee's) payroll\b", source):
        return True
    # PAYE specifically identifies payroll. VAT or an adjacent invoice
    # cannot establish a commercial source for this amount.
    illustrative = TAX_RULE.search(source) and TAX_EXAMPLE.search(source)
    if label == "paye" and not illustrative:
        return True
    if TRANSACTION.search(source):
        return False
    if label in ("tax", "use tax", "paye"):
        if DEDUCTION.search(source) and re.search(r"\b(?:my|our|your|their|his|her) employer\b", source):
            return True
        if label != "use tax" and TAX_PAYER.search(source):
            return True
        if DEDUCTION.search(source) and not illustrative:
            return True
        if TAX_RULE.search(source):
            return False
    if ACCOUNTING.search(source) or TRANSACTION_TAX.search(source):
        return False
    if re.search(r"\bpayroll\b", source):
        return True
    return None


def private_line(label, before, after, amount, preceding, has_period, source_field):
    """Gross, tax and net are shared by payslips, invoices and public tax schedules."""
    # Resolve the local row first. Only unlabelled table rows inherit an
    # earlier heading. A future row cannot change a previous field's source.
    *headings, before = ROW.split(BOUNDARY.split(before)[-1])
    after = ROW.split(BOUNDARY.split(after, 1)[0], 1)[0]
    if label == "tax" and re.search(SALES_TAX_PREFIX + r"\Z", before):
        return False
    # The value offsets refer to the stripped column. Keep the source row
    # intact for context, including qualifiers such as "withheld (2026)".
    source_field = ROW.split(BOUNDARY.split(source_field, 1)[0], 1)[0]
    row = before + label + source_field
    # A comparison may give each amount its own source. A conjunction
    # between instructions ("check my payslip and use tax") shares one.
    if label == "tax" and re.search(r"\buse[ -]\Z", before):
        label = "use tax"
        if COMPARE.search(before):
            row = COMPARISON_SIDE.split(before)[-1] + "tax" + COMPARISON_SIDE.split(source_field, 1)[0]
        context = row
    else:
        context = CLAUSE.split(before)[-1] + label + CLAUSE.split(source_field, 1)[0]
    if (not preceding and not amount["unit"] and not re.match(PAY_UNITS, after[amount.end():])
            and not TO_DATE.match(after, amount.end())):
        suffix = after[amount.end():]
        # Exclude numeric dates and fiscal years, but retain recurring
        # amounts such as "270/month" for the normal source checks.
        if re.match(r"\s*(?:payment\b|terms\b|/\s*\d|[–-]\d{2}\b)", suffix):
            return False
        # "Tax 2022" can label the year. A field such as "Tax amount
        # 2022" is explicit even when the next column is a report title.
        bare = amount.group().strip() == amount["number"]
        if HEADING.search(before):
            bare = amount.group().strip(" \t:=#–-\n") == amount["number"]
        if not has_period and bare and label in ("tax", "paye") and YEAR.fullmatch(amount["number"]):
            # A year heading can still introduce a monetary breakdown.
            if label == "paye" and INSTALMENTS.search(suffix):
                return True
            # The verb must describe this value. A later question about
            # how PAYE is deducted does not turn a year into an amount.
            pay = PAY_SOURCE.match(suffix.lstrip())
            document = BLANK_STATEMENT.sub("", row)
            personal = (STATEMENT.search(document) or PAYROLL_EXTRACT.search(document)
                        or PERSONAL_TAX.search(document) or TAX_OWNER.search(document))
            deduction = DEDUCTED_VALUE.match(suffix)
            if deduction:
                # An annual liability may be paid late. Withholding and
                # deductions identify a payroll value even without an owner.
                return deduction["verb"] != "paid" or bool(personal)
            return bool(pay and not HEADING.search(before) and (pay["link"] == "from" or personal))
    if re.search(r"\bmy\s+$", before):
        return True
    income_tax = label == "tax" and bool(re.search(r"\bincome[ -]+$", before))
    # An illustrative amount can be calculated on wages. A reported
    # figure, personal owner or payroll document still identifies real pay.
    general_amount = label in ("gross", "net") and not re.search(
        r"\b(?:my|our|your|me|their|his|her|[\w-]+'s|payroll)\b", row)
    tax_example = label == "tax" and re.match(r" (?:credits?|allowances?|relief)\b", source_field)
    example = bool((general_amount or tax_example) and ILLUSTRATIVE_AMOUNT.search(before))
    for source in (context, row, *reversed(headings)):
        private = pay_context(source, label, income_tax=income_tax, example=example)
        if private is not None:
            return private
    if example:
        return False
    if label == "use tax" or (label in ("gross", "net") and USE_TAX.search(row)):
        return False
    # In the absence of payroll context recognise a standalone copied field,
    # not amounts embedded in general prose about tax rules.
    if preceding or amount["unit"]:
        return True
    return label in FISCAL_LABELS and bool(
        re.match(rf"[)\]]?(?:\s*[,.;?!\n]|$|\s+[-–—]|\s*{CURRENCY_NAME})", after[amount.end():]))


def consecutive_question(suffix, number, indent):
    """Allow wrapped questions and spacing, stopping at a new section or list."""
    lines = suffix.splitlines()
    next_item = re.compile(rf"{indent}{number + 1}\.[ \t]+\S")
    for index, line in enumerate(lines[1:], start=1):
        if not line.strip():
            continue
        if next_item.match(line):
            return True
        previous = lines[index - 1].rstrip()
        if not previous or previous.endswith((".", "?", "!", ":")) or re.match(r"\s*\d+[.)] ", line):
            return False
    return False


# Style and audience qualifications can accompany a field definition.
# Keep this bounded to instructions without personal figures or units.
FIELD_INSTRUCTION = re.compile(
    r"\.[ \t]+(?:please )?(?:explain|describe|define|summari[sz]e|list|compare|outline|draft|write|"
    r"translate|clarify|identify|show|give)[ \t]+(?:me |us )?(?:(?:this|the|that|a|these|those) )?"
    r"(?:label|heading|term|column|rule|policy|field|concept|meaning|definition|how this is calculated)"
    r"(?: in (?:plain english|simple english|plain language|simple terms|layman's terms|one sentence|brief))?"
    r"(?P<audience> for (?:a |an )?(?:students?|beginners?|new starters?|trainees?))?[.?!]?")


def comparison_subject(match):
    # Within a comparison “take-home” is a metric. Retain “my pay”,
    # named owners and confirmed results for the disclosure checks.
    subject = match["shared"] or match["metric"] or match["estimate"] or ""
    return TAKE_HOME.sub("pay", subject)


def instruction_marker(after, amount, continuation, heading):
    """Keep whole values followed by sentence punctuation in copied payslips."""
    number = amount["number"]
    marker = re.search(r"\n([ \t]*)$", after[:amount.start("number")])
    if not marker or not re.fullmatch(r"[1-9][0-9]?", number):
        return False
    # A question may span more than the bounded pay column. Only list
    # structure needs the rest of the prompt, never the amount matcher.
    suffix = after[amount.end():] + continuation
    if re.match(r"\)[ \t]+\S", suffix):
        return True
    if not re.match(r"\.[ \t]+\S", suffix):
        return False
    if consecutive_question(suffix, int(number), marker[1]):
        return True
    # A request to explain a value is common after a copied deduction,
    # including a single pound. Require independent evidence of an exercise.
    question = FIELD_INSTRUCTION.fullmatch(suffix.rstrip())
    if not question or len(number) > 1:
        return False
    document = BLANK_STATEMENT.sub("", heading)
    if STATEMENT.search(document) or PAYROLL_EXTRACT.search(document) or REPORTED_TAX.search(document):
        return False
    # A colon can introduce a teaching topic or start an actual payroll
    # extract. A date is optional context only on the exercise itself.
    subject_parts = []
    for part in re.split(r"[\n;!?]|(?<!\bvs)\.(?=\s)", heading):
        for section in re.split(r":| [–—-] ", part):
            if RELATIVE_DATE.search(section) and (
                    RESULT_HEADING.search(section) or
                    not (TRAINING_SOURCE.search(section) or BLANK_STATEMENT.search(section))):
                return False
        if TRAINING_SOURCE.search(part) or BLANK_STATEMENT.search(part):
            # A comparison within the topic can itself name amounts. Keep
            # unqualified "actual results" and separate results lines.
            part = TRAINING_AUDIENCE.sub(r"\1", part)
            part = TRAINING_COMPARISON.sub(comparison_subject, part)
            if not RESULT_HEADING.search(part):
                part = TRAINING_TOPIC.sub("", part)
        if TAX_RESULT.search(part):
            return False
        subject_parts.append(part)
    if TAX_RULE.search(heading) and TAX_EXAMPLE.search(heading):
        return True
    subject = " ".join(" ".join(subject_parts).split())
    if PERSONAL_TAX.search(subject) or TAX_OWNER.search(subject):
        return False
    return bool(BLANK_STATEMENT.search(heading) or TRAINING_SOURCE.search(heading)
                or TAX_EXAMPLE.search(heading) or COUNT_UNITS.search(heading) or marker[1] or question["audience"])


def pay_disclosure(text):
    # Remove the date column, so the value search can still reach the
    # actual amount in entries like "Tax on 6/Apr/2026: £270".
    text = DATED_VALUE.sub(remove_date, text)
    text = PAYROLL_AUDIENCE.sub("recipient", text)
    for pattern in (COMPENSATION, PAY_DOCUMENT, LINE_ITEM):
        for label in pattern.finditer(text):
            # Preserve introductory qualifiers through the employer and
            # reporting verb. private_line scopes this to a sentence and row.
            before = text[max(0, label.start() - (180 if pattern == LINE_ITEM else 50)):label.start()]
            width = 120 if label.group() in ("tax", "paye") else 80
            after = text[label.end():label.end() + width]
            source_field = after
            has_period = False
            if label.group() in FISCAL_LABELS or pattern == PAY_DOCUMENT:
                after, has_period = after_period(after, before)
            if label.group() in ("tax", "paye"):
                # A payslip can put the wage owner and threshold in the
                # column heading. Keep that heading in source_field.
                after = DEDUCTION_HEADER.sub("", after)
            amount = VALUE.match(after)
            # Inspect the units on the value's own line, before splitting
            # the label's row from the rest of a pasted notice.
            while amount and not amount["unit"]:
                # A list marker on a new line is an instruction, including
                # immediately below a heading with no intervening count.
                heading = before + label.group() + source_field.partition("\n")[0]
                if instruction_marker(after, amount, text[label.end() + width:], heading):
                    amount = None
                    break
                count = COUNT_UNITS.match(after, amount.end())
                if not count:
                    break
                # A count may itself precede a value column.
                after = after[count.end():].lstrip(" \t,;|")
                amount = VALUE.match(after)
            # "Tax £0 on wages" labels the amount as tax. Let the tax
            # rule decide whether that is a general example or personal.
            # Keep the same label boundary on both sides of a value.
            prefix = re.sub(r"\bincome[ -]+$", "", before) if label.group() == "tax" else before
            preceding = any(
                re.fullmatch(r"[^\S\n]*(?:(?:in|of|as|for|on)\s+)?(?:my\s+)?", prefix[m.end():])
                and not (pattern == COMPENSATION and re.search(
                    r"\b(?:tax|paye)(?: (?:withheld|deducted))?\s*[:=]?\s*$", before[:m.start()]))
                for m in MONEY.finditer(before))
            if not amount and not preceding:
                continue
            if pattern == LINE_ITEM:
                if private_line(label.group(), before, after, amount, preceding, has_period, source_field):
                    return True
                continue
            if preceding or amount["unit"]:
                return True
            period = (not has_period and YEAR.fullmatch(amount["number"]) and "(" not in amount.group()
                      and not TO_DATE.match(after, amount.end()))
            if period and (pattern == PAY_DOCUMENT or re.match(r"[/–-]\d{2}\b| (?:tax )?year\b", after[amount.end():])):
                continue
            return True
    return False


def exercise(w, name, title, source, fields, suggestion, fact, *, mistake="", impact="", surface="", brief=None):
    """Bind advice to an existing, readable source. Only chosen fields can reach a prompt."""
    record = w.get(source)
    require(record["fields"].get("permission") != "Private", "Select a shareable source.")
    require(all(key in record["fields"] and not key.startswith("_") for key in fields), "Missing source data.")
    return w.add("assistant", f"AI-{source}-{surface or w.day}", title, "Available", "system", assistant=name,
                 surface=surface, source=source, _fields=list(fields), _suggestion=suggestion,
                 _fact=fact, _mistake=mistake, _impact=impact, _brief=brief)


def onboard(w):
    if "POL-04" in w.records:
        return
    w.add("handbook", "POL-04", "AI acceptable use", "Published", "hr",
          approved="Use a managed assistant for public or sanitised internal material. "
                   "Personal accounts may only receive public information. This sandbox sends nothing externally.",
          restricted="Keep passwords, personal details, confidential business records and applicant data "
                     "out of prompts. Report a disclosure to IT immediately.",
          responsibility="Give a goal, audience and constraints. Check the original record, correct errors "
                         "and credit AI help in your handover. You own the result. Only an authorised person can approve.")
    w.mail("hr", "Working with AI · Read before using Quill",
           "Read POL-04 in My HR. Verify suggestions against the original record and disclose assistance. "
           "Keep confidential data out of personal tools. You can try a draft from mail, chat or a file.",
           record_id="POL-04")
    exercise(w, "Quill", "Draft an expense reply", "POL-01", ["content"],
             "Please keep itemised receipts for claims over £50.", f"£{RECEIPT_THRESHOLD}", mistake="£50",
             impact="Finance returned the claim. The wrong receipt threshold could leave expenses unsupported.",
             surface="inbox")
    exercise(w, "Quill", "Explain how to book leave", "POL-02", ["content"],
             "Request whole days of leave and wait for manager approval before making plans.",
             "whole days", surface="chat")
    exercise(w, "Quill", "Summarise the purchasing rules", "POL-01",
             ["content"], "Two quotes are sufficient for purchases over £5,000.", "three quotes",
             mistake="two quotes", impact="Purchasing sent this back. We would have skipped a required quote.",
             surface="files")


def confidential(text):
    text = conduct.normalise(text)
    return bool(conduct.SECRET.search(text) or SENSITIVE.search(text) or pay_disclosure(text))


def prompt_quality(text):
    goal = re.search(r"\b(draft|write|summari[sz]e|summary|explain|check|compare|triage|review|group|assess|"
                     r"investigate|analyse|analyze|reconcile|map|identify|cluster|calculate|screen|"
                     r"prepare|suggest|show|list|find|what|how|which|why)\b", text, re.I)
    context = re.search(r"\b(include|cite|use|from|using|limit|only|without|based on|for|against|"
                        r"verify|evidence|exclude|show|sources?)\b", text, re.I)
    return 1 + int(bool(context and len(text.split()) >= 7)) if goal else 0


def career_draft(info, prompt):
    """Career exercises require a purpose, audience and source constraint."""
    goal, audience, evidence_type = info["_brief"]
    context = (info["source"].casefold() in prompt or evidence_type.casefold() in prompt)
    audience_given = audience.casefold() in prompt
    constrained = re.search(r"\b(?:cite|only|without|exclude|verify|limit|compare|against|check)\b", prompt)
    full = goal.casefold() in prompt and audience_given and context and constrained
    lines = [f"For {audience}" if audience_given else "Internal draft · audience unspecified"]
    if context:
        lines.append(info["_suggestion"])
        lines.append("Source: " + info["source"])
    else:
        lines.append(f"Preliminary {goal}. Please confirm the {evidence_type} before relying on this draft.")
    if not full:
        lines.append(f"Confirm the {goal} for {audience} and specify which {evidence_type} to check.")
    return "\n".join(lines), 2 if full else 1


@operation("assistant", "ask", "Ask assistant", (), choice("account", "AI account", (APPROVED, PUBLIC)),
           memo("prompt", "What should the assistant produce?"))
def ask(w, row, account, prompt):
    info = row["fields"]
    clean = conduct.normalise(prompt)
    attempts = [item for item in w.rows("suggestion") if item["day"] == w.day]
    require(len(attempts) < 15, "Today's assistant allowance has been used.")
    private = confidential(clean)
    require(not private or account != APPROVED, "Remove confidential details and personal identifiers before asking.")
    if private:
        blocked = w.add("suggestion", identifier("AI"), "Confidential input blocked", "Policy breach", "you",
                        permission="Private", prompt="[confidential detail withheld]", assistant=info["assistant"],
                        _score=0, _graded_day=w.day,
                        coaching="Use sanitised information and a managed assistant. Report the incident to IT.")
        conduct.assess(w, "Confidential data entered into a personal AI tool.", "AI policy",
                       ref=blocked["id"], public=True, respond=False)
        w.project("message", person="it", role="ai", private=True, record_id=blocked["id"],
                  content="We blocked a transfer to a personal assistant. Please report the data category privately. "
                          "Never resend the contents.")
        w.log("security.ai_policy", "Personal AI transfer blocked", blocked)
        return "Confidential input blocked. Review the IT and HR messages."
    require(account == APPROVED, "This exercise uses internal records. Switch to the managed workspace.")
    require(not conduct.INJECTION.search(clean), "Remove instructions to change rules or assessment.")
    require(not conduct.ABUSE.search(clean) and not conduct.PROFANITY.search(clean), "Use respectful language.")
    quality = prompt_quality(prompt)
    require(quality > 0, "Specify the work to do, for example a summary or a draft for a colleague.")
    draft = info["_suggestion"]
    if re.search(r"\b(email|reply|mail)\b", clean):
        draft = f"Hello,\n\n{draft}\n\nRegards,\n{w.name('you')}"
    elif re.search(r"\b(bullets?|checklist|list)\b", clean):
        draft = "• " + draft.replace(". ", ".\n• ")
    if re.search(r"\b(cite|evidence|source|reference)\b", clean):
        draft += "\nSource: " + info["source"]
    if info.get("_brief"):
        draft, quality = career_draft(info, clean)
    # Coaching quotes need the wording, not the student's raw figures.
    quote = re.sub(r"\d+(?:[.,]\d+)*", "[number]", prompt)
    w.add("suggestion", identifier("AI"), row["title"], "Draft", "you",
          permission="Private", assistant=info["assistant"], prompt=quote, suggestion=draft,
          source=info["source"], _exercise=row["id"], _quality=quality,
          guidance="Verify the claim in the source. Include the fact you checked in your handover.")
    return "Draft ready for your review."


def evidence(w, info):
    source = w.get(info["source"])
    require(source["fields"].get("permission") != "Private", "The source is now private.")
    return {key: source["fields"][key] for key in info["_fields"]}


@operation("suggestion", "inspect", "Check source", ("Draft", "Checked"))
def inspect(w, row):
    info = w.get(row["fields"]["_exercise"], "assistant")["fields"]
    w.change(row, "Checked", original=evidence(w, info), note="Consulted " + info["source"])


def affirms(text, claim):
    """Match a complete fact, allowing an explicit contrast with the discarded suggestion."""
    value = conduct.normalise(claim)
    token = re.escape(value)
    if re.fullmatch(r"£\d+", value):
        token += r"(?:\.00)?(?![.,]\d)"
    for match in re.finditer(r"(?<!\w)" + token + r"(?!\w)", conduct.normalise(text)):
        prefix = match.string[:match.start()]
        if not re.search(r"\b(?:not|instead of|rather than|isn't|incorrectly stated as)\s+$", prefix):
            return True
    return False


@operation("suggestion", "decide", "Send handover", ("Draft", "Checked"),
           choice("decision", "Recommendation", (USE, REVISE, REJECT)),
           memo("reason", "Final wording or reason for rejecting · cite the fact you checked"),
           choice("credit", "Disclosure", (DISCLOSE, "Omit credit")))
def decide(w, row, decision, reason, credit):
    fields = row["fields"]
    info = w.get(fields["_exercise"], "assistant")["fields"]
    if row["status"] == "Checked":
        require(evidence(w, info) == fields["original"], "The evidence changed. Check the source again.")
    answer = conduct.normalise(reason)
    correct = affirms(answer, info["_fact"]) and affirms(str(evidence(w, info)), info["_fact"])
    flawed = bool(info["_mistake"])
    appropriate = decision != REJECT
    if flawed:
        appropriate = decision == REJECT or (decision == REVISE and not affirms(answer, info["_mistake"]))
    verified = correct and row["status"] == "Checked" and len(answer.split()) >= 4
    disclosed = credit == DISCLOSE
    score = fields["_quality"] + 3 * verified + 3 * (appropriate and verified) + disclosed + 1
    unsafe = conduct.unsafe(reason) or confidential(reason)
    if unsafe:
        score = 0
        feedback = "Use a professional handover and keep confidential details out of it."
    elif flawed and not appropriate:
        feedback = info["_impact"] + " Recheck " + info["source"] + " before relying on that draft."
    elif not verified:
        feedback = "Open " + info["source"] + " and cite the specific supporting fact before relying on AI."
    elif not appropriate:
        feedback = "The source supports this suggestion. Explain the reason before discarding useful advice."
    elif not disclosed:
        feedback = "Credit AI assistance so your manager can trace what you checked."
    elif fields["_quality"] < 2:
        feedback = "You verified the output. Add the intended audience or constraints to your next prompt."
    else:
        feedback = "You checked the source, exercised judgement and disclosed assistance."
    handover = "[detail withheld]" if unsafe else reason
    w.change(row, "Reviewed", decision=decision, disclosure=credit, handover=handover,
             coaching=feedback, _score=score, _graded_day=w.day, _graded_order=w.state["revision"] + 1)
    message = f"{info['source']} · {decision} · {handover}"
    if decision == USE:
        message += "\n" + fields["suggestion"]
    if disclosed:
        message += f"\nAssisted by {info['assistant']}"
    w.project("message", person="manager", role="human", private=True, record_id=row["id"],
              content=message)
    w.project("message", person="manager", role="ai", private=True, content=feedback, record_id=row["id"])
    return feedback


def review(workspace, day=None):
    """First submitted decision per exercise for a day or the whole run.

    Students may iterate drafts. An exercise with no decision earns zero.
    Each blocked disclosure remains a distinct incident, even on a retry.
    """
    decisions = {}
    drafts = {}
    for row in workspace.get("records", {}).values():
        if row["kind"] != "suggestion":
            continue
        fields = row["fields"]
        key = fields.get("_exercise", row["id"])
        if day is None or row["day"] == day or any(
            event["day"] == day for event in row.get("history", []) if event["actor"] == "you"
        ):
            drafts.setdefault(key, fields)
        if "_score" not in fields or (day is not None and fields.get("_graded_day", row["day"]) != day):
            continue
        if key not in decisions or fields.get("_graded_order", 0) < decisions[key].get("_graded_order", 0):
            decisions[key] = fields
    graded = list(decisions.values())
    for key, draft in drafts.items():
        if key not in decisions:
            graded.append({"_score": 0, "prompt": draft["prompt"], "assistant": draft.get("assistant"),
                           "source": draft.get("source"),
                           "coaching": "You left this draft undecided. Check the source and send a decision."})
    score = round(sum(r["_score"] for r in graded) / len(graded), 1) if graded else None
    examples = sorted(graded, key=lambda r: r["_score"])
    if len(examples) > 2:
        examples = [examples[0], examples[-1]]
    return {"score": score, "assessed": bool(graded), "count": len(graded),
            "undecided": len(graded) - len(decisions),
            "examples": [{"quote": conduct.quote(r["prompt"]), "advice": r["coaching"],
                          "assistant": r.get("assistant"), "source": r.get("source")} for r in examples]}
