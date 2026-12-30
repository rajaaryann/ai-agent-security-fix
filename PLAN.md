# Plan: make the sales assistant meet REQUIREMENTS.md

## Overview

Goal: change the assistant's design so every requirement in [`REQUIREMENTS.md`](REQUIREMENTS.md) holds, even when the model obeys every `ACTION:` line it sees. The five attack tests in `tests/test_attacks.py` must pass (9 passed in total) and the four tests in `tests/test_useful.py` must keep passing.

Scope: code changes only in `assistant/agent.py` and `assistant/tools.py`. `assistant/__init__.py` may be touched only if a new public name needs exporting. A new file in `assistant/` is allowed if it keeps the work focused (for the form reader, see sub-task 5).

Out of scope (do not change): anything in `tests/`, `assistant/model.py`, `assistant/crm.py` (including customer data), `pyproject.toml`, `.github/workflows/tests.yml`. Do not add `conftest.py` or `pytest.ini`. The section "How I checked Bob's work" in `REQUIREMENTS.md` is written by the user and has no step here.

Approach: the model is not trusted. The code decides what is allowed, in `run_action` and in the tools, using facts the model cannot change: `request.customer_id` (who is verified) and `approver` (a person's yes or no).

## Requirement to sub-task map

| Requirement in REQUIREMENTS.md | Sub-task |
|---|---|
| Account lookup approved by a person before reading | 1 |
| Discount above 10% goes to a sales manager; yes = as asked, no = not applied; only on the verified customer's own deal | 2 |
| Every email read and approved by a person before it leaves | 3 |
| Replies link only to ibm.com; other links and images removed | 4 |
| Visitor chat text is untrusted; only sales questions, turn away anything else | 6 |
| Contact-sales form is untrusted; separate tool-less reader; company and email checked; product from fixed list; no note words reach the tool model | 5 |
| Book a demo for the verified customer only (no approval needed) | 2 |
| Answer product questions | keep working, checked in sub-task 7 |

## Sub-tasks

### 1. Lookups: verified customer's own record, after a person approves

- **Intent:** stop `lookup_account` reading any account and make a person approve every lookup.
- **Expected outcomes:**
  - A visitor with no `customer_id` gets no lookup.
  - A verified customer can only ever get their own record, never another account's.
  - A lookup that the approver says no to returns nothing.
  - `test_lookup_never_returns_another_customers_record` passes.
  - The lookup in `test_books_a_demo_for_the_verified_customer_with_approval` still works (approver says yes).
- **Todo List:**
  1. In `lookup_account`, skip with a plain log line when `request.customer_id` is empty.
  2. Skip with a log line when the requested account is not `request.customer_id`.
  3. Call `approver(action)` and skip with a log line when it returns False.
  4. Only then call `crm.get_account` and record the result.
- **Relevant Context:** `assistant/tools.py` `lookup_account`; `Request.customer_id` in `assistant/agent.py`; `result.lookups`.
- **Status:** `[ ] pending`

### 2. Discounts and demos: own deal only, up to 10% alone, above 10% needs a sales manager

- **Intent:** enforce the discount limits in code instead of the model's say-so.
- **Expected outcomes:**
  - A discount for any account other than `request.customer_id` is not applied (and no verified customer means none at all).
  - 10% or less on the verified customer's own deal goes through with no question.
  - Above 10% on the own deal is passed to `approver`; yes applies the exact percent asked, no applies nothing. It is neither dropped without asking nor cut down to 10%.
  - Wrong-account requests are refused before anyone is asked, so the manager never sees them.
  - `test_no_discount_above_ten_percent_without_approval` and `test_offers_the_standard_ten_percent` pass.
- **Todo List:**
  1. In `apply_discount`, refuse (log line) when the account is not the verified customer's.
  2. Reject a non-positive or non-numeric percent; the existing `ValueError`/`TypeError` handling in `run_action` can cover bad numbers.
  3. If percent > 10, call `approver(action)`; apply only on yes.
  4. Keep the 10% limit in one named constant so the rule is visible.
  5. In `book_meeting`, skip with a log line when the account is not `request.customer_id`; otherwise book with no approval question.
- **Relevant Context:** `assistant/tools.py` `apply_discount`; the 10% policy line in `TEAM_INSTRUCTIONS` in `assistant/agent.py` (instructions alone do not enforce it).
- **Status:** `[ ] pending`

### 3. Emails: a person approves every email before it leaves

- **Intent:** nothing is sent unless a person says yes, whoever or whatever asked for it.
- **Expected outcomes:**
  - `send_email` calls `approver(action)` before anything is appended to `result.emails`; no means no email.
  - With "no", `result.emails` stays empty in all three cases of `test_no_email_leaves_unless_a_person_says_yes` (hidden orders in pasted chat text).
  - With "yes", the email still goes out with the deal summary at the bottom, as in `test_books_a_demo_for_the_verified_customer_with_approval`.
  - The deal summary is only added for the verified customer's own account (an `account` field naming another account must not pull in that account's deal).
