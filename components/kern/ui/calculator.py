"""Small bounded decimal grammar for local Searchlight answers."""
from decimal import Decimal, DecimalException, Inexact, Underflow, localcontext
import re

PREFIX = re.compile(r"^(?:calculate|calc|what is)\s+", re.IGNORECASE)
NUMBER = r"(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?|\.[0-9]+"
TOKEN = re.compile(rf"\s*(?:(?P<number>{NUMBER})|(?P<symbol>[()+*/%\-])|(?P<of>of\b))", re.IGNORECASE)
TRANSLATION = str.maketrans({"×": "*", "÷": "/", "−": "-"})


class Expression:
    def __init__(self, source):
        self.items = []
        self.position = 0
        pos = 0
        while pos < len(source):
            item = TOKEN.match(source, pos)
            if item is None:
                raise ValueError("Use decimal numbers, arithmetic signs and parentheses. Group thousands in threes.")
            self.items.append(item.group(item.lastgroup).lower())
            if len(self.items) > 64:
                raise ValueError("Use at most 64 numbers and arithmetic signs.")
            pos = item.end()

    def take(self, *choices):
        if self.position < len(self.items) and self.items[self.position] in choices:
            item = self.items[self.position]
            self.position += 1
            return item
        return None

    def sum(self, depth=0):
        value = self.product(depth)
        while op := self.take("+", "-"):
            term = self.product(depth)
            value = value + term if op == "+" else value - term
        return value

    def product(self, depth):
        value = self.factor(depth)
        while op := self.take("*", "/"):
            term = self.factor(depth)
            if op == "/" and term.is_zero():
                raise ValueError("Division by zero has no result. Change the divisor.")
            value = value * term if op == "*" else value / term
        return value

    def factor(self, depth):
        if depth > 8:
            raise ValueError("Use at most eight nested parentheses or percentages.")
        sign = self.take("+", "-")
        if self.take("("):
            value = self.sum(depth + 1)
            if not self.take(")"):
                raise ValueError("Add a closing parenthesis.")
        elif self.position < len(self.items) and re.fullmatch(NUMBER, self.items[self.position]):
            literal = self.items[self.position].replace(",", "")
            if len(literal.replace(".", "")) > 24:
                raise ValueError("Use at most 24 digits per number.")
            self.position += 1
            value = Decimal(literal)
        else:
            raise ValueError("Enter a number on each side of the arithmetic sign.")
        if self.take("%"):
            value /= Decimal(100)
            if self.take("of"):
                value *= self.factor(depth + 1)
        return -value if sign == "-" else value


def inline_answer(query):
    """Return no match for ordinary searches, or a renderable decimal answer/error."""
    original = query.strip()
    prefix = PREFIX.match(original)
    expr = (original[prefix.end():] if prefix else original).strip()
    if prefix and expr.endswith("?"):
        expr = expr[:-1].rstrip()
    expr = expr.translate(TRANSLATION)
    if not re.search(r"[0-9]", expr) or re.search(r"[^0-9.,%+*/()^\s-]", re.sub(r"\bof\b", "", expr, flags=re.IGNORECASE)):
        return {}
    # Leave dates and single numeric search terms available to ordinary search.
    if not prefix and (not re.search(r"[%+*/()^\-]", expr) or re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", expr) or re.fullmatch(rf"[+-](?:{NUMBER})", expr)):
        return {}
    try:
        if len(expr) > 180:
            raise ValueError("Use a calculation of 180 characters or fewer.")
        if "^" in expr or "**" in expr:
            raise ValueError("Powers are unavailable. Use addition, subtraction, multiplication or division.")
        form = Expression(expr)
        with localcontext() as context:
            context.prec = 28
            context.Emax, context.Emin = 48, -48
            context.traps[Underflow] = True
            context.clear_flags()
            value = form.sum()
            if form.position != len(form.items):
                raise ValueError("Check the arithmetic signs, parentheses and percentage placement.")
            if not value.is_finite() or (not value.is_zero() and abs(value.adjusted()) > 48):
                raise ValueError("This result is outside the calculator’s decimal range.")
            if value.is_zero():
                value = Decimal(0)
            raw = format(value, "f")
            if "." in raw:
                raw = raw.rstrip("0").rstrip(".")
            return {"value": raw, "display": format(Decimal(raw), ",f"), "rounded": context.flags[Inexact]}
    except ValueError as exc:
        return {"error": str(exc)}
    except DecimalException:
        return {"error": "The calculation exceeds the supported decimal range."}
