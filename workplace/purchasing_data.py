"""Orderwell's May intake. Supplier bids and monetary limits are in pence."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Bid:
    supplier: str
    unit: int
    freight: int
    delivery: str
    terms: str


OFFERS = {
    "Q-901": Bid("Hollin Devices", 74900, 24000, "2026-05-28", "30 days"),
    "Q-902": Bid("Fenbridge IT", 80475, 9500, "2026-05-19", "30 days"),
    "Q-903": Bid("Beacon Workstations", 81800, 29000, "2026-05-19", "14 days"),
}
LAPTOPS = 20
DEADLINE = "2026-05-19"
BUDGET = 1_650_000
CENTRE = "ENG-42"
MISSING = 4
REVISED_DATE = "2026-05-26"
CONTROLS = {
    "Finance": ("director", "Registered company and VAT number match the payee."),
    "Legal": ("manager", "Signed terms, data processing agreement and insurance are in force."),
    "Security": ("it", "Encryption and access controls reviewed. No critical gaps."),
}
PACK = {
    "REG-82": ("Company extract", "Ringstead Support Ltd · incorporated in England · 08326142"),
    "VAT-82": ("Tax certificate", "Ringstead Support Ltd · GB 112 0389 42 · name matches payee"),
    "INS-81": ("Old insurance schedule", "Cover expired 30 April 2026 · £2m indemnity"),
    "SEC-82": ("Security questionnaire", "MFA enforced · disk encryption · UK hosting · annual review"),
}
RENEWED = ("Insurance renewal", "Cover to 30 April 2027 · £2m indemnity · Ringstead Support Ltd")
POLICY = (
    "Compare three independent bids above £5,000. Include freight and check the need-by date. "
    "Engineering cost centre ENG-42. Approval by team lead below £10,000, Head of Procurement "
    "from £10,000 and CFO from £50,000. Never split a commitment.\n\n"
    "Match exact quantities and prices including freight. Only the warehouse can confirm delivery. "
    "Only Finance may release payment. Obtain Finance, Legal and Security clearance before signing.\n\n"
    "Get a PO before committing spend. Never backdate one. Report any earlier purchase with "
    "the original receipt for a retrospective review by the manager and Finance."
)
