# Status: done

- **Tests:** `uv run pytest` in a clean copy: `17 passed, 1 skipped in 0.34s`. The skipped test repeats the published results from the city's files. With `LIFTDUE_DATA` set it ran too: `18 passed in 15.07s`.
- **Demo:** `uv run liftdue demo` (offline, under a second, writes `demo/index.html`). Looked at in desktop and phone widths.

| Criterion | Evidence |
|---|---|
| 1. Only what was public | `test_features_come_from_two_or_more_years_back` |
| 2. Held-out year kept apart | `FIT`, `TUNE`, `FINAL_FIT` and `HELD_OUT` in `train.py`, `test_published_results_repeat_on_the_real_files` |
| 3. Compared with a simple rule | README results, `test_scores_with_ties_do_not_depend_on_file_order`, `test_quick_scores_match_the_plain_ones` |
| 4. Reasons | `test_reasons_match_the_record` |
| 5. Real files, clear errors | `test_rank_command`, `test_bad_requests_are_explained`, `test_bad_files_are_explained`. Also ran on the real files for 2027 |
| 6. Offline, labelled demo | `test_demo_is_self_contained_and_labelled`, `test_no_lift_records_are_shipped` |

## Known gaps

- Which lifts were in use in earlier years is worked out from today's list.
- The percentages run more than a third too high on average for 2025. The order is what was tested.
- One held-out year, one city.
- Late but accepted filings are not in the data.
