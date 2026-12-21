"""Safe AST-based math engine for spoken and typed expressions (extracted from Section 6 of Mr_White.ipynb)."""

import ast
import math
import operator
import re

NUMBER_UNITS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
}
NUMBER_TENS = {
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}
NUMBER_SCALES = {"thousand": 1_000, "million": 1_000_000}
DIGIT_WORDS = {w: v for w, v in NUMBER_UNITS.items() if v < 10}      # used after "point"
ALL_NUMBER_WORDS = set(NUMBER_UNITS) | set(NUMBER_TENS) | set(NUMBER_SCALES) | {"hundred"}

# Spoken operator phrases -> symbols (order matters: longer phrases first)
OPERATOR_PHRASES = [
    (r"\bmultipl(?:y|ied) by\b", " * "),
    (r"\bdivide(?:d)? by\b",     " / "),
    (r"\btimes\b",               " * "),
    (r"\bplus\b",                " + "),
    (r"\b(?:minus|negative)\b",  " - "),
    (r"\bover\b",                " / "),
]

# Words speech models often write instead of a number word, fixed ONLY next to an operator
HOMOPHONES = {"to": "2", "too": "2", "for": "4", "won": "1", "ate": "8"}

MAX_EXPRESSION_LENGTH = 80


def words_to_numbers(text):
    """Convert runs of English number words to digits: 'twenty five' -> '25'."""
    tokens = text.split()
    out, total, current, in_number, i = [], 0, 0, False, 0

    def flush():
        nonlocal total, current, in_number
        if in_number:
            out.append(str(total + current))
        total, current, in_number = 0, 0, False

    while i < len(tokens):
        tok = tokens[i]
        nxt = tokens[i + 1] if i + 1 < len(tokens) else ""

        if tok in NUMBER_UNITS:
            if in_number and current % 10 != 0:          # "five three" = two separate numbers
                flush()
            current += NUMBER_UNITS[tok]
            in_number = True
        elif tok in NUMBER_TENS:
            if in_number and current % 100 != 0:         # "twenty thirty" = two numbers
                flush()
            current += NUMBER_TENS[tok]
            in_number = True
        elif tok == "hundred":
            current = (current or 1) * 100
            in_number = True
        elif tok in NUMBER_SCALES:
            total += (current or 1) * NUMBER_SCALES[tok]
            current, in_number = 0, True
        elif tok == "a" and nxt in ("hundred", "thousand", "million"):
            pass                                          # "a hundred" -> the scale word handles it
        elif tok == "and" and in_number and nxt in ALL_NUMBER_WORDS:
            pass                                          # "one hundred and five"
        elif tok == "point" and in_number and nxt in DIGIT_WORDS:
            whole, digits, j = total + current, "", i + 1
            while j < len(tokens) and tokens[j] in DIGIT_WORDS:
                digits += str(DIGIT_WORDS[tokens[j]])
                j += 1
            out.append(f"{whole}.{digits}")
            total, current, in_number = 0, 0, False
            i = j
            continue
        else:
            flush()
            out.append(tok)
        i += 1

    flush()
    return " ".join(out)


def normalize_math_text(text):
    """Turn a spoken or typed math sentence into symbols and digits."""
    text = text.lower().replace("\u00d7", "*").replace("\u00f7", "/").replace("\u2212", "-")
    text = re.sub(r"(?<=[a-z])-(?=[a-z])", " ", text)             # twenty-five -> twenty five
    for pattern, symbol in OPERATOR_PHRASES:
        text = re.sub(pattern, symbol, text)

    # Homophone repair, only when touching an operator symbol
    tokens = text.split()
    for idx, tok in enumerate(tokens):
        if tok in HOMOPHONES:
            before = tokens[idx - 1] if idx > 0 else ""
            after = tokens[idx + 1] if idx + 1 < len(tokens) else ""
            if before in ("+", "-", "*", "/") or after in ("+", "-", "*", "/"):
                tokens[idx] = HOMOPHONES[tok]
    text = " ".join(tokens)

    text = words_to_numbers(text)
    text = re.sub(r"(?<=\d)\s*x\s*(?=\d)", " * ", text)           # "5 x 3" -> "5 * 3"
    text = re.sub(r"(?<![\d.])0+(?=\d)", "", text)                # "05" -> "5" (Python rejects leading zeros)
    return text


# ---- Safe evaluator: whitelist of allowed operations ----
_BINARY_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}
_UNARY_OPS = {ast.UAdd: operator.pos, ast.USub: operator.neg}


def _eval_node(node):
    """Evaluate a parsed expression tree, accepting ONLY numbers and + - * /."""
    if isinstance(node, ast.Expression):
        return _eval_node(node.body)
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):   # excludes True/False/strings
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _BINARY_OPS:
        return _BINARY_OPS[type(node.op)](_eval_node(node.left), _eval_node(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        return _UNARY_OPS[type(node.op)](_eval_node(node.operand))
    raise ValueError(f"Unsupported element: {type(node).__name__}")


def format_number(value):
    """Print 8.0 as '8' and 0.30000000000000004 as '0.3'."""
    if isinstance(value, int) or float(value).is_integer():
        return str(int(value))
    return f"{value:.6f}".rstrip("0").rstrip(".")


def solve_math(text):
    """Return (status, payload). status is 'none', 'ok', 'zero' or 'invalid'."""
    normalized = normalize_math_text(text)
    count_numbers = lambda c: len(re.findall(r"\d+(?:\.\d+)?", c))
    candidates = [c.strip() for c in re.findall(r"[\d.+\-*/() ]+", normalized)]
    candidates = [c for c in candidates if re.search(r"[+\-*/]", c) and count_numbers(c) >= 1]
    if not candidates:
        return ("none", None)

    # prefer candidates with two or more numbers, then the longest one
    expression = max(candidates, key=lambda c: (count_numbers(c) >= 2, len(c)))
    if len(expression) > MAX_EXPRESSION_LENGTH:
        return ("invalid", expression)
    try:
        tree = ast.parse(expression, mode="eval")
        pretty = ast.unparse(tree.body).replace("*", "\u00d7").replace("/", "\u00f7")
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return ("invalid", expression)                            # e.g. "five plus"
    if count_numbers(expression) < 2:
        return ("none", None)                                     # a lone "-1" is not a calculation
    try:
        value = _eval_node(tree)
    except ZeroDivisionError:
        return ("zero", pretty)
    except (ValueError, RecursionError, MemoryError, OverflowError):
        return ("invalid", pretty)
    if isinstance(value, float) and not math.isfinite(value):
        return ("invalid", pretty)
    return ("ok", (pretty, format_number(value)))
