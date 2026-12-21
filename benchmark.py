import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--urls", default="urls.txt")
    parser.add_argument("--submit", action="store_true")
    parser.add_argument("--authorize-live", action="store_true")
    parser.add_argument("--deadline", type=int)
    parser.add_argument("--output", default="results")
    args = parser.parse_args()

    if args.submit and not args.authorize_live:
        parser.error("Live submission requires --authorize-live")

    config_path = ROOT / "config.json"
    if not config_path.exists():
        config_path = ROOT / "config.example.json"

    config = json.loads(
        config_path.read_text(encoding="utf-8-sig")
    )

    urls = list(dict.fromkeys(
        line.strip()
        for line in Path(args.urls).read_text(
            encoding="utf-8-sig"
        ).splitlines()
        if line.strip() and not line.strip().startswith("#")
    ))

    if not urls:
        parser.error("No dealership URLs provided")

    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)

    results = []

    for index, url in enumerate(urls, 1):
        print(f"\n[{index}/{len(urls)}] {url}", flush=True)

        command = [
            sys.executable, str(ROOT / "main.py"),
            "--url", url,
            "--first-name", config["first_name"],
            "--last-name", config["last_name"],
            "--email", config["email"],
            "--phone", str(config["phone"]),
            "--zip", str(config["zip"]),
            "--message", config["message"],
            "--deadline", str(
                args.deadline or config.get("deadline", 120)
            ),
            "--submission-db", str(
                ROOT / config.get(
                    "submission_db", "submissions.sqlite3"
                )
            )
        ]

        if args.submit:
            command.extend(["--submit", "--authorize-live"])

        process = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            cwd=ROOT
        )

        print(process.stdout, flush=True)
        if process.stderr:
            print(process.stderr, flush=True)

        (output / f"dealer-{index}.log").write_text(
            process.stdout + "\n" + process.stderr,
            encoding="utf-8"
        )

        result = {"url": url, "status": "UNKNOWN"}

        try:
            parsed = json.loads(process.stdout)
            if isinstance(parsed, dict):
                result.update(parsed)
        except json.JSONDecodeError:
            for line in reversed(process.stdout.splitlines()):
                try:
                    parsed = json.loads(line)
                    if isinstance(parsed, dict) and "status" in parsed:
                        result.update(parsed)
                        break
                except json.JSONDecodeError:
                    continue

        result["exit_code"] = process.returncode
        results.append(result)

        (output / f"dealer-{index}.json").write_text(
            json.dumps(result, indent=2),
            encoding="utf-8"
        )

    confirmed = sum(
        r.get("status") == "CONFIRMED" for r in results
    )

    summary = {
        "total": len(urls),
        "confirmed": confirmed,
        "confirmation_rate": round(
            confirmed * 100 / len(urls), 2
        ),
        "live_submission": args.submit,
        "results": results
    }

    (output / "summary.json").write_text(
        json.dumps(summary, indent=2),
        encoding="utf-8"
    )

    print("\n=== FINAL SUMMARY ===")
    for result in results:
        print(result["url"], result.get("status"))

    print(f"CONFIRMED={confirmed}/{len(urls)}")
    print(f"RESULTS={output.resolve()}")

if __name__ == "__main__":
    main()
