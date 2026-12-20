import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent

DEALERS = [
    "https://www.findlayacura.com/",
    "https://www.findlaygmcprescott.com/",
    "https://www.longotoyota.com/",
    "https://www.porscheannarbor.com/",
]


def evaluate(url, deadline, output, retries):
    attempts = []
    for number in range(1, retries + 2):
        started = time.monotonic()
        command = [
            sys.executable, str(ROOT / "main.py"),
            "--url", url, "--passive", "--probe-modal",
            "--deadline", str(deadline)
        ]
        try:
            process = subprocess.run(
                command, capture_output=True, text=True,
                encoding="utf-8", errors="replace",
                timeout=deadline + 20
            )
            try:
                result = json.loads(process.stdout)
            except ValueError:
                result = {"status": "INVALID_OUTPUT"}
            result["exit_code"] = process.returncode
            result["stderr"] = process.stderr
        except subprocess.TimeoutExpired as exc:
            result = {
                "status": "PROCESS_TIMEOUT",
                "exit_code": None,
                "stderr": (exc.stderr or b"").decode(
                    "utf-8", errors="replace"
                ) if isinstance(exc.stderr, bytes) else exc.stderr
            }
        result["seconds"] = round(time.monotonic() - started, 2)
        result["attempt"] = number
        attempts.append(result)
        output.write_text(json.dumps({
            "homepage": url, "attempts": attempts
        }, indent=2), encoding="utf-8")
        print(
            result["status"], result["seconds"],
            "seconds", "exit=", result["exit_code"],
            flush=True
        )
        if result["status"] == "DRY_RUN_READY":
            break
        if result["status"] not in (
            "PROCESS_TIMEOUT", "DEADLINE_EXCEEDED"
        ):
            break
    return attempts[-1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--deadline", type=int, default=90)
    parser.add_argument("--retries", type=int, choices=(0, 1), default=1)
    args = parser.parse_args()
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    results = []
    for index, url in enumerate(DEALERS, 1):
        print(f"TESTING={index}/{len(DEALERS)} | {url}", flush=True)
        result = evaluate(
            url, args.deadline,
            output / f"dealer-{index}.json", args.retries
        )
        results.append({
            "homepage": url,
            "status": result["status"],
            "seconds": result["seconds"],
            "exit_code": result["exit_code"],
            "failure_stage": result.get("failure_stage"),
            "vehicle": result.get("vehicle"),
            "error": result.get("error")
        })
    ready = sum(r["status"] == "DRY_RUN_READY" for r in results)
    summary = {
        "ready": ready,
        "total": len(results),
        "live_submissions": 0,
        "results": results
    }
    (output / "summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2))
    return 0 if ready == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
