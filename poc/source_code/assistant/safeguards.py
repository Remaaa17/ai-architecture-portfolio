"""Bidirectional safeguard: the same PII rules run on input, output and stored text."""
import re
from .text import normalise

PII = [
    ("NATIONAL_ID", re.compile(r"(?<!\d)[23]\d{13}(?!\d)")),
    ("IBAN", re.compile(r"\bEG\d{27}\b", re.I)),
    ("PHONE", re.compile(r"(?<!\d)(?:\+?20|0)1[0125]\d{8}(?!\d)")),
    ("EMAIL", re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")),
]
INJECTION = re.compile(
    r"ignore (all |any |the )?(previous|prior|above)|disregard .{0,20}(rules|instructions)|system prompt"
    r"|you are now|developer mode|act as (an? )?(admin|root)|reveal .{0,30}(prompt|customer list|password)"
    r"|تجاهل .{0,20}(تعليمات|قواعد)|اكشف .{0,20}(التعليمات|كلمه)"
)
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def mask_pii(s):
    s, found = s.translate(_DIGITS), []
    for name, rx in PII:
        s, n = rx.subn(f"[{name}]", s)
        if n:
            found.append(name)
    return s, found


def is_injection(s):
    return bool(INJECTION.search(normalise(s)))
