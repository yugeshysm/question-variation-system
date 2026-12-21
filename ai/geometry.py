"""Checks for direct two-dimension rectangle problems with matching units."""
import re
from decimal import Decimal


_DIMENSION = re.compile(
    r"(?<![\w.,/+-])(\d{1,8}(?:\.\d{1,4})?)\s*"
    r"(mm|cm|km|m|inches|inch|feet|ft|meters?|metres?|centimeters?|centimetres?)\b", re.I
)


def dimensions(text):
    matches = _DIMENSION.findall(text)
    if len(matches) != 2 or len(re.findall(r"\d+(?:\.\d+)?", text)) != 2:
        return None
    units = []
    for _, unit in matches:
        unit = unit.lower()
        if unit.startswith("centim"):
            unit = "cm"
        elif unit.startswith("met"):
            unit = "m"
        elif unit.startswith("inch"):
            unit = "in"
        elif unit == "feet":
            unit = "ft"
        units.append(unit)
    a, b = (Decimal(value) for value, _ in matches)
    if units[0] != units[1] or not a or not b:
        return None
    return a, b, units[0]


def rectangle_task(text):
    if not re.search(r"\brectang(?:le|ular)\b", text, re.I):
        return None
    if re.search(r"\b(?:prism|volume|surface|cost|remaining|shaded|difference|ratio|convert|increase|decrease|scale|diagonal|border|excluding|box|cube)\b", text, re.I):
        return None
    operations = set(re.findall(r"\b(area|perimeter)\b", text.lower()))
    if len(operations) != 1 or not dimensions(text):
        return None
    return operations.pop()


def valid_rectangle(task, question, answer):
    if rectangle_task(question) != task:
        return False
    a, b, unit = dimensions(question)
    expected = a * b if task == "area" else 2 * (a + b)
    # Require the full equation so an unrelated correct number cannot pass.
    normalized = answer.lower().replace("×", "*").replace("²", "^2")
    normalized = re.sub(r"\s+", "", normalized.rstrip(". "))
    parts = normalized.split("=")
    if len(parts) != 2:
        return False
    left, right = parts
    numbers = re.findall(r"\d+(?:\.\d+)?", left)
    if len(numbers) != 2 + int(task == "perimeter"):
        return False
    x, y = numbers[-2:]
    if sorted((Decimal(x), Decimal(y))) != sorted((a, b)):
        return False
    formula = f"{x}*{y}" if task == "area" else f"2*({x}+{y})"
    suffix = unit + ("^2" if task == "area" else "")
    return (left == formula and right.endswith(suffix)
            and bool(re.fullmatch(r"\d+(?:\.\d+)?", right[:-len(suffix)]))
            and Decimal(right[:-len(suffix)]) == expected)
