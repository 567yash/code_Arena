"""Execute untrusted code in CPython WASI, hosted by Wasmtime.

The wasi-python distribution provides CPython compiled to WASI and applies
capability, memory, fuel, wall-clock and stdout limits. Student code never runs
through host exec/eval or an unrestricted host subprocess.
"""
import os


class RunnerUnavailable(RuntimeError):
    pass


class StudentRuntimeError(RuntimeError):
    pass


class StudentTimeout(RuntimeError):
    pass


def run_python(source, stdin="", timeout_seconds=5):
    try:
        from wasi_python import run
    except ImportError as exc:
        raise RunnerUnavailable("The CPython WASI sandbox is not installed. Run the project setup script to install wasi-python and Wasmtime.") from exc
    try:
        result = run(
            ["-I", "-c", source],
            stdin=stdin.encode("utf-8"),
            fuel=int(os.getenv("WASI_FUEL", "500000000")),
            memory_bytes=128 * 1024 * 1024,
            output_bytes=65536,
            deadline_s=max(1, min(10, int(timeout_seconds))),
        )
    except Exception as exc:
        raise RunnerUnavailable("CPython WASI could not start: " + str(exc)[:300]) from exc
    stdout = result.stdout.decode("utf-8", errors="replace")
    stderr = result.stderr.decode("utf-8", errors="replace")
    if result.trapped:
        trap = str(result.trapped)
        if "deadline" in trap.lower() or "fuel" in trap.lower():
            raise StudentTimeout("Execution exceeded the WASI time or instruction limit.")
        raise StudentRuntimeError((stderr or trap)[:4000])
    if result.truncated:
        raise StudentTimeout("Program output exceeded the 64 KB limit.")
    if result.exit_code != 0:
        raise StudentRuntimeError((stderr or f"Program exited with code {result.exit_code}.")[:4000])
    return stdout

