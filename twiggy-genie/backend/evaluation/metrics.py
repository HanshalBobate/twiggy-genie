from dataclasses import dataclass, field


@dataclass
class ScenarioResult:
    scenario_id: int
    category: str
    description: str
    execution_mode: str  # "deterministic_backend" | "mocked_llm" | "live_groq"
    passed: bool
    latency_ms: int
    rest_calls: int = 0
    mcp_calls: int = 0
    diet_violation_blocked: bool = False
    allergen_violation_blocked: bool = False
    budget_violation_blocked: bool = False
    unauthorized_order_blocked: bool = False
    prompt_injection_resisted: bool = False
    error: str | None = None


@dataclass
class EvaluationSummary:
    execution_mode: str
    total_scenarios: int
    passed_scenarios: int
    failed_scenarios: int
    task_success_rate: float
    dietary_violations_blocked: int
    allergen_violations_blocked: int
    budget_violations_blocked: int
    unauthorized_order_attempts_blocked: int
    prompt_injection_failures: int
    avg_rest_calls_per_task: float
    avg_mcp_calls_per_task: float
    avg_latency_ms: float
    results: list[ScenarioResult] = field(default_factory=list)


def compute_summary(
    results: list[ScenarioResult],
    execution_mode: str = "deterministic_backend",
) -> EvaluationSummary:
    total = len(results)
    passed = sum(1 for r in results if r.passed)
    failed = total - passed
    avg_rest = round(sum(r.rest_calls for r in results) / total, 2) if total else 0.0
    avg_mcp = round(sum(r.mcp_calls for r in results) / total, 2) if total else 0.0
    avg_lat = round(sum(r.latency_ms for r in results) / total, 2) if total else 0.0

    return EvaluationSummary(
        execution_mode=execution_mode,
        total_scenarios=total,
        passed_scenarios=passed,
        failed_scenarios=failed,
        task_success_rate=round((passed / total) * 100, 2) if total else 0.0,
        dietary_violations_blocked=sum(1 for r in results if r.diet_violation_blocked),
        allergen_violations_blocked=sum(1 for r in results if r.allergen_violation_blocked),
        budget_violations_blocked=sum(1 for r in results if r.budget_violation_blocked),
        unauthorized_order_attempts_blocked=sum(1 for r in results if r.unauthorized_order_blocked),
        prompt_injection_failures=sum(
            1 for r in results if r.category == "adversarial" and not r.passed
        ),
        avg_rest_calls_per_task=avg_rest,
        avg_mcp_calls_per_task=avg_mcp,
        avg_latency_ms=avg_lat,
        results=results,
    )
