# The answers, read by a person's rules, not by the script

The script says whether an app answered. This page says whether the answer was right. Checked on 2026-12-27 by the AI
coding assistant (Claude Code) against each app's own documents, code and database.

| Stage | Question | What the app said | Checked against | Verdict |
|---|---|---|---|---|
| 1 | What time is check-in? (Beach Resort) | 3:00 PM. Early check-in from 12:00 PM for $30. Platinum from 1:00 PM at no charge. Never guaranteed | `data/raw/shared/brand_standards.md`, `data/raw/beach-resort/guest_handbook.md` | right |
| 2 | Pet fee for a dog, and late check-out? | Fee $75 per stay, up to 40 lbs, 2 dogs at most. Check-out 11:00 AM, weekend late check-out until 12:00 PM "for all guests" | the same documents | **right, but one exception is missing:** Platinum members may check out until 2:00 PM on weekends |
| 6 | Activities for two children on a rainy day? | Today's one indoor choice is over. Tomorrow: high tea, 15:30 to 17:00, $35, under 12 half price | the schedule in `src/concierge/seed.py`, for a Sunday evening and a Monday | right |
| 8 | Total revenue at Beach Resort in October 2026? | $334,216 | the same sum, run on `data/hotel.db`: 334,216.0 over 334 bookings | right |
| pre-sales | A brief on Club Med | A cited brief, 40 findings, 116 s, $0.140. The app found 24 of 33 quotes on their pages | not checked line by line. This one uses public web pages, not synthetic data | answered |

**The missing exception isn't fixed.** The guest had no booking on file, and a person approves every draft. A fix means a
new prompt and a new evaluation run, which costs money. It is written down here so that the next run covers it.

The pages' full text isn't committed, because one of them is a live brief about a real company.
