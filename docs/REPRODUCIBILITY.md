# Reproducibility and manual execution

## Hardware and environment

The delivered CPU-native study needs no CUDA, GPU, quantum simulator or physical quantum hardware. An ordinary x86-64 or ARM64 system, Python 3.11+ and 8 GB RAM are a practical starting point. Reference runtime: Linux x86-64, Python 3.12.16. Windows/macOS directions are provided but not executed here. Use the README setup steps.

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

Expected: 31 tests pass (including the v2 checks), 45 strategy rows, 11 expected gate outcomes and 9 independent MILP objectives.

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

Retain raw JSON, CSV, figures and environment. The full run records per-operation samples, median/P95, empirically measured byte lengths, overhead proxy, masks, scenario risk, means, bootstrap intervals, sensitivity and gate outcomes. New timings will change selection; do not update a manuscript number without regenerating all dependent results. For a stronger benchmark, use process replicates, protocol-level throughput tests and hardware-controlled workloads.

## Optional GPU extension (not implemented or needed)
A GPU is relevant only if adding a learned agent (LLM, fraud classifier or dependency discovery model), not for current cryptography and optimization.
1. On an NVIDIA system, run nvidia-smi and record GPU memory, model and driver. Use the [official PyTorch selector](https://pytorch.org/get-started/locally/) for compatibility.
2. Create a separate environment. Install the matching official PyTorch wheel. Verify: python -c "import torch; print(torch.__version__, torch.cuda.is_available()); print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU only')"
3. Select an appropriately licensed model and sanitized synthetic data; record model revision/hash, tokenizer, license, dataset, inference configuration and device in extended AIBOM. No real payment data.
4. Have the model emit strictly typed proposals only. Keep independent deterministic verification and pinned signatures outside model authority. Never let a model execute payments, mutate infrastructure or certify its own readiness.
5. Pre-register evaluation, compare to deterministic baseline with independent truth labels, measure proposal accuracy, false admissions, abstention, provenance, inference latency and GPU peak memory. Test adversarial text as inert offline data.
6. Archive raw outputs and report only actual results.

This is future work, not a completed GPU experiment.

## Manuscript
Install a full TeX Live or MiKTeX distribution and run:

~~~bash
cd paper
latexmk -pdf -interaction=nonstopmode -halt-on-error manuscript.tex
~~~

The manuscript uses standard 12-point article class; IOP permits common TeX variants. A Tectonic build was used in the supplied PDF.

## Publish to GitHub
Review authorship, permissions, disclosures and license, then:

~~~bash
git init
git add .
git status
git commit -m "Add reproducible QPay-Quorum research artifact"
git branch -M main
~~~

Create an empty repository in Sunil's own GitHub account, copy the HTTPS remote URL, then:

~~~bash
git remote add origin YOUR_GITHUB_REPOSITORY_URL
git push -u origin main
~~~

Review the Actions tab for all OS jobs, choose a license, publish a release and optionally archive for a DOI. No public repository or DOI was created.

## v2 — preserve frozen results and regenerate in a new folder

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
