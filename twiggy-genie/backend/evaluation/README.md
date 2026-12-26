# Twiggy Genie Evaluation Framework

Runs deterministic end-to-end evaluation scenarios against the FastAPI + SQLite + Guardrails + MCP backend.

## Running

```powershell
cd twiggy-genie\backend
.venv\Scripts\python.exe -m evaluation.run_evaluation
```

## Outputs

- `evaluation_report.json` — Full structured metrics and per-scenario results
- `evaluation_report.md` — Human-readable summary and failure analysis
- `evaluation_results.csv` — Tabular scenario outcomes
