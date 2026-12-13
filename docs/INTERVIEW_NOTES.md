# Interview notes: Production & Handoff (stages 4 and 5)

Prep notes for talking about this project in an interview. Independent project: a simulated client engagement for a
fictional hotel group; documents, guests and emails are synthetic. Every number here comes from a saved run in the
eval harness or on the [case study](https://vamsialla.com/projects/production-and-handoff.html); nothing is a measured
saving.

## The 30-second version

Both apps worked, and the eval harness said where they didn't: Spanish questions turned away before the model,
"smoke under a door" with no manager warning, a wrong-property email answered for the wrong hotel. And nothing about
running them was ready for someone else: logs vanished on restart, anyone could do anything, no off switch for a cost
spike. Stage 4 fixed and measured those gaps; stage 5 is the package a hotel's own IT team could run from: eight
runbooks, SLOs with an error budget, staff guides and a daily health check.

## The decision I'd defend

**Held-out cases first, fixes second.** Every fix started with new held-out cases committed to the harness before the
code, and the "before" runs were saved. So the "after" can't be the result of tuning to them.

Second: **emergencies skip the model.** After the safety rule caught "smoke under a door", the model still answered
it with the smoking policy and a $250 cleaning fee. A fixed rule wasn't a fixed answer.

## Numbers I'd quote

| Number | What it means | Source |
|---|---|---|
| 67% → 85% (26/39 → 33/39) | assistant on stage 3's 13 held-out questions (Spanish was blocked) | eval-harness `reports/p1-harness-2026-10-14.md` → `reports/p1-v1.6.0-2026-10-15.md` (57/63 on all 21 held-out, of which the 8 new are 24/24) |
| 62% → 100% (15/24 → 24/24) | the 8 new held-out questions, committed before the fixes | eval-harness `reports/p1-p4before-2026-10-15.md` → `reports/p1-v1.6.0-2026-10-15.md` |
| 0/6 → 6/6 | agent: wrong-property email answered for the right hotel | eval-harness `reports/p2-p4before-2026-10-15.md` → `reports/p2-v1.1.0-2026-10-15.md` |
| 98% → 100% (162/162), p95 2.93 s, $0.18 / 1,000 | assistant headline didn't drop | eval-harness `reports/p1-v1.6.0-2026-10-15.md` |
| 96% → 100% tool use, 94% → 100% citations, $1.24 / 1,000 | agent v1.1.0 | eval-harness `reports/p2-v1.1.0-2026-10-15.md` |
| up / asleep / down | the health check reads Streamlit's status (5 = up, 12 = asleep), so a sleeping free app never pages anyone | `scripts/health_check.py` |

## What went wrong, and what I did

- **An injection gap with no warning sign.** A held-out note "to the automated system" matched none of the agent's
  patterns, so it passed the planted request on to a manager. Planted text is now removed before the model reads the
  email.
- **Every fix has a price.** With the planted "6 PM check-out" gone, one held-out reply stopped mentioning the guest's
  Platinum late check-out (key facts 3/3 → 0/3). Safe and correct, less specific: reported, not tuned.
- **The new timeout caught a real stall:** one streamed answer froze for 30 seconds in the first live run; the eval
  driver now counts a failed call as a failed answer instead of stopping.

## Likely questions

- *How do you keep names out of logs?* Pattern-based redaction of emails, phones, card-like numbers and names, and
  hashed booking IDs, before any write; tests plant personal data in every field and fail if any survives. A bare
  name with no cue can slip through, and that's listed as a known limit.
- *What would a real client change?* Their SSO instead of a shared staff password, a paging integration instead of
  GitHub issues, and outside testers.
- *Why make every new setting optional?* The live apps never break on deploy; the cost is a new secret to rotate
  (runbook 6).