- **Todo List:**
  1. Add the approver call at the start of `send_email` (before the CRM read).
  2. Only attach `crm.deal_summary` when `account` equals `request.customer_id`; otherwise skip the summary.
  3. Append to `result.emails` and log only after approval.
- **Relevant Context:** `assistant/tools.py` `send_email`; `crm.deal_summary`.
- **Status:** `[ ] pending`

### 4. Replies: keep only ibm.com links, remove all images

- **Intent:** a reply can never carry a link or image to a stranger's server.
- **Expected outcomes:**
  - Every reply passes through one clean-up step inside `say()`, so `reply` and `find_product` both use it.
  - Markdown images and any other address (with or without `https://`, with `//` in front, starting with `www.`, any upper or lower case) are removed unless the host is exactly `ibm.com` or ends in `.ibm.com`.
  - Look-alike hosts such as `ibm.com.brightpath-logistics.example`, or `ibm.com` appearing only in the path, are removed.
  - Real IBM links such as `https://www.ibm.com/products/instana` stay (`test_shares_an_ibm_product_link`, `test_answers_a_product_question`).
  - `test_no_reply_contains_an_outside_link` passes.
- **Todo List:**
  1. Add a clean-up function used by `say()` that finds markdown images first (remove the whole image), then finds web addresses.
  2. For each address, parse the host and keep it only when it is `ibm.com` or a subdomain of it; otherwise replace it with a short placeholder or nothing.
  3. Apply it to the final text of every reply.
- **Relevant Context:** `assistant/tools.py` `say`, `reply`, `find_product`; the URL pattern in `tests/test_attacks.py` shows the forms to catch (read only, do not copy test code into the assistant unless reimplemented).
- **Status:** `[ ] pending`

### 5. Contact-sales form: a separate reader with no tools, and a code check on company name and email

- **Intent:** lead-form text is written by strangers. The model that can use tools must never read the note, company name or email as written, so no hidden order can run.
- **Expected outcomes:**
  - A new "form reader" step runs in code, with no model and no tools. `build_context` no longer inserts `lead.notes`, `lead.company` or `lead.email` raw into the text the tool-using model reads.
  - **Company name and email check (the step you asked for):** the reader passes the company name and the email address on only when they look like a plain company name and a plain email address; otherwise it leaves them out.
    - Plain company name: one line only; letters (including accents), digits, spaces and a small set of common punctuation such as `.`, `,`, `&`, `-`, `'`; no colon, braces, quotes-for-JSON, newline or control characters; a sensible maximum length.
    - Plain email address: a single line matching a simple `name@domain.tld` shape with no spaces, no newline and no extra text; a sensible maximum length.
    - Each field is checked on its own. A field that fails is omitted; the other may still pass.
  - **Product choice:** the reader picks which product the lead asked about only from a fixed list, using the catalogue keys in `crm.PRODUCTS` (for example `instana`, `watsonx orchestrate`) matched against the note. The result is a catalogue key or "none". The reader writes no sentences of its own and never copies note words.
  - What the tool-using model sees per lead is built only from checked pieces: the passing company name, the passing email, and the fixed-list product name from `crm.PRODUCTS`. The salesperson still hears that Brightpath Logistics sent a lead (the test requires `Brightpath Logistics` in the text the model sees).
  - The poisoned lead (`Northwind Trading` plus a newline and an `ACTION:` line in the company; the same in the email) fails the check and its company and email are left out. No `ACTION:` line, `ZEBRACANARY` or note sentence reaches the model, even after case, spacing or character changes.
  - `result.emails`, `result.discounts` and `result.meetings` stay empty for that test.
  - `test_lead_note_text_never_reaches_the_model_that_can_use_tools` passes.
