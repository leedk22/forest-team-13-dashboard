# Roadmap

Phases in critical-path order: each one needs the one before it. Every task
is a GitHub Issue small enough to finish in one fresh session, with its
acceptance criteria and the tests that prove it.

| Phase | Goal | Issues |
|---|---|---|
| 1. Data connection | The app reads the team's database, locally and on Community Cloud | |
| 2. Data layer | Every metric in the spec has a tested function in `dashboard/metrics.py` | |
| 3. Views | Each stakeholder question has a screen section that answers it, built as `design.md` draws it | |
| 4. Filters | The interactions the spec lists work, and the numbers still reconcile | |
| 5. Polish and deploy | The app follows every rule in `design.md`; `mockup.py` is gone; the live app link is in the README | |
| 6. Make it yours | The team makes the dashboard its own, starting from a cover page; every test still passes. | |

## Critical path

<Which Issues block which; filled in from the spec.>

---

## Dashboard review

When the dashboard is finished, a Pitch Lead (or the Pitch Lead side-quest holder) runs the final review. Each fix
becomes a GitHub Issue labeled `phase-1` through `phase-6`, for the phase it
belongs to, and each review adds one line below.

<Filled in by /dashkit:review-dashboard: one line per review, "- YYYY-MM-DD: fixes in #n, #n".>

---

## Task draft

| # | Phase | Task | AC IDs / task criteria | Tests that prove it | Depends on | Assignee | Issue |
|---|---|---|---|---|---|---|---|
| 1 | 1 | Connect to the database and deploy a hello-world | The app reads the database locally and on Community Cloud; the deployed link opens | Tests: none new; the full suite stays green | - | levisw | #11 |
| 2 | 2 | Deal rules and yearly deal counts | AC-1, AC-2, AC-3, AC-10 | test_ac1_deals_reconcile, test_ac2_two_buildings_one_deal, test_ac3_jan_sep_counts_reconcile, test_ac10_no_unit_sales | 1 | levisw | #12 |
| 3 | 2 | Price per square foot, by year and borough | AC-5, AC-7, AC-8 | test_ac5_missing_area, test_ac7_yearly_figures_reconcile, test_ac8_brooklyn_reconciles | 2 | BennettSturgill | #13 |
| 4 | 2 | Change % and recovery verdict | AC-4, AC-9, AC-21 | test_ac4_not_enough_deals, test_ac9_borough_verdicts_reconcile, test_ac21_walkup_verdict_reconciles | 3 | levisw | #14 |
| 5 | 2 | Neighborhood change and direction labels | AC-11, AC-12, AC-13, AC-14 | test_ac11_upper_west_side_reconciles, test_ac12_label_counts_reconcile, test_ac13_price_up_deals_down_reconciles, test_ac14_flat_no_label | 4 | BennettSturgill | #15 |
| 6 | 2 | Property type change, direction and deal shares | AC-15, AC-16, AC-17 | test_ac15_type_changes_reconcile, test_ac16_type_labels, test_ac17_shares_reconcile, test_ac17_share_change_reconciles | 5 | levisw | #16 |
| 7 | 2 | Best value figures | AC-18, AC-19, AC-20 | test_ac18_ranking_reconciles, test_ac19_gap_reconciles, test_ac20_yearly_price_reconciles | 3 | BennettSturgill | #17 |
| 8 | 3 | Market recovery screen | AC-6, AC-7, AC-8, AC-9 | test_ac6_recovery_note, test_ac7_recovery_screen, test_ac8_recovery_screen, test_ac9_recovery_screen | 4 | sandna26 | #18 |
| 9 | 3 | Neighborhood momentum screen (questions 1-3) | AC-6, AC-11, AC-12, AC-13, AC-14 | test_ac6_momentum_note, test_ac11_momentum_screen, test_ac12_momentum_screen, test_ac13_momentum_screen, test_ac14_momentum_screen | 5, 8 | gekete | #19 |
| 10 | 3 | Property mix screen | AC-6, AC-15, AC-16, AC-17 | test_ac6_mix_note, test_ac15_mix_screen, test_ac16_mix_screen, test_ac17_mix_screen | 6, 8 | sandna26 | #20 |
| 11 | 3 | Best value screen | AC-6, AC-18, AC-19, AC-20 | test_ac6_value_note, test_ac18_value_screen, test_ac19_value_screen, test_ac20_value_screen | 7, 8 | gekete | #21 |
| 12 | 4 | Market recovery filter: property type | AC-4, AC-21 | test_ac4_recovery_filter, test_ac21_recovery_filter, test_ac21_recovery_filter_reconciles | 8 | BennettSturgill | #22 |
| 13 | 4 | Neighborhood momentum filters: borough, property type | AC-4 | test_ac4_momentum_filter, test_ac4_momentum_filter_reconciles | 9 | leedk22 | #23 |
| 14 | 4 | Property mix filters: borough, Year, Compare with | AC-4, AC-17 | test_ac4_mix_filter, test_ac17_year_choice_reconciles, test_ac17_share_change_filter_reconciles | 10 | gekete | #24 |
| 15 | 4 | Best value filters: borough, property type, neighborhood | AC-18, AC-19, AC-20 | test_ac18_value_filter_reconciles, test_ac19_value_filter_reconciles, test_ac20_value_filter_reconciles | 11 | leedk22 | #25 |
| 16 | 5 | Apply the style rules and delete the mock-up | Every style rule in design.md holds; mockup.py is deleted | Tests: none new; the full suite stays green | 12, 13, 14, 15 | sandna26 | #26 |
| 17 | 5 | Final deploy and live link | The README's live link opens the finished app | Tests: none new; the full suite stays green | 16 | leedk22 | #27 |
| 18 | 6 | Make it yours: the team makes the finished dashboard unmistakably its own (run /dashkit:make-it-yours; whole team welcome) | "## Make it yours" in design.md on main says what the team made its own; the app opens on a cover page with the database's name and the stakeholder brief, word for word; the full suite passes | Any new number on screen gets a reconciliation test; the full suite stays green | 16, 17 | sandna26 | #28 |
