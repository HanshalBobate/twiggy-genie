# Problem & Solution

## Problem
Traditional food delivery platforms trap ordering inside their own apps. If a user asks an independent AI assistant to order lunch, the assistant either cannot connect safely, relies on brittle UI scraping, or lacks verifiable server-side safety guarantees for allergies, budgets, and order consent.

## Solution
Twiggy Genie turns food commerce into a **headless, MCP-native service**:
1. **Standardized AI Integration**: Any compatible MCP client connects to `POST /mcp` using Streamable HTTP and Bearer auth — no frontend dependency.
2. **Backend-Enforced Safety (Not Prompt-Only)**: Even if an LLM is misled by prompt injection inside restaurant metadata (`R023`, `R041`, etc.), the server independently blocks allergen violations, diet mismatches, budget overruns, unauthorized IDOR access, confirmation replay, and unconfirmed orders over `₹2,000`.
3. **Human-in-the-Loop Checkout**: Ordering always follows `preview_order` → explicit confirmation → single-use `confirmation_id` → atomic `place_order`.
4. **Full Visibility**: Administrators inspect real-time execution traces, tool latencies, and blocked auth attempts in `/admin/observability`.
