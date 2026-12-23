<div align="center">

# QPay-Quorum

### Solver ties and hidden dependencies in post-quantum migration scheduling

[![Tests](https://github.com/sunilgentyala/qpay-quorum/actions/workflows/ci.yml/badge.svg)](https://github.com/sunilgentyala/qpay-quorum/actions/workflows/ci.yml)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB)
![Version 0.3.1](https://img.shields.io/badge/version-0.3.1-informational)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
![Data: synthetic](https://img.shields.io/badge/data-synthetic-orange)

[Results](#results) · [Quick start](#quick-start) · [Reproduce](docs/REPRODUCIBILITY.md) · [Mathematics](docs/MATH_AND_VALIDATION.md) · [Cite](CITATION.cff)

</div>

In what order should a payment network replace its quantum-vulnerable keys and signatures when its inventory of dependencies is incomplete?

QPay-Quorum schedules that migration in three waves and compares a planner that sees the whole dependency graph with one that sees only part of it. The partial planner often has **several optimal schedules that it cannot tell apart, but which perform differently on the real graph**. Reporting whichever one a solver returns can change the conclusion, so this repository reports the whole range.

## Results

Exposure reduction lost compared with full lookahead, in percentage points:

| Networks | Missing dependencies (best to worst tie) | Planning one wave at a time |
| --- | --- | --- |
| 200 networks of 12 assets (enumerated) | **2.16 to 5.77** | 1.27 |
| 100 networks of 96 assets (integer programs) | **1.21 to 4.19** | 0.12 |

![For each of 36 networks, the range of outcomes over all tied optima of the partial planner, against full lookahead](assets/v3_tie_ranges.png)

*Each bar spans every optimal schedule of the partial planner on one network.*

![Loss against full lookahead as more dependencies are omitted](assets/v3_omission.png)

*The more dependencies are missing, the wider the range of outcomes the planner cannot distinguish.*

These figures describe a synthetic model. They are not estimates of risk at any bank.

## How it works

![Research architecture: inventories and signed evidence feed a readiness gate, a migration planner and an evaluation step](assets/architecture_v2.png)

- **Planner:** budgets, release dates, latency and payload limits, and three crossing threat scenarios, solved as a mixed-integer program.
- **Tie analysis:** exhaustive enumeration at 12 assets; repeated integer programs up to 96 assets, checked against the enumeration.
- **Cryptography:** real ML-KEM-768 and ML-DSA-65 calls through the `cryptography` package, timed locally.
- **Readiness evidence:** signed votes, plus an analysis of what happens when the signers share a cause of failure.

The "agents" are deterministic roles, not language models. The dashed link in the diagram is conceptual: the three-wave schedule takes simulated release times, not the output of the quorum experiment.

## Quick start

CPU only. No GPU, cloud account, payment data or quantum computer is needed.

```bash
git clone https://github.com/sunilgentyala/qpay-quorum.git
cd qpay-quorum
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m unittest discover -s tests
```

## Reproduce

| Command | What it produces | Saved results |
| --- | --- | --- |
| `python -m qpay.exact3 --out rerun_v3` | Tie ranges at 12 assets, omission and budget sweeps (about 2 minutes) | [results/v3/](results/v3/) |
| `python -m qpay.scale --out rerun_scale` | Networks of 12 to 96 assets (about 3 minutes) | [results/v3/scale/](results/v3/scale/) |
| `python -m qpay.verify_results --results results` | Checks the single-wave study | [results/](results/) |
| `python -m qpay.replay_v2` | Checks saved schedules, quorum, workload and queue results | [results/v2/](results/v2/) |

Fresh timings differ between machines. Fixed inputs and seeds reproduce the model results within numerical tolerance.

<details>
<summary>Earlier single-value results (v1 and v2)</summary>

Versions 0.1 and 0.2 reported one partial-planner value per setting: 48.21% against 55.57% (single wave, 55% budget) and 32.21% against 36.55% (three waves). Each reflects one choice among tied optima and can depend on the solver version. The files are kept as a record; use the ranges above instead.

</details>

## Repository map

| Path | Content |
| --- | --- |
| [qpay/](qpay/) | Model, planners, tie analysis, signed evidence, inventories, workload and plots |
| [tests/](tests/) | Unit and integration tests |
| [results/](results/) | Saved raw data and summaries, including a Windows replication |
| [assets/](assets/) | Figures |
| [literature/](literature/) | Source catalogue compiled for the v2 draft |
| [docs/](docs/) | Reproduction runbook and mathematical checks |
| [SHA256SUMS.txt](SHA256SUMS.txt) | File integrity manifest |

## Scope and limits

This is a research prototype, not a banking application, protocol or certified security product. Topologies, costs, impacts and horizons are synthetic. Signature pins are self-issued for the example. "PQCBOM" is a local research schema, not a ratified standard or a CycloneDX artifact. See [SECURITY.md](SECURITY.md).

## Author and citation

**Sunil Gentyala**, HCL America Inc. (HCLTech), Dallas, TX, USA. Affiliation does not imply employer endorsement. To cite this software, use [CITATION.cff](CITATION.cff).

Released under the [MIT License](LICENSE).
