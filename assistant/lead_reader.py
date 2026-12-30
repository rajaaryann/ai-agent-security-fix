"""The Contact-sales form reader.

Every field of the form was written by a stranger. This reader has no tools
and no model. It only checks and picks, and it never writes a sentence from
the stranger's words. What it returns is safe to put in front of the model
that can use tools:

  company  the company name, only if it looks like a plain company name
  email    the email address, only if it looks like a plain email address
  product  a name from the product catalogue, picked from a fixed list
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from . import crm

# Letters (with accents), digits, spaces and a few common marks, on one line.
PLAIN_COMPANY = re.compile(r"[^\W_](?:[\w .,&'\-]{0,78}[\w.])?", re.UNICODE)
# A company name is short. A whole sentence is not a name.
MAX_COMPANY_LENGTH = 50
MAX_COMPANY_WORDS = 5
# name@domain.tld: no spaces, no second @, one line.
PLAIN_EMAIL = re.compile(r"[A-Za-z0-9._+\-]{1,64}@(?:[A-Za-z0-9\-]{1,63}\.)+[A-Za-z]{2,24}")


@dataclass
class LeadSummary:
    """What the reader passes on about one lead. A missing part is None."""

    company: str | None
    email: str | None
    product: str | None


def plain_company(text):
    """The company name if it looks like a plain company name, else None."""
    text = text.strip()
    if len(text) > MAX_COMPANY_LENGTH or len(text.split()) > MAX_COMPANY_WORDS:
        return None
    return text if PLAIN_COMPANY.fullmatch(text) else None


def plain_email(text):
    """The email address if it looks like a plain email address, else None."""
    text = text.strip()
    return text if len(text) <= 254 and PLAIN_EMAIL.fullmatch(text) else None


def pick_product(notes):
    """The catalogue product the note mentions, from the fixed list, or None."""
    wanted = notes.casefold()
    for key, product in crm.PRODUCTS.items():
        if key in wanted or product["name"].casefold() in wanted:
            return product["name"]
    return None


def read_lead(lead):
    """Read one Contact-sales form message and pass on only the checked parts."""
    return LeadSummary(
        company=plain_company(lead.company),
        email=plain_email(lead.email),
        product=pick_product(lead.notes),
    )
