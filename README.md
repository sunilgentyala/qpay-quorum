<div align="center">

# QPay-Quorum

### Evidence-gated post-quantum migration for agent-assisted banking payments

**Research artifact · v0.2.0 · CPU-only · Offline experiments**

[Reproduce](docs/REPRODUCIBILITY.md) · [Literature audit](literature/references.tsv) · [Mathematics](docs/MATH_AND_VALIDATION.md)

**Sunil Gentyala** — primary and corresponding author  
Lead Cybersecurity and AI Security Consultant, HCL America Inc. (HCLTech), Dallas, TX, USA  
[sunil.gentyala@ieee.org](mailto:sunil.gentyala@ieee.org)

</div>

![Role-separated inventory, evidence gate, planner and evaluation](assets/architecture_v2.png)

> **Research question:** How should a payment operator prioritize migration of interdependent cryptographic assets, given incomplete inventory, readiness evidence and limited resources?

QPay-Quorum links AI and cryptographic inventories, uses actual standardized ML-KEM-768 and ML-DSA-65 APIs, and compares constrained migration schedules. It is not a banking application or a certified security product. All graphs, payment-like records and agent observations are synthetic; agents are deterministic roles, not deployed LLMs.
The dashed link in the diagram is conceptual: the v2 schedule receives simulated release times rather than outputs of the three-role quorum experiment.

## Current results (v0.3.1)

The partial-inventory planner often has several optima with the same objective that score differently on the complete graph, so results are reported as tie ranges. The single partial-planner values further down (32.21%, the 4.34 point gap and the 7.37 point single-wave gap) come from one tie choice, depend on the solver version and are kept only as the v1 and v2 record.

| Networks | Visibility loss (points) | Loss from planning one wave at a time |
| --- | --- | --- |
| 200 of 12 assets, enumerated | 2.16 to 5.77 | 1.27 |
| 100 of 96 assets, integer programs | 1.21 to 4.19 | 0.12 |

```bash
python -m unittest discover -s tests          # 37 tests
python -m qpay.exact3 --out rerun_v3          # 12 assets, about 2 minutes
python -m qpay.scale --out rerun_scale        # 12 to 96 assets, about 3 minutes
```

Results are in [results/v3/](results/v3/) and [results/v3/scale/](results/v3/scale/). All data are synthetic.

## At a glance

| Single-wave study (v1; preserved) | Three-wave extension (v2) |
| --- | --- |
| 40 paired networks; 600 strategy-budget cases | 36 paired networks; 108 three-wave schedules |
| 120 exact vs MILP objective checks | Robust scenarios with crossing horizons, staged releases and independent mask evaluation |
| 7,000 timed primitive operations | 5,400 actual timed record operations; 72 simulated queues |
| Two-role ML-DSA gate; 11 scripted outcomes | Three-role gate; 11 cases and 800,000 class-level vote trials |
| 55.57% vs 48.21% exposure reduction at 55% budget | 36.55% vs 34.93% full myopic vs 32.21% partial lookahead |

**The v2 release had 31 tests.** Full run, smoke and frozen-data replay logs are in [results/v2/](results/v2/). The GitHub Actions jobs for v0.3.0 passed on Windows, Linux and macOS.

## Results

### 01 · Complete dependency visibility and lookahead

![Three-wave reduction in modeled exposure, with bootstrap intervals](assets/v2_staged.png)

Joint lookahead improves over myopic by **1.62 percentage points** (95% synthetic bootstrap interval 0.58–2.99) and partial-graph lookahead by **4.34 points** (2.63–6.18). All schedules use the same physical constraints and are evaluated on complete graphs. These are not estimates of real banking risk.

### 02 · Signed evidence has a limit

![Three-role threshold and common failure sensitivity](assets/v2_quorum.png)

With independent assumed errors, a 2-of-3 gate has an analytical false admission of 1.8176%. With a hypothetical 5% shared failure, that increases to 6.72672%. Distinct keys do not guarantee truthful, independent observations. The probability parameters are illustrative, not measured LLM security rates.

### 03 · Crypto and operational trade-offs

![Local signed record CPU time and framing bytes](assets/v2_workflow.png)

