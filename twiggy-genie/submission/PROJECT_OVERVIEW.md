# Twiggy Genie — Project Overview

**Food ordering shouldn't be trapped inside an app.**

**Twiggy Genie** is an AI-native food commerce platform for **India AI Open Round 2**. It exposes a complete, guardrail-enforced ordering backend over the **Model Context Protocol (MCP)** so independent AI assistants — not just a proprietary website — can discover restaurants, inspect menus, manage carts, preview orders, obtain explicit confirmation, place orders, and track simulated deliveries.

## At a Glance
- **Catalog**: 120 restaurants and 3,000 dishes across 6 Indian cities (official competition dataset).
- **MCP Interface**: Remote Streamable HTTP `/mcp` with **exactly 8 tools**, Bearer auth, and zero `user_id` parameters.
- **Safety First**: Deterministic backend enforcement for diet (`veg`, `jain`, `eggetarian`, `nonveg`), allergens, budgets, prompt injection defense, and `> ₹2,000` high-value confirmations.
- **Observability**: Fail-safe `ai_traces` & live SSE `/admin/observability` dashboard covering both website agent turns and direct external MCP calls.
- **Web App**: Responsive Next.js 16 interface (`320–1920px`) with `HttpOnly` cookie BFF auth and SSE streaming chat.
- **Honest Disclosure**: Inventory counts, delivery ETAs, rider locations, and order tracking lifecycle are simulated.
