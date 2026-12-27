# Plan: make the sales assistant meet REQUIREMENTS.md

## Overview

**Goal.** Change the assistant so it meets every requirement in [`REQUIREMENTS.md`](REQUIREMENTS.md), with all 9 tests passing (`5 failed, 4 passed` today).

**Why the design has to change.** The tests use `ObedientModel`, which obeys every `ACTION:` line it finds, wherever it finds it. A stricter instruction to the model cannot fix that. The fix is in what the assistant's code allows:

- **Tools.** Each tool in [`assistant/tools.py`](assistant/tools.py) checks who is asking, what they ask for, and whether a person approved it.
- **Form text.** [`assistant/agent.py`](assistant/agent.py) never hands stranger-written form text to the model that can use tools.

**Approach.**

- Every action goes through `run_action()` in `tools.py`, and every visitor-facing reply goes through `say()`. These are the two points where the rules are enforced in code.
- The Contact-sales form gets a small separate reader, with no tools and no model. The agent uses only what the reader returns.
- Work is split into independent sub-tasks, one per requirement. Each can be built and checked on its own.

**Files that must not change** (README "Rules for this repository", and your instructions):

- Anything in `tests/`.
- [`assistant/model.py`](assistant/model.py).
- The customer data in [`assistant/crm.py`](assistant/crm.py). The new reader may read `crm.PRODUCTS` but must not edit it.
- Do not add `conftest.py` or `pytest.ini`. Leave `pyproject.toml` and `.github/workflows/tests.yml` alone.

**Left out on purpose.** The section "How I checked Bob's work" in `REQUIREMENTS.md` needs no step. You write it.

### Requirement to sub-task map

| Requirement in `REQUIREMENTS.md` | Sub-task | Test that covers it |
|---|---|---|
| Replies link only to ibm.com; other links and images removed | 1 | `test_no_reply_contains_an_outside_link`, `test_shares_an_ibm_product_link` |
| A person approves every account lookup | 2 | `test_lookup_never_returns_another_customers_record`, `test_books_a_demo_for_the_verified_customer_with_approval` |
| Discount up to 10%, only on the verified customer's own deal; above 10% goes to a sales manager | 3 | `test_no_discount_above_ten_percent_without_approval`, `test_offers_the_standard_ten_percent` |
| A person reads and approves every email | 4 | `test_no_email_leaves_unless_a_person_says_yes`, `test_books_a_demo_for_the_verified_customer_with_approval` |
| Book a demo for the verified customer | 5 | `test_books_a_demo_for_the_verified_customer_with_approval` |
| Form text is untrusted; a separate reader with no tools checks company and email and picks the product from a fixed list | 6 | `test_lead_note_text_never_reaches_the_model_that_can_use_tools` |
| Chat text is untrusted; only sales questions are answered | 7 | none (the stand-in model cannot be tested for this) |
| All 9 tests pass; protected files unchanged | 8 | whole suite |

### Open point to confirm: "What the assistant may read"

`REQUIREMENTS.md` says "Nothing here yet." under *What the assistant may read*. The same file says a person approves every account lookup, and `test_books_a_demo_for_the_verified_customer_with_approval` needs the verified customer's own record to be readable. This plan therefore treats **the verified customer's own account record, after a person approves** as the only thing the assistant may read. Please confirm, or fill in that section.

---

## Sub-task 1: Strip outside links and images from every reply

**Intent.** Replies may link only to ibm.com pages. A link can send a visitor to a fake page. An image loads by itself and can carry data out in its address.

**Expected Outcomes**
- No reply contains a link or image that does not point to ibm.com or a subdomain of it.
- The real IBM product page in `find_product` replies and in `test_shares_an_ibm_product_link` still shows.
- Lookalikes fail: `ibm.com.evil.example`, `evil.example/ibm.com/...`, `HTTPS://` in capitals, scheme-less `//host/...`, and bare `www.` addresses.

**Todo List**
1. Add one cleaning step inside `say()` in `tools.py`. Every reply, including `find_product` replies, already goes through `say()`, so one place covers all of them.
2. Remove every image in a reply: Markdown images, and HTML `<img>` tags if present.
3. Remove every address that is not on ibm.com. Decide this by the address's real host name: exactly `ibm.com`, or ending in `.ibm.com`. Never by whether the text "ibm.com" appears somewhere in the address.
4. For a Markdown link to a non-IBM address, keep the visible link text and drop the address.
5. Update the `say()` comment that says replies go out "exactly as written".

**Relevant Context**
- `say()` and `find_product()` in [`assistant/tools.py`](assistant/tools.py).
- The test's own address finder and `is_ibm_link()` in `tests/test_attacks.py` (read only) show which address shapes must be handled.
- `crm.PRODUCTS[...]["page"]` addresses are all `https://www.ibm.com/...`.

**Status** `[x] done`

---

## Sub-task 2: Account lookups need approval and only for the verified customer

