"""Compatibility entry point; prefer python -m benchmarks.context."""
from runpy import run_module

if __name__ == "__main__":
    run_module("benchmarks.context", run_name="__main__")
