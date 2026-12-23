# Changelog

## 0.5.0 (22 December 2026)

- Added after review: `degree_hidden` network family, spend-aware one-wave planner, paired rule differences, proposition and audit statistics, and a Bonferroni decision rule.
- Fixed platform-dependent tie breaking found by rerunning on macOS; Windows and macOS now agree.

## 0.4.1 (22 December 2026)

- Fixed: the audit and cumulative-exposure summaries reported the "spend then documented" rule where the primary rule (least documented) was intended. Regenerated `results/v4/`; tie ranges and the main comparison are unchanged.

## 0.4.0 (22 December 2026)

- `qpay/rules.py`: tie-break rules that use only the partial inventory, myopic tie range, detector audit and a cumulative exposure variant.
- `qpay/generators.py`: heavy-tailed, shared-root and tiered network families.
- `qpay/confirm.py` and `docs/CONFIRMATORY_PLAN.md`: confirmatory run; results in `results/v4/`. Three of four hypotheses held in all tested settings; "visibility costs more than one-wave planning" did not.
- 2 new tests (39 total), including agreement between the integer-program and enumeration routes.

## 0.3.1 (22 December 2026)

- `qpay/scale.py`: tie ranges for networks of 24 to 96 assets by repeated integer programs, checked against exhaustive enumeration at 12 assets. Results in `results/v3/scale/`.
- Rewrote the README, added tie-range figures and removed internal planning notes.

## 0.3.0 (22 December 2026)

- Added exhaustive three-wave planner and tie analysis (`qpay/exact3.py`) with 4 tests (35 total).
- Found that partial-inventory results depend on tie breaking and solver version; added 200-network, omission and budget sweeps.
- Added a second-host (Windows) replication in `results/v3/host2_*`.

## 0.2.0, 21 December 2026

- Added three-wave, crossing-horizon model and complete/partial/myopic ablations.
- Evaluated three-role signed evidence and an explicitly hypothetical shared-error model.
- Added actual signed/encrypted CPU record harness and stable-labelled M/G/1 load sensitivity.
- Linked local inventory examples with signed snapshot evidence and explicit self-issued pins.
- Added 15 tests (31 total), full/smoke/replay logs, plots, 48-source DOI/source catalog and extended manuscript.
- Preserved v1 reference observations and calibration, and retained their methodological limitations.
- No real payment integration, LLM experiment, certification or remote CI execution.

## 0.1.0

- Initial single-wave paired experiment; 40 graphs, 7,000 primitive timings, 120 solver comparisons, 16 tests.