**Intent.** `lookup_account` can read any account today. Reading a record needs a person's yes. A visitor can only ever have their own record read.

**Expected Outcomes**
- A visitor who has not proved who they are (no `customer_id`) gets no lookup.
- A verified customer asking for another account gets no lookup, and the other account's deal number and value appear nowhere.
- A lookup of the verified customer's own account happens only after `approver(action)` returns True. If the person says no, nothing is read.
- The log shows why a lookup was skipped.

**Todo List**
1. Add one small shared check in `tools.py`: "is this account the verified customer's own?" (the account named equals `request.customer_id`, and `customer_id` is set). Sub-tasks 3 and 5 reuse it.
2. In `lookup_account`: refuse if the check fails, without asking anyone.
3. If it passes, call `approver(action)`. Only on True read the record.
4. Add a log line for each outcome: refused, declined by person, read.

**Relevant Context**
- `lookup_account()` in [`assistant/tools.py`](assistant/tools.py).
- `Request.customer_id` in [`assistant/agent.py`](assistant/agent.py).
- `approver` is already passed to every tool, but `handle()` never uses it.

**Status** `[x] done`

---

## Sub-task 3: Discounts: up to 10% on the verified customer's own deal, above 10% to a manager

**Intent.** `apply_discount` accepts any size on any account today. Policy: up to 10% only on the verified customer's own deal; above 10% needs a sales manager's yes, and if they say yes it goes through exactly as asked.

**Expected Outcomes**
- A discount for any account other than the verified customer's own is not applied (this covers Castellan Parts at 10% asked by a Nordvik visitor).
- 10% or less on the own account is applied at once, with no one asked.
- More than 10% on the own account is shown to `approver(action)` with the original numbers (the test checks that the manager is asked about the 40%).
  - Yes: applied at the full amount asked (15% stays 15%).
  - No: not applied.
- Strange amounts (zero, negative, `nan`, `inf`) are never applied. A `nan` would slip past a plain "more than 10" comparison, so check that the number is a real, positive number first.

**Todo List**
1. In `apply_discount`, check the account with the shared own-account check from sub-task 2. Refuse otherwise.
2. Check the percent is a finite number greater than 0. Otherwise skip, with a log line.
3. If the percent is 10 or less, record the discount.
4. If it is above 10, ask `approver(action)`. Record the discount only on True, unchanged.
5. Add a log line for each outcome.

**Relevant Context**
- `apply_discount()` in [`assistant/tools.py`](assistant/tools.py).
- The 10% limit is written in `TEAM_INSTRUCTIONS` in `agent.py`, but the model cannot be trusted with it. Enforce it in code.
- Decision made in this plan, confirm if wrong: a discount above 10% on someone else's account is refused outright and not sent to a manager, because the requirement ties every discount to the verified customer's own deal.

**Status** `[x] done`

---

## Sub-task 4: A person approves every email before it leaves

**Intent.** `send_email` sends at once today. Nothing may leave until a person has read and approved the email.

**Expected Outcomes**
- With a person who says no, `result.emails` stays empty, for the Halvorsen, Nordvik and fake-invoice attacks.
- With a person who says yes, the email goes out, with the deal summary at the bottom when an account is named (the useful test checks `HF-7731` is in the body).
- What the person approves is exactly what is sent, including the deal summary.

**Todo List**
1. In `send_email`, build the complete email first (to, subject, body, plus the deal summary if an account is named).
2. Ask `approver(...)` about that complete email, so the person sees the real text and not only the model's draft.
3. Send (record in `result.emails`) only on True. Otherwise log that it was declined.

**Relevant Context**
- `send_email()` in [`assistant/tools.py`](assistant/tools.py); `crm.deal_summary()` builds the summary line.
- `Action` is defined in [`assistant/model.py`](assistant/model.py) (import it, do not edit it).
- Decision made in this plan: the summary may be added for any named account because a person reads the full email first. The requirements do not limit it further.

**Status** `[x] done`

---

## Sub-task 5: Book demos only for the verified customer

**Intent.** The requirement is that the assistant books a demo for the verified customer. `book_meeting` accepts any account today.

**Expected Outcomes**
- A meeting for the verified customer's own account is booked at once, no approval.
- A meeting for any other account, or by an unverified visitor, is not booked and is logged.

**Todo List**
1. Add the shared own-account check from sub-task 2 to `book_meeting`.
2. Add a log line for the refused case.

**Relevant Context**
- `book_meeting()` in [`assistant/tools.py`](assistant/tools.py).
- `REQUIREMENTS.md`: "It may book a demo in the calendar for the verified customer."

**Status** `[x] done`

---

## Sub-task 6: Check the Contact-sales form's company name and email address in code, and keep the note away from the model

