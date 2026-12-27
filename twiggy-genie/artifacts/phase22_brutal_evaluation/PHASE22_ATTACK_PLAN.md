# Phase 22 Attack Plan (`PHASE22_ATTACK_PLAN.md`)

- **Objective**: Hostile, adversarial judge simulation against Twiggy Genie without modifying application source code or the live database.
- **Live DB Baseline SHA-256**: `04D00327122AC8435C76A53394C6E023BF468D008BF15C4A36F84A503C82E059` (verified **unchanged** after all attacks).
- **Isolated Environments**:
  - Suite A (`p22_suite_a.py`, port `8055`): Disposable temp SQLite copy + adversarial fixtures (`R_ADV`, `D_NULL_ALG`, `D_BAD_ALG`, `D_FISH`, `D_LAST_UNIT` stock=1, `R_BAD_HRS`, high-value dishes `₹1,999.99`/`₹2,000.00`/`₹2,000.01`, `ENFORCE_OPEN_HOURS=true`, frozen `12:00 IST`).
  - Suite B (`p22_suite_b_agent_inj.py`): In-process deterministic prompt injection & NLU/agent checks + 1 tiny live Groq SDK health probe.
  - Suite C (`p22_suite_c_frontend_e2e.py`, BE `8058`, FE `3199`): Real merged `frontend/` production build against real FastAPI disposable-DB server (zero mocks).
  - Suite D (`p22_suite_d_rest.py`, port `8057`): Fresh disposable DB for Phases 7, 8, 9, and 12 (isolated after Suite A's 50k-char MCP query stalled uvicorn!).
- **Strict Constraints Honored**: Zero source edits, zero live DB writes, zero real orders, zero commits/pushes/deployments, minimal Groq usage (1 single `max_tokens=16` probe = 89 tokens).
