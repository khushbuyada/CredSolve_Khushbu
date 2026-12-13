"""CLI runner for the Resolvr AI evaluation suite."""

from __future__ import annotations

import json
from evals.evaluator import execute_evaluation_suite

if __name__ == "__main__":
    report = execute_evaluation_suite()
    print(json.dumps(report, indent=2))
