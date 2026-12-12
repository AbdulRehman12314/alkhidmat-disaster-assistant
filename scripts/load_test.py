"""Small load check against a running server.

Sends greeting questions, so it does not use LLM quota.

Usage:
    python scripts/load_test.py --users 5 --requests 10 --url http://127.0.0.1:8000
"""
import argparse
import json
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor


def one_call(base: str) -> tuple:
    body = json.dumps({"message": "hello"}).encode()
    req = urllib.request.Request(base + "/chat", data=body,
                                 headers={"Content-Type": "application/json"})
    started = time.time()
    try:
        with urllib.request.urlopen(req, timeout=60) as res:
            res.read()
            return time.time() - started, res.status
    except Exception as exc:  # noqa: BLE001
        return time.time() - started, getattr(exc, "code", 0)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--users", type=int, default=5)
    parser.add_argument("--requests", type=int, default=10)
    args = parser.parse_args()

    total = args.users * args.requests
    print(f"Sending {total} requests with {args.users} parallel clients to {args.url}")
    started = time.time()
    with ThreadPoolExecutor(max_workers=args.users) as pool:
        results = list(pool.map(lambda _: one_call(args.url), range(total)))
    elapsed = time.time() - started

    times = sorted(t for t, _ in results)
    ok = sum(1 for _, code in results if code == 200)
    print(f"OK: {ok}/{total}   total: {elapsed:.2f}s   rate: {total / elapsed:.1f} req/s")
    if times:
        print(f"p50: {times[len(times) // 2]:.2f}s   max: {times[-1]:.2f}s")


if __name__ == "__main__":
    main()
