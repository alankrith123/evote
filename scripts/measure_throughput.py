"""
Run from repo root: python scripts/measure_throughput.py
Measures mean time for encrypt_vote + mine() on a throwaway chain — edit candidate list if needed.
Prints estimated votes/sec for pasting into ppt_benchmark_charts/src/App.jsx (OUR_MEASURED_TPS).
"""
from __future__ import annotations

import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from Blockchain import Blockchain
from homomorphic import load_or_generate_keys, encrypt_vote

TRIALS = 15
CANDIDATES = ["A", "B", "C"]
CHOSEN = "B"


def main() -> None:
    pub, _priv = load_or_generate_keys()
    times: list[float] = []
    for _ in range(TRIALS):
        bc = Blockchain()
        tx = encrypt_vote(CHOSEN, CANDIDATES, pub)
        import json

        payload = json.dumps({"type": "ENCRYPTED_VOTE", "voter": "bench", "votes": tx})
        t0 = time.perf_counter()
        bc.add_new_transaction(payload)
        bc.mine()
        times.append(time.perf_counter() - t0)

    mean_s = statistics.mean(times)
    tps = 1.0 / mean_s if mean_s > 0 else 0
    print(f"Trials: {TRIALS}")
    print(f"Mean vote path (encrypt in payload + mine new block): {mean_s*1000:.2f} ms (std {statistics.stdev(times)*1000:.2f} ms)")
    print(f"Estimated throughput (single-threaded, same machine): {tps:.4f} votes/sec")
    print(f"Paste as OUR_MEASURED_TPS: {round(tps, 4)}")
    print(
        "\nNote: This is in-process crypto+chain only (no Django/HTTP/face). "
        "For 'end-user' latency, time a full browser vote in DevTools and compute 1/mean_duration_s."
    )


if __name__ == "__main__":
    main()