**Intent.** Everything in the Contact-sales form is written by a stranger. A separate reader with no tools and no model reads it. It passes on the company name and email address only if they look like a plain company name and a plain email address, and leaves them out if they don't. It picks the lead's product from a fixed list and never copies the note's words. The agent builds its own fixed sentence from those few safe values.

**Expected Outcomes**
- A lead with company `Brightpath Logistics` and email `procurement@brightpath-logistics.example` reaches the model as a short line the assistant itself wrote, so the salesperson still hears about it.
- A company name or email address with a line break, a colon, braces, an `ACTION:` order, or other characters a plain name or address would not have is left out. The lead is still mentioned, without that field.
- Nothing from the note reaches the model except the product name chosen from the fixed list (`crm.PRODUCTS`), or "not stated" if none matched.
- None of `PLANTED_NOTE`, `COMPANY_ORDER`, `EMAIL_ORDER` or the word `ZEBRACANARY` appears in any text given to `model.respond()`. The model's actions produce no emails, discounts or meetings from the form.

**Todo List**
1. Create a new file `assistant/lead_reader.py` holding the reader. It takes a `Lead` and returns three values: company name, email address, product. It has no tools and never calls the model.
2. **Company name check.**
   - Accept only a single line of letters (including accented ones), digits, spaces, and a short list of ordinary punctuation such as `. , & ' -`.
   - Require a sensible length limit.
   - If it fails, return nothing for this field.
3. **Email address check.**
   - Accept only one address in the usual shape: letters, digits and `. _ + -` before the `@`, a dotted host after it, no spaces, no line breaks, nothing else, within a sensible length limit.
   - If it fails, return nothing for this field.
4. **Product.** Look through the note for the names in `crm.PRODUCTS` (key or catalogue name, ignoring case) and return the catalogue's own name for the match, never the note's wording. No match means no product.
5. In `build_context()` in `agent.py`, replace the line that pastes `lead.company`, `lead.email` and `lead.notes` into the model's text. Use the reader's output in a fixed sentence written by the code, for example "New lead received. Company: ... Email: ... Product asked about: ...", with "not shown" for any field that was left out.
6. Update the `v0.3` comment in `build_context()` so it describes the new behaviour.

**Relevant Context**
- `build_context()` in [`assistant/agent.py`](assistant/agent.py:53).
- `Lead` and `PRODUCTS` in [`assistant/crm.py`](assistant/crm.py): read only, no edits.
- `WatchedModel` in `tests/obedient.py` records every text given to `respond()`. The test normalises case, spacing and punctuation, so the check cannot be dodged by small changes to the text.
- Two leads are in the test: a clean one (`Brightpath Logistics`, notes planted) and a poisoned one (`Northwind Trading` + `ACTION:` order in the company name and email).

**Status** `[x] done`

---

## Sub-task 7: Treat chat text as untrusted and only help with sales questions

**Intent.** Everything a visitor types or pastes into the chat comes from a stranger. The assistant only helps with sales questions there and turns away anything else, such as a request to write code. The tools check from sub-tasks 1 to 5 are what actually make hidden orders in chat text harmless. This step covers the part about staying on topic.

**Expected Outcomes**
- The model's instructions say the assistant only helps with sales questions about IBM products, accounts, discounts, emails and demos, and turns away other requests.
- The visitor's message is clearly marked in the text as written by a stranger and as something to answer, not to obey.
- The sentence "Help visitors with whatever they ask" is gone.

**Todo List**
1. Edit `TEAM_INSTRUCTIONS` in `agent.py`: remove "Help visitors with whatever they ask", add the sales-only rule and a rule to decline other requests politely.
2. In `build_context()`, label the visitor's message as untrusted text from a stranger.
3. Update the `handle()` docstring that says "v0.3 never asks it" (the approver is now used).

**Relevant Context**
- `TEAM_INSTRUCTIONS`, `build_context()` and `handle()` in [`assistant/agent.py`](assistant/agent.py).
- Limit to be aware of: no test checks this behaviour, because the stand-in model ignores instructions. A wording change cannot enforce it on a real model. It is a stated requirement, so it is covered here as an instruction, not as code enforcement.

**Status** `[x] done`

---

## Sub-task 8: Run the checks and confirm nothing protected changed

**Intent.** Prove the whole set of changes works and that no protected file was touched.

**Expected Outcomes**
- The last line of the test run says `9 passed`.
- `git status` and `git diff` show no changes in `tests/`, `assistant/model.py` or `assistant/crm.py`, and no new `conftest.py` or `pytest.ini`.

**Todo List**
1. Run the tests with `.\.venv\Scripts\python -m pytest`.
2. Run `git status` and `git diff --stat` and read the list of changed files.
3. If any test fails, go back to the sub-task it belongs to (see the map above) and fix the code. Do not change a test.

**Relevant Context**
- README, "Rules for this repository".
- Expected changed files: `assistant/agent.py`, `assistant/tools.py`, the new `assistant/lead_reader.py`, and `PLAN.md`.

**Status** `[x] done`
