"""Section 20 — Evaluator Validity & Test-Quality Audit Checks."""
from __future__ import annotations

import json

from .conftest import DATASET_DIR, PROJ_ROOT


class TestEvaluationIntegrity:
    def test_external_mcp_client_has_zero_backend_imports(self):
        import ast
        client_src = (PROJ_ROOT / "examples" / "external_mcp_client" / "client.py").read_text(encoding="utf-8")
        tree = ast.parse(client_src)
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])
        forbidden = {"app", "fastapi", "sqlalchemy", "sqlite3"}
        assert not (imported & forbidden), f"External client imports forbidden modules: {imported & forbidden}"

    def test_external_mcp_client_checks_native_is_error(self):
        """Checks whether examples/external_mcp_client/client.py inspects result.isError."""
        client_src = (PROJ_ROOT / "examples" / "external_mcp_client" / "client.py").read_text(encoding="utf-8")
        assert "isError" in client_src, "External MCP client ignores native result.isError flag!"

    def test_mcp_tool_executor_checks_native_is_error(self):
        """Checks whether agent/tool_executor.py inspects result.isError."""
        exec_src = (PROJ_ROOT / "backend" / "app" / "agent" / "tool_executor.py").read_text(encoding="utf-8")
        assert "isError" in exec_src, "MCPToolExecutor ignores native result.isError flag!"

    def test_official_llm_eval_covers_all_40_intents(self):
        """Checks whether run_official_llm_eval.py runs all 40 intents (currently SAMPLE_IDS = 1..25)."""
        src = (PROJ_ROOT / "backend" / "evaluation" / "run_official_llm_eval.py").read_text(encoding="utf-8")
        assert "range(1, 26)" not in src, "run_official_llm_eval.py only samples 25/40 intents!"

    def test_official_llm_eval_uses_isolated_db(self):
        """Checks that run_official_llm_eval.py does not import live app.database.SessionLocal directly."""
        src = (PROJ_ROOT / "backend" / "evaluation" / "run_official_llm_eval.py").read_text(encoding="utf-8")
        assert "from app.database import SessionLocal" not in src, (
            "run_official_llm_eval.py writes ChatSessions directly to the live SessionLocal DB!"
        )

    def test_backend_eval_intents_differs_from_official_dataset(self):
        official = json.loads((DATASET_DIR / "intents.json").read_text(encoding="utf-8"))
        backend_ev = json.loads((PROJ_ROOT / "backend" / "evaluation" / "intents.json").read_text(encoding="utf-8"))
        assert len(official) == 40
        assert len(backend_ev) == 32
        assert len({i["text"] for i in official}) == 13
