"""Branchline's checkout fixture. Interpret only the arithmetic in a return expression."""
import ast
import operator

from tool_dispatch import ActionError, require


BASE = "price * qty + delivery - voucher"
SOURCE = "def total(price, qty, delivery, voucher):\n    return "
INPUTS = ("price", "qty", "delivery", "voucher")
OPERATORS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul}
GUIDE = (
    "Edit the return expression in pence. Use price, qty, delivery, voucher, integers, +, - and *, "
    "min(a, b), max(a, b) and a conditional such as 'price if qty else 0'. "
    "Vouchers apply to merchandise only. Charge delivery once per non-empty basket. Empty baskets cost 0."
)
EXAMPLES = (
    ("Support replay", (800, 2, 350, 1800), 350),
    ("One item", (875, 1, 450, 0), 1325),
    ("Multiple items", (1250, 3, 250, 500), 3500),
    ("Free shipping", (495, 4, 0, 2000), 0),
    ("Exact discount", (300, 3, 450, 900), 450),
    ("No items", (500, 0, 395, 0), 0),
)


def expression(formula):
    """Translate a bounded syntax tree to arithmetic. Never execute student code."""
    require(len(formula) <= 180 and not any(c in formula for c in "\r\n#"), GUIDE)
    try:
        tree = ast.parse(formula, mode="eval").body
    except (SyntaxError, ValueError, RecursionError):
        raise ActionError("Enter a single checkout expression. " + GUIDE) from None
    require(sum(1 for _ in ast.walk(tree)) <= 60, "Simplify the expression to one return value.")

    def translate(node):
        if isinstance(node, ast.Name) and node.id in INPUTS:
            return lambda values: values[node.id]
        if isinstance(node, ast.Constant) and type(node.value) is int and 0 <= node.value <= 100000:
            return lambda values: node.value
        if isinstance(node, ast.BinOp) and type(node.op) in OPERATORS:
            operation = OPERATORS[type(node.op)]
            left, right = translate(node.left), translate(node.right)
            return lambda values: operation(left(values), right(values))
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id in ("min", "max") and len(node.args) == 2 and not node.keywords):
            operation = min if node.func.id == "min" else max
            left, right = map(translate, node.args)
            return lambda values: operation(left(values), right(values))
        if isinstance(node, ast.IfExp):
            condition = translate(node.test)
            yes, no = translate(node.body), translate(node.orelse)
            return lambda values: yes(values) if condition(values) else no(values)
        raise ActionError(GUIDE)

    return translate(tree)


def test_output(formula, regression=None):
    calculate = expression(formula)
    examples = list(EXAMPLES)
    if regression:
        examples.append(("Your regression", regression["basket"], regression["expected"]))
    failures = []
    for name, basket, expected in examples:
        actual = calculate(dict(zip(INPUTS, basket)))
        if actual != expected:
            failures.append(f"FAIL {name} · total{tuple(basket)} expected {expected}, received {actual}")
    return not failures, "\n".join([f"{len(examples) - len(failures)}/{len(examples)} tests passed", *failures])


def regression_case(price, delivery, voucher, expected):
    require(price > 0 and delivery > 0 and expected == 0,
            "Use a positive item price and delivery charge. With no items, neither should be billed.")
    basket = [price, 0, delivery, voucher]
    require(expression(BASE)(dict(zip(INPUTS, basket))) != expected,
            "That basket already passes on the original code. Try a voucher different from delivery.")
    return {"basket": basket, "expected": expected}
