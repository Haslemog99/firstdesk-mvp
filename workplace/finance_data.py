"""Server-owned source documents and policies for the April accounting scenario."""
from dataclasses import dataclass


@dataclass(frozen=True)
class SupplierBill:
    supplier: str
    invoice: str
    order: str
    net: int
    description: str
    source: str
    vat_percent: int = 20

    @property
    def gross_pence(self):
        return self.net * (100 + self.vat_percent)

    @property
    def tax_code(self):
        return {20: "Standard 20%", 5: "Reduced 5%", 0: "Zero 0%"}[self.vat_percent]


BILLS = {
    "AP-301": SupplierBill("Pinewood Supplies", "SUP-4091", "PO-4091", 4000, "Stationery", "Supplier portal"),
    "AP-302": SupplierBill("Pinewood Supplies", "SUP-4091", "PO-4091", 4000, "Stationery", "OCR · forwarded PDF"),
    "AP-303": SupplierBill("CloudHost Ltd", "SUP-4092", "PO-4092", 1295, "Hosting", "Supplier portal"),
    "AP-304": SupplierBill("Premier Couriers", "SUP-4093", "PO-4093", 510, "Delivery", "OCR · scanned"),
}
SUPPLIER_EXTENSION = "82"
RECEIPT_THRESHOLD = 25
RECEIPT_WORDS = "twenty-five"
COST_CODES = {"Stationery": "5001", "Printing": "5001", "Hosting": "5010", "Delivery": "5020"}
ACCOUNTS = {
    "1001": "Bank", "1002": "Reserve", "1100": "Trade receivables", "1200": "VAT recoverable",
    "2100": "Wages payable", "2200": "VAT payable", "2300": "Trade payables", "2350": "Accruals",
    "5001": "Office supplies", "5006": "Travel", "5010": "IT services",
    "5020": "Logistics", "5025": "Bank charges", "5030": "Utilities", "4000": "Sales", "5040": "Payroll",
    "3000": "Capital",
}
EXPENSES = ("5001", "5006", "5010", "5020", "5025", "5030")
DATES = ("2026-04-24", "2026-04-27", "2026-04-28", "2026-04-29", "2026-04-30")
OPENING = {"1001": 84093.70, "1100": 2590, "3000": -86683.70}
