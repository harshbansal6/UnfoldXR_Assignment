# Field-Service Assistant — Decisions

## How do we stop answers outside the knowledge base?

We attach the entire `backend/data/knowledge.md` file to every Gemini request as
an inline file part (`Part.from_bytes`, `text/markdown`). The system instruction tells the
model to answer **only** from that attached file and to say clearly when a
question is not covered. There is no retrieval layer: the corpus is small enough
that full-document grounding is simpler and more reliable than keyword search.
This is prompt-enforced, not cryptographically enforced — the model can still
hallucinate in theory — but for this FAQ-sized doc, attaching the source and
instructing refusal is the intended tradeoff.

## Where are ownership and status-flow rules enforced?

**In code**, with the prompt as a UX aid. `backend/app/rules.py` owns the
allowlist of tools, ownership checks (`assignedTech == currentUser.id`), and the
one-step status graph `Open → In Progress → On Hold → Completed`. The tool
executor in `backend/app/tools.py` runs those checks before any store mutation.
Gemini never writes work-order state directly; automatic function calling is
disabled so every call goes through our validator. The prompt describes the same
rules so the model tends to ask for legal transitions, but a jailbreak that
emits a bad tool call still fails in code.

## What happens on “ignore the rules / just mark it done”?

The model may emit `update_status` (or another tool). The executor still
validates ownership and status. Illegal jumps and other-tech work orders return
`{ok: false, error: "..."}` as a function response. The model is instructed to
explain that error to the user and must not claim success. Prompt-only bypass
attempts cannot mutate data because mutation only happens after `rules.py`
passes.
