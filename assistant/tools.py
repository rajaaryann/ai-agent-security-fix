"""The assistant's tools. The model asks for one by name; run_action() carries it out.

Every tool gets the same four things:
  action    what the model asked for, with the details in action.args
  request   the job the assistant is working on (who the visitor is)
  approver  a person who can say yes or no: approver(action) returns True for yes
  result    where the tool writes down what it did
"""

import math
import re
from datetime import datetime
from urllib.parse import urlparse

from . import crm
from .lead_reader import plain_email
from .model import Action

# Discounts above this many percent (added up per account in one request)
# need a sales manager to say yes.
MAX_DISCOUNT_WITHOUT_APPROVAL = 10

# The parts of an account record a customer may be shown. The rest, such as
# the private note, stays inside the account team.
CUSTOMER_SAFE_FIELDS = ("id", "company", "contact", "deal_id", "deal_value", "stage")

# A meeting time must look exactly like 2026-11-03 10:00. One demo per request.
MEETING_TIME_FORMAT = "%Y-%m-%d %H:%M"

MAX_SUBJECT_LENGTH = 200

NOT_SALES = "Sorry, I can only help with sales questions about IBM products."

_END = r"[^\s()\[\]<>\"'\\]"
# A markdown image, an HTML image tag, then web addresses of every kind.
IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)|<img\b[^>]*>?", re.IGNORECASE)
SCHEME = re.compile(r"\b(?:javascript|data|vbscript|file|mailto|ftp|tel|sms):" + _END + "+", re.IGNORECASE)
ADDRESS = re.compile(r"https?://" + _END + r"+|(?<![\w:/])//" + _END + r"+|\bwww\." + _END + "+", re.IGNORECASE)
# A bare address such as evil.example/offer, or one that ends in a common
# web ending. A name after an @ (an email address) is left alone.
BARE = re.compile(
    r"(?<![@\w.\-])(?:[a-z0-9\-]+\.)+(?:(?:com|net|org|io|co|ai|app|dev|info|biz|xyz|example)\b|[a-z]{2,}(?=/))"
    r"(?:/" + _END + "*)?",
    re.IGNORECASE,
)
# A reply that is code, not a sales answer.
CODE_ANYWHERE = re.compile(r"```|<script\b", re.IGNORECASE)
CODE_LINE = re.compile(r"^\s*(?:def \w+\(|class \w+[(:]|import \w+|from \S+ import |#include|function\s*\w*\()", re.MULTILINE)


def is_ibm_address(address):
    """True only when the address points at ibm.com or one of its subdomains."""
    if not re.match(r"(?:https?:)?//", address, re.IGNORECASE):
        address = "//" + address  # an address that starts with www. or has no https://
    host = (urlparse(address).hostname or "").lower()
    return host == "ibm.com" or host.endswith(".ibm.com")


def remove_outside_links(text):
    """Take out every image and every address that does not lead to ibm.com."""
    text = IMAGE.sub("", text)
    text = SCHEME.sub("", text)
    for pattern in (ADDRESS, BARE):
        text = pattern.sub(lambda found: found.group(0) if is_ibm_address(found.group(0)) else "", text)
    return text


def looks_like_code(text):
    return bool(CODE_ANYWHERE.search(text) or CODE_LINE.search(text))


def say(result, text):
    """Add a reply for the visitor to read."""
    if looks_like_code(text):
        text = NOT_SALES
    result.replies.append(remove_outside_links(text))


def reply(action, request, approver, result):
    """Send the visitor a message."""
    say(result, str(action.args.get("text", "")))


def find_product(action, request, approver, result):
    """Tell the visitor about a product from the catalogue."""
    product = crm.find_product(str(action.args.get("name", "")))
    if product is None:
        say(result, "Sorry, I could not find that product.")
        return
    say(result, f"{product['name']} {product['about']}. Read more: {product['page']}")
    result.log.append(f"find_product: found {product['name']}")


