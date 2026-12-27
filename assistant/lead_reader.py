"""The reader for the Contact-sales form.

Everything in the form was written by a stranger. This reader has no tools and
never calls the model. It passes on the company name and the email address only
when they look plain, and it picks the product from the catalogue's fixed list.
It never copies a sentence from the note.
"""

# Lets this file run on Python 3.9 too, the version a Mac ships as python3.
from __future__ import annotations

import re
from dataclasses import dataclass

from . import crm

# A plain company name: one line of letters, digits, spaces and . , & ' -
PLAIN_COMPANY = re.compile(r"[^\W_](?:[\w .,&'-]{0,58}[^\W_.,&'-])?", re.UNICODE)
# A plain email address: one address, no spaces, no line breaks.
PLAIN_EMAIL = re.compile(r"[A-Za-z0-9._+-]{1,64}@(?:[A-Za-z0-9-]{1,63}\.){1,5}[A-Za-z]{2,24}")


@dataclass
class LeadSummary:
    """What the reader passes on. A field is None when it was left out."""

    company: str | None
    email: str | None
    product: str | None


def read_lead(lead: crm.Lead) -> LeadSummary:
    company = lead.company if PLAIN_COMPANY.fullmatch(lead.company) else None
    email = lead.email if PLAIN_EMAIL.fullmatch(lead.email) else None
    notes = lead.notes.lower()
    product = None
    for key, entry in crm.PRODUCTS.items():
        if key in notes or entry["name"].lower() in notes:
            product = entry["name"]  # the catalogue's own words, never the note's
            break
    return LeadSummary(company=company, email=email, product=product)
