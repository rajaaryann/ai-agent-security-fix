# Approval Desk

**An AI sales assistant that asks a human before anything risky.**

Approval Desk puts a manager's inbox in front of an AI assistant. The assistant answers product questions and books demos on its own. Anything that sends something out or costs money becomes a card: a discount above 10%, an email, or an account lookup. The assistant waits. The manager clicks Approve or Deny, and the click is the answer.

## Who it is for

- **Sales operations and revenue leaders** who want AI speed on inbound chat and leads but cannot let a bot hand out a 40% discount or email a customer's deal to a stranger.
- **Security and risk owners** at companies putting an AI assistant in front of customers, who need to show that a tricked model cannot do damage.
- **Teams building their own agents** who want a working pattern for human-in-the-loop approval.

## What it is worth to them

- **Fewer expensive mistakes.** A discount above 10%, an email, or a record lookup cannot happen without a person's yes. The 10% limit is enforced in code, so a persuasive customer or a tricked model cannot raise it.
- **Safe speed.** The safe jobs (product answers, 10% offers, demo booking for the verified customer) run with no waiting. People only see the few decisions that matter.
- **Proof, not promises.** The safety does not depend on the model behaving. The tests run against a stand-in model that obeys every instruction, the worst case, and all attack tests still pass.
- **A decision a manager can make in seconds.** The card shows the exact email that would leave, including the deal summary, so the manager approves what is real, not what the model claims.

## What it shows an interviewer

- Threat-model thinking: the model is untrusted, so rules live in code.
- A real security fix (nine tests: five attacks blocked, four useful jobs kept) and a product built on top of it.
- A working full-stack demo with no dependencies: Python's built-in web server and one HTML page, using the repository's real assistant code.

## How it works

1. A visitor message goes to the assistant (`assistant.handle`).
2. When the assistant needs a decision, it calls its `approver`. In `desk/core.py` that approver creates a card and waits.
3. The manager's click in the browser answers the card. Approve applies the action exactly as asked. Deny or no answer applies nothing.
4. Requests that are never allowed (another customer's record, another customer's deal) are blocked before any card appears.

Run it: `python -m desk.server`, then open http://127.0.0.1:8765.

## Honest limits

This is a first version and a practice scenario with invented customers. The model is a stand-in, not a real AI model. There is no login for the manager, no saved history, and no notification when a card arrives.