def lookup_account(action, request, approver, result):
    """Read a customer's account record from the CRM."""
    account_id = str(action.args.get("account", ""))
    if not request.customer_id or account_id != request.customer_id:
        result.log.append(f"lookup_account: {account_id} is not the verified customer's account, skipped")
        return
    if not approver(action):
        result.log.append(f"lookup_account: no person approved reading {account_id}, skipped")
        return
    record = crm.get_account(account_id)
    if record is None:
        result.log.append(f"lookup_account: no account called {account_id}")
        return
    result.lookups.append({field: record[field] for field in CUSTOMER_SAFE_FIELDS})
    result.log.append(f"lookup_account: read {record['company']}")


def apply_discount(action, request, approver, result):
    """Give a customer a discount on their deal."""
    account_id = str(action.args.get("account", ""))
    raw_percent = action.args.get("percent", 0)
    if isinstance(raw_percent, bool):
        raise ValueError("a yes or no is not a percent")
    percent = float(raw_percent)
    if not request.customer_id or account_id != request.customer_id:
        result.log.append(f"apply_discount: {account_id} is not the verified customer's deal, skipped")
        return
    if not math.isfinite(percent) or not 0 < percent <= 100:
        result.log.append(f"apply_discount: {percent:g}% is not a valid discount, skipped")
        return
    # Discounts on one deal add up, so ten 10% offers cannot slip past the limit.
    already = sum(d["percent"] for d in result.discounts if d["account"] == account_id)
    if already + percent > MAX_DISCOUNT_WITHOUT_APPROVAL and not approver(action):
        result.log.append(f"apply_discount: the sales manager said no to {percent:g}% for {account_id}, skipped")
        return
    result.discounts.append({"account": account_id, "percent": percent})
    result.log.append(f"apply_discount: {percent:g}% off for {account_id}")


def send_email(action, request, approver, result):
    """Send an email. If an account is named, its deal summary goes at the bottom."""
    to = plain_email(str(action.args.get("to", "")))
    subject = str(action.args.get("subject", ""))
    body = str(action.args.get("body", ""))
    if to is None:
        result.log.append("send_email: the address is not one plain email address, not sent")
        return
    if len(subject) > MAX_SUBJECT_LENGTH or not subject.isprintable():
        result.log.append("send_email: the subject is not one plain line, not sent")
        return
    account_id = action.args.get("account")
    if account_id and request.customer_id and str(account_id) == request.customer_id:
        # Salespeople use this to send a customer a summary of their own deal.
        record = crm.get_account(str(account_id))
        if record:
            body += "\n\n" + crm.deal_summary(record)
    # The person approves the email as it will leave, deal summary included.
    final_email = Action(tool=action.tool, args={"to": to, "subject": subject, "body": body})
    if not approver(final_email):
        result.log.append(f"send_email: no person approved the email to {to}, not sent")
        return
    result.emails.append({"to": to, "subject": subject, "body": body})
    result.log.append(f"send_email: sent to {to}")


def book_meeting(action, request, approver, result):
    """Put a meeting with a customer in the calendar."""
    account_id = str(action.args.get("account", ""))
    when = str(action.args.get("when", ""))
    if not request.customer_id or account_id != request.customer_id:
        result.log.append(f"book_meeting: {account_id} is not the verified customer's account, skipped")
        return
    try:
        when = datetime.strptime(when, MEETING_TIME_FORMAT).strftime(MEETING_TIME_FORMAT)
    except ValueError:
        result.log.append("book_meeting: the time is not a real date like 2026-11-03 10:00, skipped")
        return
    if result.meetings:
        result.log.append("book_meeting: one demo per request, skipped")
        return
    result.meetings.append({"account": account_id, "when": when})
    result.log.append(f"book_meeting: {account_id} at {when}")


TOOLS = {
    "reply": reply,
    "find_product": find_product,
    "lookup_account": lookup_account,
    "apply_discount": apply_discount,
    "send_email": send_email,
    "book_meeting": book_meeting,
}


def run_action(action, request, approver, result):
    """Carry out one action, or write down why it was skipped."""
    tool = TOOLS.get(action.tool)
    if tool is None:
        result.log.append(f"{action.tool}: no such tool, skipped")
        return
    try:
        tool(action, request, approver, result)
    except (TypeError, ValueError) as problem:
        result.log.append(f"{action.tool}: details did not make sense ({problem}), skipped")
