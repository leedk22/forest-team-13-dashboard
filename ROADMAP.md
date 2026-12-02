# Roadmap

Phases in critical-path order: each one needs the one before it. Every task
is a GitHub Issue small enough to finish in one fresh session, with its
acceptance criteria and the tests that prove it.

| Phase | Goal | Issues |
|---|---|---|
| 1. Data connection | The app reads the team's database, locally and on Community Cloud | #11 |
| 2. Data layer | Every metric in the spec has a tested function in `dashboard/metrics.py` | #12, #13, #14, #15, #16, #17 |
| 3. Views | Each stakeholder question has a screen section that answers it, built as `design.md` draws it | #18, #19, #20, #21 |
| 4. Filters | The interactions the spec lists work, and the numbers still reconcile | #22, #23, #24, #25 |
| 5. Polish and deploy | The app follows every rule in `design.md`; `mockup.py` is gone; the live app link is in the README | #26, #27 |
| 6. Make it yours | The team makes the dashboard its own, starting from a cover page; every test still passes. | #28 |

## Critical path

Longest chain (a delay on any of these delays the finish):
#11 → #12 → #13 → #14 → #15 → #16 → #20 → #24 → #26 → #27 → #28

| Issue | Waits for |
|---|---|
| #12 | #11 |
| #13 | #12 |
| #14 | #13 |
| #15 | #14 |
| #16 | #15 |
| #17 | #13 |
| #18 | #14 |
| #19 | #15, #18 |
| #20 | #16, #18 |
| #21 | #17, #18 |
| #22 | #18 |
| #23 | #19 |
| #24 | #20 |
| #25 | #21 |
| #26 | #22, #23, #24, #25 |
| #27 | #26 |
| #28 | #26, #27 |

---

## Dashboard review

When the dashboard is finished, a Pitch Lead (or the Pitch Lead side-quest holder) runs the final review. Each fix
becomes a GitHub Issue labeled `phase-1` through `phase-6`, for the phase it
belongs to, and each review adds one line below.

<Filled in by /dashkit:review-dashboard: one line per review, "- YYYY-MM-DD: fixes in #n, #n".>