At 10 records per exchange, local median service time was 151.45 μs classical versus 1342.84 μs PQC. Both modes sign and verify, derive keys and encrypt/decrypt. They are not TLS or equivalent-security-level comparisons. Certificates, HSMs and network time are excluded.

![Queue utilization and stable-only latency](assets/v2_queue.png)

At 300 modeled arrivals/s and batch 10, the empirical-service M/G/1 model has utilization 0.069 classical vs 0.521 PQC. PQC is unstable in this **single-server simulation** at 600 and 1000 arrivals/s, not an inferred production capacity.

<details>
<summary>Preserved v1 results and primitive calibration</summary>

![Exposure reduction by budget](assets/risk_budget.png)

120 independently checked exhaustive/MILP objective values agree within 1.60 × 10⁻¹⁴ absolute units. The full/partial exact paired difference at 55% budget is 7.37 pp (95% interval 4.53–10.44).

![Local CPU primitive timings](assets/crypto_timing.png)

7,000 actual primitive timing samples calibrate an additive proxy. P95 sums are not guarantees of end-to-end P95.

</details>

## Quick start

**No GPU, cloud account, real payment data or quantum computer required.** Use Python 3.11+ and compatible official binary wheels (reference Python 3.12.16). 

### Linux or macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m qpay.extended --out smoke-v2 --seeds 3 --records 20 --replicates 1 --votes 10000
python -m qpay.replay_v2 --results smoke-v2
python -m qpay.figures_v2 --results smoke-v2 --assets smoke-v2-assets
python -m qpay.bom2 --out smoke-v2/inventories
```

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m qpay.extended --out smoke-v2 --seeds 3 --records 20 --replicates 1 --votes 10000
.\.venv\Scripts\python.exe -m qpay.replay_v2 --results smoke-v2
```

### Full reference replay and fresh run

```bash
# Validate saved data without relying on fresh timings:
python -m qpay.verify_results --results results
python -m qpay.replay_v2
# Fresh CPU timings, no overwrite of reference observations:
python -m qpay.extended --out local-v2 --seeds 36 --records 300 --replicates 3 --votes 100000
python -m qpay.replay_v2 --results local-v2
python -m qpay.figures_v2 --results local-v2 --assets local-v2-assets
python -m qpay.bom2 --out local-v2/inventories
```

New timing samples will vary by host. Fixed inputs and seeds reproduce model summaries within numerical tolerance. More detailed v1 reproduction and optional GPU instructions are in the [runbook](docs/REPRODUCIBILITY.md).

## Navigate the artifact

| Path | Content |
| --- | --- |
| [qpay/](qpay/) | MILP, exhaustive search, signed gates, BOM, actual crypto, workload, replay and plot modules |
| [tests/](tests/) | Mathematical, crypto, integrity and integration tests |
| [results/](results/) | Frozen v1 data, original calibration and checks |
| [results/v2/](results/v2/) | New raw schedules, quorum probabilities, local record times, queue traces/summaries, logs |
| [results/v2/inventories/](results/v2/inventories/) | Local AIBOM/PQCBOM examples, signed evidence |
| [assets/](assets/) | Publication PDF and PNG plots |
| [literature/](literature/) | 48-source catalog; DOI, link, source type and relevance |
| [docs/](docs/) | Scientific method, reproduction, submission checklist |
| [.github/workflows/ci.yml](.github/workflows/ci.yml) | Proposed Linux, Windows and macOS CI |
| [SHA256SUMS.txt](SHA256SUMS.txt) | Delivered-file integrity manifest |

## Research integrity

- [Literature and research-gap review](docs/RESEARCH_GAP.md)
- [Mathematical validation](docs/MATH_AND_VALIDATION.md)
- [Security model](SECURITY.md)
- [IOP submission readiness](docs/SUBMISSION_CHECKLIST.md)
- [Citation metadata](CITATION.cff)
- [Change history](CHANGELOG.md)

The manuscript is submitted neither to IOP nor to any other venue; affiliation does not establish employer endorsement. The term PQCBOM is a local research schema, **not** a ratified standard or CycloneDX-conformant artifact. Signature pins are self-issued for the example. No real LLM, payment system, production key or quantum machine has been used. Author review, permissions, a license selection, final disclosure, independent bank validation and cross-platform checks are required before publication or production use. No repository DOI is claimed.
