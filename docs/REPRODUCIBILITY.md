# Reproducibility and manual execution

## Hardware and environment

The delivered CPU-native study needs no CUDA, GPU, quantum simulator or physical quantum hardware. An ordinary x86-64 or ARM64 system, Python 3.11+ and 8 GB RAM are a practical starting point. Reference runtime: Linux x86-64, Python 3.12.16. The tests also run on Windows, Linux and macOS in GitHub Actions, and a Windows replication is saved in `results/v3/host2_*`. Use the README setup steps.

The Python library's bundled backend may differ from system OpenSSL. Confirm it and actual primitive support:

~~~bash
python -c "from cryptography.hazmat.backends.openssl.backend import backend; print(backend.openssl_version_text())"
python -c "from cryptography.hazmat.primitives.asymmetric import mlkem,mldsa; print(mlkem.MLKEM768PrivateKey.generate().public_key()); print(mldsa.MLDSA65PrivateKey.generate().public_key())"
~~~

If PQC APIs fail, install a compatible official binary wheel or investigate. Never substitute mock primitives and report them as measurements.

## Smoke and full validation

~~~bash
python -m compileall -q qpay tests
python -m unittest discover -s tests -v
python -m qpay.experiment --out smoke-results --seeds 3 --samples 20
python -m qpay.verify_results --results smoke-results
python -m qpay.figures --results smoke-results --assets smoke-assets
~~~

Expected: 39 tests pass, 45 strategy rows, 11 expected gate outcomes and 9 independent MILP objectives.

### Deterministic replay
~~~bash
python -m qpay.experiment --out replay-results --seeds 40 --calibration results/crypto_benchmark.json
python -m qpay.verify_results --results replay-results
python -m qpay.figures --results replay-results --assets replay-assets
python -c "from pathlib import Path; files=['summary.json','scenarios.csv','scenarios.json','sensitivity.json','overhead.json','adversarial.json']; print({f:(Path('results',f).read_bytes()==Path('replay-results',f).read_bytes()) for f in files})"
~~~

The listed outputs were byte-identical in this runtime. Different NumPy versions may change last-bit float formatting; compare numerical values, masks, feasibility and solver objectives with tolerance. Randomized signatures are not compared.

## Independent hardware benchmark

Document CPU, RAM, OS, package versions, power/clock policy, cores and virtualization. Close unrelated workloads without altering managed settings. Run five independent process replicates. Linux/macOS:

~~~bash
for i in 1 2 3 4 5; do
  python -m qpay.experiment --out "local-run-$i" --seeds 40 --samples 1000
  python -m qpay.verify_results --results "local-run-$i"
done
python -m qpay.figures --results local-run-1 --assets local-assets-1
~~~

Windows PowerShell:

~~~powershell
1..5 | ForEach-Object {
  python -m qpay.experiment --out "local-run-$_" --seeds 40 --samples 1000
  python -m qpay.verify_results --results "local-run-$_"
}
~~~

Retain raw JSON, CSV, figures and environment. The full run records per-operation samples, median/P95, empirically measured byte lengths, overhead proxy, masks, scenario risk, means, bootstrap intervals, sensitivity and gate outcomes. New timings will change selection; do not update a reported number without regenerating all dependent results. For a stronger benchmark, use process replicates, protocol-level throughput tests and hardware-controlled workloads.

## v2: preserve frozen results and regenerate in a new folder

```bash
python -m qpay.replay_v2
python -m qpay.extended --out smoke-v2 --seeds 3 --records 20 --replicates 1 --votes 10000
python -m qpay.replay_v2 --results smoke-v2
python -m qpay.figures_v2 --results smoke-v2 --assets smoke-v2-assets
python -m qpay.bom2 --out smoke-v2/inventories
python -m qpay.extended --out local-v2 --seeds 36 --records 300 --replicates 3 --votes 100000
python -m qpay.replay_v2 --results local-v2
python -m qpay.figures_v2 --results local-v2 --assets local-v2-assets
```

Smoke: 9 schedules, 120 actual timed records and 72 finite-horizon queues. Full: 108 schedules, 5,400 records, 72 queues and 12 threshold settings from 800,000 class-level trials. The staged planner deliberately uses frozen v1 overhead.json; a new local calibration can be passed with --calibration (from a fresh v1 run) and produces a new, separately identified experiment. Workflow time is measured anew; queue summaries reflect that benchmark and do not establish production capacity. Replay recalculates all summaries and checks each saved schedule. Never use the default output location if you intend to preserve the archive.

The v2 catalogue is a targeted narrative search, not a systematic review. DOI links are provided where assigned; official source URLs are provided otherwise.

## v3: tie analysis

```bash
python -m qpay.exact3 --out rerun_v3
python -m qpay.scale --out rerun_scale
```

The first command enumerates every schedule of the 12-asset networks. The second covers 12 to 96 assets with integer programs. Compare the JSON output with `results/v3/`; only the recorded run time should differ.

## v4: confirmatory run

```bash
python -m qpay.confirm --assets 12
python -m qpay.confirm --assets 48
python -m qpay.confirm --calibration results/v4_overhead_kem22.json --out results/v4/kem_bytes_22
```

The plan is in `docs/CONFIRMATORY_PLAN.md`. The commands overwrite `results/v4/`; pass `--out` to keep the saved files. Summaries should match exactly. The third command is the 22.08-byte key-establishment sensitivity, which changes no mean loss at three decimals.
