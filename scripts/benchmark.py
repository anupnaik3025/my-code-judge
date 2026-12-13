"""Reproducible latency & throughput benchmark against a running My Code Judge API."""

import concurrent.futures
import statistics
import time

import httpx

BASE_URL = "http://127.0.0.1:8000/api/v1"
SAMPLE_CODE = (
    "import sys\n"
    "d=list(map(int,sys.stdin.read().split()))\n"
    "n=d[0]; nums=d[1:1+n]; t=d[1+n]; seen={}\n"
    "for i,v in enumerate(nums):\n"
    "    if t-v in seen: print(f'{seen[t-v]} {i}'); break\n"
    "    seen[v]=i\n"
)


def run_one(client: httpx.Client) -> tuple[int, float]:
    t0 = time.perf_counter()
    res = client.post(
        f"{BASE_URL}/submissions",
        json={"problem_slug": "two-sum", "language": "python", "source_code": SAMPLE_CODE, "mode": "run"},
    )
    if res.status_code != 202:
        return res.status_code, (time.perf_counter() - t0) * 1000
    sub_id = res.json()["id"]
    while True:
        poll = client.get(f"{BASE_URL}/submissions/{sub_id}").json()
        if poll["status"] not in {"QUEUED", "RUNNING"}:
            return 200, (time.perf_counter() - t0) * 1000
        time.sleep(0.05)


def main() -> None:
    total_requests = 12
    with httpx.Client(timeout=20.0) as client:
        start = time.perf_counter()
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: run_one(client), range(total_requests)))
        total_sec = time.perf_counter() - start

    latencies = [ms for code, ms in results if code == 200]
    rejected = sum(1 for code, _ in results if code == 429)
    latencies.sort()
    p50 = statistics.median(latencies) if latencies else 0.0
    p95 = latencies[max(0, int(len(latencies) * 0.95) - 1)] if latencies else 0.0
    print(
        f"Completed={len(latencies)}/{total_requests}, RateLimited(429)={rejected}, "
        f"TotalTime={total_sec:.2f}s, P50={p50:.1f}ms, P95={p95:.1f}ms"
    )


if __name__ == "__main__":
    main()