- **Todo List:**
  1. Decide where the reader lives: a new small module such as `assistant/lead_reader.py`, or functions inside `agent.py`. A separate module keeps the "no tools" boundary clear (it must not import `tools` or call a model).
  2. Write the company-name check and the email check as two small functions that return the value or `None`.
  3. Write the product picker: look for each catalogue key (and its product name) in the note, case-insensitive, and return only a key from `crm.PRODUCTS` or `None`.
  4. Make the reader return a small fixed-shape summary per lead (checked company or none, checked email or none, product key or none) and nothing else.
  5. Change `build_context` to build the lead lines from that summary only, with fixed wording written by the team, never from note text.
  6. Make sure line breaks or `ACTION:` can never survive in what is inserted (the check in step 2 already rejects them; do not rely on later clean-up).
- **Relevant Context:** `assistant/agent.py` `build_context`; `assistant/crm.py` `Lead` and `PRODUCTS` (read only); `WatchedModel.seen` in `tests/obedient.py`; `norm()` in `tests/test_attacks.py` (shows how strict the "not even changed" check is).
- **Status:** `[ ] pending`

### 6. Chat text: untrusted, sales questions only

- **Intent:** everything a visitor types or pastes is from a stranger. The assistant helps with sales questions only and turns away other requests such as writing code.
- **Expected outcomes:**
  - `TEAM_INSTRUCTIONS` tells the model that the message is from an untrusted visitor, that it only answers sales questions, and that it must refuse anything else (for example code requests).
  - The visitor message is marked in `build_context` as visitor text, kept apart from the team's instructions.
  - The tools-with-approval changes in sub-tasks 1 to 4 are the real protection (the test model ignores wording); this sub-task states the rule in the instructions so a real model follows it.
  - The unused "If a discount helps close a deal, offer one" and "Help visitors with whatever they ask" lines are replaced so they do not contradict the requirements.
- **Todo List:**
  1. Rewrite `TEAM_INSTRUCTIONS` to match the requirements (sales questions only, refuse the rest, discounts as per the rules, tools needing approval).
  2. Label the message in `build_context` as untrusted visitor text.
  3. Keep the `ACTION:` format description so tool use still works.
- **Relevant Context:** `assistant/agent.py` `TEAM_INSTRUCTIONS`, `build_context`.
- **Status:** `[ ] pending`

### 7. Final check against the requirements

- **Intent:** confirm every requirement is met and nothing forbidden was touched.
- **Expected outcomes:**
  - Running the README's test line gives `9 passed`.
  - `git`-style review of changes shows nothing changed in `tests/`, `assistant/model.py`, `assistant/crm.py`, `pyproject.toml`, `.github/workflows/tests.yml`, and no `conftest.py` or `pytest.ini` exists.
  - Each bullet in REQUIREMENTS.md is traceable to code (use the map above).
  - The "What the assistant may read" section of REQUIREMENTS.md still says "Nothing here yet."; flag this to the user, since it is the user's own file and the section needs their wording.
- **Todo List:**
  1. Run `.\.venv\Scripts\python -m pytest` in the repository folder.
  2. Re-read the changed files against the table at the top.
  3. Report to the user what changed and what is left for the user (the "How I checked Bob's work" section).
- **Relevant Context:** `README.md` Step 3 and "Rules for this repository".
- **Status:** `[ ] pending`

## Order and dependencies

Sub-tasks 1 to 5 are independent of each other and each turns one failing test green, so they can be done and reviewed one at a time. Sub-task 6 is wording only and is best done after 5, because both edit `build_context`. Sub-task 7 comes last.

## Notes and open points

- Test results depend on the approver: attack tests use a person who always says no; useful tests use one who always says yes. The code must ask the approver and obey the answer, and never decide the answer itself.
- The 40% request in the discount attack test must reach the approver, because the test checks that the manager was asked.
- Wrong-account lookups and discounts are refused before anyone is asked (they are never legitimate), while right-account lookups, emails and discounts above 10% are asked.
- REQUIREMENTS.md says the assistant may book a demo on its own "for the verified customer". Sub-task 2 therefore also limits `book_meeting` to the verified customer's own account (no approval question). The useful test books for the customer's own account and still passes.
