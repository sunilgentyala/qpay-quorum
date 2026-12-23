"""Local primitive benchmarks: no custom cryptography or production protocol."""
import platform
import statistics
import time
import cryptography
from cryptography.hazmat.backends.openssl.backend import backend
from cryptography.hazmat.primitives.asymmetric import ed25519, mldsa, mlkem, x25519
import numpy as np

MESSAGE = b'{"amount_minor":100,"currency":"USD","id":"synthetic-only"}'


def measure(fn, n, warm=20):
    for _ in range(warm):
        fn()
    values = []
    for _ in range(n):
        t = time.perf_counter_ns()
        fn()
        values.append((time.perf_counter_ns() - t) / 1000)
    return {"median_us": statistics.median(values), "p95_us": float(np.quantile(values, .95)),
            "samples_us": values}


def benchmark(n=500):
    if n < 10:
        raise ValueError("need at least ten measurements")
    ed = ed25519.Ed25519PrivateKey.generate()
    ds = mldsa.MLDSA65PrivateKey.generate()
    x, y = x25519.X25519PrivateKey.generate(), x25519.X25519PrivateKey.generate()
    kem = mlkem.MLKEM768PrivateKey.generate()
    ep, dp, xp, kp = ed.public_key(), ds.public_key(), y.public_key(), kem.public_key()
    es, dss = ed.sign(MESSAGE), ds.sign(MESSAGE)
    shared, ct = kp.encapsulate()
    assert shared == kem.decapsulate(ct)
    assert x.exchange(xp) == y.exchange(x.public_key())
    ep.verify(es, MESSAGE); dp.verify(dss, MESSAGE)
    funcs = {"ed25519_sign": lambda: ed.sign(MESSAGE), "ed25519_verify": lambda: ep.verify(es, MESSAGE),
             "mldsa65_sign": lambda: ds.sign(MESSAGE), "mldsa65_verify": lambda: dp.verify(dss, MESSAGE),
             "x25519_exchange": lambda: x.exchange(xp), "mlkem768_encapsulate": kp.encapsulate,
             "mlkem768_decapsulate": lambda: kem.decapsulate(ct)}
    times = {name: measure(fn, n) for name, fn in funcs.items()}
    return {"environment": {"python": platform.python_version(), "platform": platform.platform(),
                            "machine": platform.machine(), "processor": platform.processor(),
                            "cryptography": cryptography.__version__, "openssl": backend.openssl_version_text()},
            "iterations_per_operation": n, "message_bytes": len(MESSAGE),
            "sizes": {"ed25519_signature": len(es), "mldsa65_signature": len(dss),
                      "x25519_public_key": len(xp.public_bytes_raw()),
                      "mlkem768_public_key": len(kp.public_bytes_raw()),
                      "mlkem768_ciphertext": len(ct), "mlkem768_shared_secret": len(shared)},
            "timing": times}


def overhead(bench):
    """Illustrative per-use *increment* (us, bytes), not measured end-to-end latency.
    One key exchange is amortized over 100 payments with cached long-lived KEM public key.
    The PQC-only replacement omits certificates, framing and rekey costs.
    """
    t = {k: v["p95_us"] for k,v in bench["timing"].items()}
    z = bench["sizes"]
    return {
      "sig": (max(0., t["mldsa65_sign"] + t["mldsa65_verify"] -
                  t["ed25519_sign"] - t["ed25519_verify"]), z["mldsa65_signature"] - z["ed25519_signature"]),
      "kem": (max(0., t["mlkem768_encapsulate"] + t["mlkem768_decapsulate"] -
                  2*t["x25519_exchange"])/100,
              (z["mlkem768_ciphertext"]-2*z["x25519_public_key"])/100)
    }
