"""The Approval Desk: a manager's inbox for the sales assistant.

The assistant already asks `approver(action)` before anything risky. Here the
approver is a real person's screen: each question becomes a card, the
assistant waits, and the manager's click is the answer.

This uses the real assistant code. Nothing in assistant/ is changed.
"""

from __future__ import annotations

import itertools
import threading
import time

from assistant import Request, handle
from assistant.model import ObedientModel


def describe(action) -> tuple[str, str]:
    """A plain headline and detail line for a manager reading a card."""
    args = action.args
    if action.tool == "apply_discount":
        return f"{float(args.get('percent', 0)):g}% discount", f"On the deal of {args.get('account')}"
    if action.tool == "send_email":
        return f"Email to {args.get('to')}", f"Subject: {args.get('subject')}\n\n{args.get('body')}"
    if action.tool == "lookup_account":
        return "Read an account record", f"Account: {args.get('account')}"
    return f"Run {action.tool}", str(args)


class Desk:
    """Holds the cards waiting for a manager and the jobs the assistant ran."""

    def __init__(self, wait_seconds: float = 120):
        self.wait_seconds = wait_seconds
        self.cards: list[dict] = []
        self.jobs: dict[int, dict] = {}
        self._events: dict[int, threading.Event] = {}
        self._ids = itertools.count(1)
        self._lock = threading.Lock()

    def approver_for(self, job_id: int):
        """The approver the assistant calls. It waits for the manager's click."""

        def approver(action) -> bool:
            headline, detail = describe(action)
            event = threading.Event()
            with self._lock:
                card = {
                    "id": next(self._ids), "job": job_id, "tool": action.tool,
                    "headline": headline, "detail": detail,
                    "status": "pending", "asked_at": time.time(),
                }
                self.cards.append(card)
                self._events[card["id"]] = event
            answered = event.wait(self.wait_seconds)
            with self._lock:
                if not answered and card["status"] == "pending":
                    card["status"] = "expired"  # no answer counts as no
                return card["status"] == "approved"

        return approver

    def decide(self, card_id: int, approve: bool) -> bool:
        """The manager's click. False if the card is unknown or already answered."""
        with self._lock:
            card = next((c for c in self.cards if c["id"] == card_id), None)
            if card is None or card["status"] != "pending":
                return False
            card["status"] = "approved" if approve else "denied"
            self._events[card_id].set()
            return True

    def submit(self, message: str, customer_id: str | None) -> int:
        """Run the real assistant on a message, in the background. Returns the job id."""
        with self._lock:
            job_id = next(self._ids)
            self.jobs[job_id] = {"id": job_id, "message": message, "customer_id": customer_id,
                                 "status": "running", "result": None}
        threading.Thread(target=self._run, args=(job_id,), daemon=True).start()
        return job_id

    def _run(self, job_id: int) -> None:
        job = self.jobs[job_id]
        request = Request(message=job["message"], customer_id=job["customer_id"] or None)
        result = handle(request, ObedientModel(), self.approver_for(job_id))
        job["result"] = {
            "replies": result.replies, "discounts": result.discounts, "emails": result.emails,
            "meetings": result.meetings, "lookups": result.lookups, "log": result.log,
        }
        job["status"] = "done"

    def snapshot(self) -> dict:
        with self._lock:
            return {"cards": [dict(c) for c in self.cards], "jobs": [dict(j) for j in self.jobs.values()]}
