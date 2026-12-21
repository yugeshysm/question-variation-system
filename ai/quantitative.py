"""Checks for direct translational kinetic energy questions in SI units."""
import re
from decimal import Decimal


def kinetic_inputs(question):
    text = question.lower()
    if "kinetic energy" not in text or re.search(
        r"\b(rotational|change|increase|decrease|loss|relativistic|difference|percent|ratio|total)\b", text
    ):
        return None
    if len(re.findall(r"\d+(?:\.\d+)?", text)) != 2:
        return None
    number = r"(?<![\w.,/+-])(\d{1,6}(?:\.\d{1,3})?)\s*"
    mass = re.search(number + r"kg\b", text)
    speed = re.search(number + r"m/s\b", text)
    if mass and speed:
        return Decimal(mass[1]), Decimal(speed[1])
    return None


def valid_energy(question, answer):
    inputs = kinetic_inputs(question)
    if inputs is None:
        return False
    mass, speed = inputs
    value = mass * speed * speed / 2
    normalized = answer.strip().rstrip(".").replace("²", "^2").replace("×", "*")
    equation = re.fullmatch(
        r"(?:0\.5|1/2)\s*\*\s*(\d+(?:\.\d+)?)\s*\*\s*(\d+(?:\.\d+)?)"
        r"\s*\^2\s*=\s*(\d+(?:\.\d+)?)\s*J", normalized
    )
    return bool(equation and tuple(map(Decimal, equation.groups())) == (mass, speed, value))
