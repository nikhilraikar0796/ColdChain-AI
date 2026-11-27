
import os
import subprocess
import sys
from pathlib import Path
from datetime import datetime


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "scripts"
LOG_FILE = ROOT / "scripts_test_results.txt"
TIMEOUT_SECONDS = 300

RATE_LIMIT_MARKERS = (
    "ratelimiterror",
    "rate limit reached",
    "rate limit exceeded",
    "rate_limit_exceeded",
    "error code: 429",
    "http 429",
    "too many requests",
)


def is_groq_rate_limit(output):
    """Identify external API rate-limit failures."""
    text = output.lower()
    return any(marker in text for marker in RATE_LIMIT_MARKERS)


def build_report(results, total, stopped_reason=None):
    """Build the current test summary."""
    counts = {
        status: sum(1 for _, result in results if result == status)
        for status in (
            "PASS",
            "FAIL",
            "BLOCKED",
            "TIMEOUT",
            "ERROR",
            "INTERRUPTED",
            "SKIPPED",
        )
    }

    lines = [
        "",
        "=" * 75,
        "FINAL TEST SUMMARY",
        "=" * 75,
        f"Total discovered : {total}",
        f"Executed         : {len(results)}",
        f"Passed           : {counts['PASS']}",
        f"Failed           : {counts['FAIL']}",
        f"Blocked          : {counts['BLOCKED']}",
        f"Timed out        : {counts['TIMEOUT']}",
        f"Runner errors    : {counts['ERROR']}",
        f"Interrupted      : {counts['INTERRUPTED']}",
        f"Skipped          : {counts['SKIPPED']}",
        "",
        "INDIVIDUAL RESULTS:",
    ]

    for module_name, status in results:
        lines.append(f"{status:12} {module_name}")

    if stopped_reason:
        lines.extend(["", f"STOP REASON: {stopped_reason}"])

    lines.extend([
        "",
        "=" * 75,
        f"Report generated: {datetime.now().astimezone().isoformat()}",
        f"Full output saved to: {LOG_FILE}",
        "=" * 75,
    ])

    return "\n".join(lines)


def save_report(complete_log, results, total, stopped_reason=None):
    """Persist the report after every test."""
    summary = build_report(results, total, stopped_reason)

    content = "\n".join(complete_log) + "\n" + summary

    LOG_FILE.write_text(content, encoding="utf-8")

    return summary


def main():
    test_files = sorted(
        path
        for path in SCRIPTS_DIR.rglob("test_*.py")
        if path.is_file()
    )

    if not test_files:
        print("No test_*.py files found in scripts folder.")
        return

    results = []
    complete_log = []

    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"

    total = len(test_files)

    print("=" * 75)
    print("COLDCHAIN-AI - COMPLETE SCRIPTS TEST RUNNER")
    print("=" * 75)
    print(f"Discovered tests: {total}")
    print(f"Timeout per test: {TIMEOUT_SECONDS} seconds")
    print("Groq rate-limit protection: ENABLED")
    print("Incremental report saving: ENABLED")
    print()

    stopped_reason = None
    stop_remaining_tests = False

    for index, test_file in enumerate(test_files, start=1):
        relative_path = test_file.relative_to(ROOT)
        module_name = ".".join(relative_path.with_suffix("").parts)

        header = (
            "\n"
            + "=" * 75
            + f"\nTEST {index}/{total}: {module_name}\n"
            + "=" * 75
        )

        print(header, flush=True)
        complete_log.append(header)

        try:
            process = subprocess.run(
                [sys.executable, "-m", module_name],
                cwd=ROOT,
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=TIMEOUT_SECONDS,
            )

            output = process.stdout or "(No output)"

            if is_groq_rate_limit(output):
                status = "BLOCKED"
                stop_remaining_tests = True
                stopped_reason = (
                    "Groq rate limit detected. Remaining tests were "
                    "not launched to avoid repeated quota failures."
                )
            else:
                status = "PASS" if process.returncode == 0 else "FAIL"

        except subprocess.TimeoutExpired as error:
            output = error.stdout or ""

            if isinstance(output, bytes):
                output = output.decode("utf-8", errors="replace")

            output += (
                f"\nTIMEOUT: Test exceeded "
                f"{TIMEOUT_SECONDS} seconds."
            )
            status = "TIMEOUT"

        except KeyboardInterrupt:
            output = "\nTest execution manually interrupted."
            status = "INTERRUPTED"
            stop_remaining_tests = True
            stopped_reason = "Manual interruption by user."

        except Exception as error:
            output = (
                f"RUNNER ERROR: {type(error).__name__}: {error}"
            )
            status = "ERROR"

        print(output, flush=True)
        print(f"\nRESULT: {status}", flush=True)

        complete_log.append(output)
        complete_log.append(f"\nRESULT: {status}\n")

        results.append((module_name, status))

        # Save immediately after every completed test.
        summary = save_report(
            complete_log,
            results,
            total,
            stopped_reason,
        )

        print("\nProgress report saved.", flush=True)

        if stop_remaining_tests:
            break

    if stop_remaining_tests:
        completed_modules = {name for name, _ in results}

        for test_file in test_files:
            relative_path = test_file.relative_to(ROOT)
            module_name = ".".join(relative_path.with_suffix("").parts)

            if module_name not in completed_modules:
                results.append((module_name, "SKIPPED"))

    summary = save_report(
        complete_log,
        results,
        total,
        stopped_reason,
    )

    print(summary)
    print("\nTest run completed.")


if __name__ == "__main__":
    main()
