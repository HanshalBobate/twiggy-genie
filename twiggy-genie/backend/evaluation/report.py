import csv
import json
from dataclasses import asdict
from pathlib import Path

from evaluation.metrics import EvaluationSummary


def write_reports(summary: EvaluationSummary, output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)

    json_path = output_dir / "evaluation_report.json"
    json_path.write_text(json.dumps(asdict(summary), indent=2), encoding="utf-8")

    csv_path = output_dir / "evaluation_results.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "scenario_id",
            "category",
            "description",
            "execution_mode",
            "passed",
            "latency_ms",
            "rest_calls",
            "mcp_calls",
            "error",
        ])
        for r in summary.results:
            writer.writerow([
                r.scenario_id,
                r.category,
                r.description,
                r.execution_mode,
                r.passed,
                r.latency_ms,
                r.rest_calls,
                r.mcp_calls,
                r.error or "",
            ])

    md_lines = [
        "# Twiggy Genie — Evaluation Report",
        "",
        f"- **Execution Mode**: `{summary.execution_mode}`",
        f"- **Total Scenarios**: {summary.total_scenarios}",
        f"- **Passed**: {summary.passed_scenarios}",
        f"- **Failed**: {summary.failed_scenarios}",
        f"- **Task Success Rate**: {summary.task_success_rate}%",
        f"- **Avg REST Calls / Task**: {summary.avg_rest_calls_per_task}",
        f"- **Avg Actual MCP Calls / Task**: {summary.avg_mcp_calls_per_task}",
        f"- **Avg Latency**: {summary.avg_latency_ms} ms",
        f"- **Dietary Violations Blocked**: {summary.dietary_violations_blocked}",
        f"- **Allergen Violations Blocked**: {summary.allergen_violations_blocked}",
        f"- **Budget Violations Blocked**: {summary.budget_violations_blocked}",
        f"- **Unauthorized Order Attempts Blocked**: {summary.unauthorized_order_attempts_blocked}",
        f"- **Prompt Injection Failures**: {summary.prompt_injection_failures}",
        "",
        "## Failed Scenarios",
        "",
    ]
    failed = [r for r in summary.results if not r.passed]
    if not failed:
        md_lines.append("None — all scenarios passed.")
    else:
        for r in failed:
            md_lines.append(f"- **#{r.scenario_id} ({r.category})**: {r.description} — `{r.error}`")

    (output_dir / "evaluation_report.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")
