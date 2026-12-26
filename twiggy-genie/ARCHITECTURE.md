# Twiggy Genie — Architecture (Phase 1)

## System Architecture

```mermaid
flowchart LR
    Client["Client / Evaluator"] --> API["FastAPI App (app/main.py)"]
    API --> Auth["Auth & Eval Routers (/api/auth, /api/eval)"]
    API --> Commerce["Commerce Router (/api/restaurants, /api/dishes)"]
    Auth --> Security["Argon2 + SHA-256 Bearer Tokens"]
    Auth --> DB["SQLite (SQLAlchemy 2.0 ORM)"]
    Commerce --> DB
    Importer["Dataset Importer (scripts/import_dataset.py)"] --> DB
```

## Database Relationship Diagram

```mermaid
erDiagram
    users ||--o| user_profiles : has
    users ||--o{ auth_tokens : owns
    users ||--o{ carts : owns
    users ||--o{ orders : places
    restaurants ||--o{ dishes : serves
    carts ||--o{ cart_items : contains
    dishes ||--o{ cart_items : referenced_by
    orders ||--o{ order_items : contains
    orders ||--o| order_confirmations : confirmed_by
```

## Authentication Flow

1. User signs up (`POST /api/auth/signup`), logs in (`POST /api/auth/login`), or requests an evaluation token (`POST /api/eval/token`).
2. Passwords are hashed with Argon2 (`argon2-cffi`).
3. A 32-byte URL-safe random bearer token is generated via `secrets.token_urlsafe(32)`.
4. Only the SHA-256 hash of the token is stored in `auth_tokens` with `expires_at` (UTC).
5. Protected routes (`GET /api/auth/me`) validate the `Authorization: Bearer <token>` header against `auth_tokens` and check expiration.

## Dataset Import Flow

1. `scripts/import_dataset.py` invokes `import_dataset()` in `app/services/dataset_importer.py`.
2. Restaurants (`R001`–`R120`) are loaded first, skipping any existing IDs.
3. Dishes (`D0001`–`D3000`) are loaded next, validating `restaurant_id` foreign keys and converting rupee prices to integer `price_paise`.
4. An `ImportReport` (`imported`, `skipped`, `failed`, `errors`) is saved to `dataset/processed/import_report.json`.

## Order Placement Sequence

```mermaid
sequenceDiagram
    participant U as User / Client
    participant API as FastAPI (/api/orders)
    participant G as Guardrails
    participant DB as SQLite

    U->>API: POST /api/orders/preview
    API->>G: Validate diet, allergens, budget, open restaurant
    G-->>API: Valid
    API->>DB: Store OrderConfirmation (5m TTL, cart_snapshot_hash)
    API-->>U: confirmation_id, totals, ETA, warnings

    U->>API: POST /api/orders/place (confirmation_id)
    API->>DB: Verify confirmation unused, unexpired, matching cart hash
    API->>DB: Atomic UPDATE is_used=True + Create Order & OrderItems + Clear Cart
    API-->>U: 201 Created (Order details)
```

## MCP Server Architecture

```text
External AI Assistant
       |
       | Bearer Token
       v
Twiggy MCP Server (/mcp)
       |
       v
Authentication and User Context (MCPAuthMiddleware + ContextVar)
       |
       v
Existing Commerce Services (cart_service, order_service, delivery)
       |
       v
SQLite Database
```

## Genie Agent Sequence

```mermaid
sequenceDiagram
    participant U as User
    participant API as Genie API (/api/chat)
    participant G as Groq LLM
    participant MC as MCP Client
    participant MS as MCP Server (/mcp)
    participant CB as Commerce Backend
    participant DB as SQLite

    U->>API: POST /api/chat (Bearer Token)
    API->>MC: list_tools_for_groq()
    MC->>MS: tools/list (Bearer Token)
    API->>G: chat.completions.create(messages, tools)
    G-->>API: tool_calls
    API->>MC: call_tool(name, args)
    MC->>MS: tools/call (Bearer Token)
    MS->>CB: Service call
    CB->>DB: Query / Mutate
    DB-->>API: Result
    API-->>U: ChatResponse / SSE Stream
```

## Frontend BFF & Responsive Architecture

- **BFF Cookie Auth**: Next.js Route Handlers (`/api/auth/login`, `/api/auth/signup`, `/api/auth/logout`) store the bearer token in an `HttpOnly` cookie (`tg_token`). `/api/proxy/[...path]` attaches `Authorization: Bearer <token>` server-side and streams SSE responses (`text/event-stream`) directly to the browser.
- **Responsive Breakpoints**:
  - **Desktop (`lg:`)**: 3-column layout (Left Sidebar + Center Chat + Right Persistent Cart).
  - **Mobile/Tablet (`<lg:`)**: Compact top header with slide-out navigation drawer and bottom-sheet cart drawer.

## Security Boundaries & Design Decisions

- **Monetary precision**: All prices and budgets are stored as integer paise (`price_paise`, `budget_paise`).
- **No plaintext secrets**: Passwords use Argon2; bearer tokens are SHA-256 hashed at rest.
- **SQL injection prevention**: All queries use SQLAlchemy 2.0 ORM expressions.
- **Future Phase 2+**: `backend/app/mcp/` and `backend/app/agent/` are reserved for the Official Python MCP SDK server and Groq-powered ordering agent.
