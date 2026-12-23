<div align="center">

# QPay-Quorum

### Tied optima and hidden dependencies in post-quantum migration scheduling

[![Tests](https://github.com/sunilgentyala/qpay-quorum/actions/workflows/ci.yml/badge.svg)](https://github.com/sunilgentyala/qpay-quorum/actions/workflows/ci.yml)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB)
![Version 0.5.0](https://img.shields.io/badge/version-0.5.0-informational)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
![Data: synthetic](https://img.shields.io/badge/data-synthetic-orange)

[Results](#results) · [Quick start](#quick-start) · [Reproduce](docs/REPRODUCIBILITY.md) · [Mathematics](docs/MATH_AND_VALIDATION.md) · [Cite](CITATION.cff)

</div>

In what order should a payment network replace its quantum-vulnerable keys and signatures when its inventory of dependencies is incomplete?

QPay-Quorum schedules that migration in three waves and compares a planner that sees the whole dependency graph with one that sees only part of it. The partial planner often has **several optimal schedules that it cannot tell apart, but which perform differently on the real graph**. This repository reports the whole range, and tests which tie-break rule a planner should use.

## Results

Mean exposure reduction lost compared with full lookahead, in percentage points, on new networks of 12 assets (1,000 reference, 500 per other family):

| Planner and tie break | Reference | Heavy-tailed | Shared root | Tiered | Degree-hidden |
| --- | --- | --- | --- | --- | --- |
| Partial view, best tie (bound) | 1.92 | 1.32 | 1.01 | 3.03 | 2.50 |
| Partial view, spend and upgrade least documented first | 2.09 | 1.80 | 1.07 | 3.40 | 2.77 |
| **Partial view, spend the most budget** | **2.43** | **2.21** | **1.19** | **3.58** | **2.82** |
| Partial view, spend the least | 5.42 | 4.54 | 1.68 | 6.34 | 4.12 |
| Partial view, worst tie (bound) | 5.43 | 4.59 | 1.68 | 6.39 | 4.16 |
| Full view, one wave at a time, spend the most | 0.73 | 1.12 | 0.50 | 1.09 | 1.23 |

![Mean loss of each tie rule inside the range of tied optima, at 12 and 48 assets](assets/v4_tie_rules.png)

- Leaving budget idle is the main problem. Ordering by documentation is a refinement, and adds nothing detectable at 12 assets when heavily used assets are the worst recorded.
- With the same spend-aware tie rule for both planners, missing dependencies cost more than planning one wave at a time.
- Recording the dependencies of the assets that differ between optimal schedules reduces the worst-case loss more than recording as many random assets, but gains little once a good tie rule is in use. It is not a more accurate finder of missing records.

![Worst-tie loss with no audit, a random audit and an audit of the assets that differ between optima](assets/v4_audit.png)

Hypotheses and seeds were fixed in [docs/CONFIRMATORY_PLAN.md](docs/CONFIRMATORY_PLAN.md) before the first confirmatory run. The fifth family, the spend-aware one-wave planner and the decision rule were added after review and are marked as such there. The hypothesis comparing the documentation rule with a least-cost one-wave planner held only for the reference generator. The documentation rule was chosen after it did well on exploratory data. These figures describe a synthetic model. They are not estimates of risk at any bank.

## How it works

![Research architecture: inventories and signed evidence feed a readiness gate, a migration planner and an evaluation step](assets/architecture_v2.png)

- **Planner:** budgets, release dates, latency and payload limits, and three crossing threat scenarios, solved as a mixed-integer program.
- **Tie analysis:** exhaustive enumeration at 12 assets; repeated integer programs on larger networks, checked against the enumeration.
- **Tie rules:** use only the partial inventory, costs and budgets; the complete graph is used to score them.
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
| `python -m qpay.confirm --assets 12` | Confirmatory results at 12 assets (writes to `results/v4/`) | [results/v4/](results/v4/) |
| `python -m qpay.confirm --assets 48` | Confirmatory results at 48 assets | [results/v4/](results/v4/) |
| `python -m qpay.exact3 --out rerun_v3` | Exploratory tie ranges at 12 assets, omission and budget sweeps (about 2 minutes) | [results/v3/](results/v3/) |
| `python -m qpay.scale --out rerun_scale` | Exploratory joined networks of 12 to 96 assets (about 3 minutes) | [results/v3/scale/](results/v3/scale/) |
| `python -m qpay.verify_results --results results` | Checks the single-wave study | [results/](results/) |
| `python -m qpay.replay_v2` | Checks saved schedules, quorum, workload and queue results | [results/v2/](results/v2/) |

Fresh timings differ between machines. Fixed inputs and seeds reproduce the model results within numerical tolerance.

<details>
<summary>Earlier single-value results (v1 and v2)</summary>

Versions 0.1 and 0.2 reported one partial-planner value per setting: 48.21% against 55.57% (single wave, 55% budget) and 32.21% against 36.55% (three waves). Each reflects one choice among tied optima and can depend on the solver version. The files are kept as a record; use the results above instead.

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
