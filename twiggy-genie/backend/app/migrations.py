import logging
from datetime import datetime, timezone

from sqlalchemy import Engine, text

logger = logging.getLogger(__name__)


def _table_exists(conn, table: str) -> bool:
    row = conn.execute(
        text("SELECT name FROM sqlite_master WHERE type='table' AND name=:t"),
        {"t": table},
    ).fetchone()
    return row is not None


def _columns(conn, table: str) -> set[str]:
    return {r[1] for r in conn.execute(text(f"PRAGMA table_info({table})")).fetchall()}


def _indexes(conn, table: str) -> set[str]:
    return {r[1] for r in conn.execute(text(f"PRAGMA index_list({table})")).fetchall()}


def _migration_001_phase2_orders_and_confirmations(conn) -> None:
    if _table_exists(conn, "orders"):
        cols = _columns(conn, "orders")
        if "subtotal_paise" not in cols:
            conn.execute(text("ALTER TABLE orders ADD COLUMN subtotal_paise INTEGER NOT NULL DEFAULT 0"))
            conn.execute(text("UPDATE orders SET subtotal_paise = total_paise WHERE subtotal_paise = 0"))
        if "delivery_fee_paise" not in cols:
            conn.execute(text("ALTER TABLE orders ADD COLUMN delivery_fee_paise INTEGER NOT NULL DEFAULT 0"))
        if "estimated_delivery_minutes" not in cols:
            conn.execute(text("ALTER TABLE orders ADD COLUMN estimated_delivery_minutes INTEGER"))
        if "cancelled_at" not in cols:
            conn.execute(text("ALTER TABLE orders ADD COLUMN cancelled_at DATETIME"))
        if "cancellation_reason" not in cols:
            conn.execute(text("ALTER TABLE orders ADD COLUMN cancellation_reason VARCHAR(500)"))

    if _table_exists(conn, "order_confirmations"):
        cols = _columns(conn, "order_confirmations")
        required = {"user_id", "cart_id", "cart_snapshot_hash", "subtotal_paise", "delivery_fee_paise", "total_paise", "estimated_delivery_minutes", "expires_at", "is_used", "used_at", "created_at"}
        if not required.issubset(cols):
            existing_count = conn.execute(text("SELECT COUNT(*) FROM order_confirmations")).fetchone()[0]
            # Check if any legacy confirmation row lacks a corresponding order/user
            if existing_count > 0:
                orphans = conn.execute(
                    text(
                        """
                        SELECT COUNT(*) FROM order_confirmations oc
                        LEFT JOIN orders o ON o.id = oc.order_id
                        WHERE o.id IS NULL
                        """
                    )
                ).fetchone()[0]
                if orphans > 0:
                    raise RuntimeError(
                        f"Cannot safely migrate order_confirmations: {orphans} legacy row(s) have no matching order."
                    )

            conn.execute(text("PRAGMA foreign_keys=OFF"))
            conn.execute(
                text(
                    """
                    CREATE TABLE order_confirmations_new (
                        id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
                        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                        cart_id INTEGER NOT NULL REFERENCES carts(id) ON DELETE CASCADE,
                        order_id INTEGER UNIQUE REFERENCES orders(id) ON DELETE SET NULL,
                        confirmation_code VARCHAR(64) NOT NULL UNIQUE,
                        cart_snapshot_hash VARCHAR(64) NOT NULL,
                        subtotal_paise INTEGER NOT NULL,
                        delivery_fee_paise INTEGER NOT NULL,
                        total_paise INTEGER NOT NULL,
                        estimated_delivery_minutes INTEGER NOT NULL,
                        expires_at DATETIME NOT NULL,
                        is_used BOOLEAN NOT NULL DEFAULT 0,
                        used_at DATETIME,
                        created_at DATETIME NOT NULL
                    )
                    """
                )
            )
            if existing_count > 0:
                conn.execute(
                    text(
                        """
                        INSERT INTO order_confirmations_new (
                            id, user_id, cart_id, order_id, confirmation_code,
                            cart_snapshot_hash, subtotal_paise, delivery_fee_paise,
                            total_paise, estimated_delivery_minutes, expires_at,
                            is_used, used_at, created_at
                        )
                        SELECT
                            oc.id,
                            o.user_id,
                            COALESCE((SELECT c.id FROM carts c WHERE c.user_id = o.user_id ORDER BY c.id LIMIT 1), 0),
                            oc.order_id,
                            oc.confirmation_code,
                            'legacy-migrated',
                            o.subtotal_paise,
                            o.delivery_fee_paise,
                            o.total_paise,
                            COALESCE(o.estimated_delivery_minutes, 30),
                            COALESCE(oc.confirmed_at, CURRENT_TIMESTAMP),
                            1,
                            oc.confirmed_at,
                            COALESCE(oc.confirmed_at, CURRENT_TIMESTAMP)
                        FROM order_confirmations oc
                        JOIN orders o ON o.id = oc.order_id
                        """
                    )
                )
            conn.execute(text("DROP TABLE order_confirmations"))
            conn.execute(text("ALTER TABLE order_confirmations_new RENAME TO order_confirmations"))
            conn.execute(
                text(
                    "CREATE UNIQUE INDEX IF NOT EXISTS ix_order_confirmations_confirmation_code "
                    "ON order_confirmations (confirmation_code)"
                )
            )
            conn.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS ix_order_confirmations_user_id "
                    "ON order_confirmations (user_id)"
                )
            )
            conn.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS ix_order_confirmations_cart_id "
                    "ON order_confirmations (cart_id)"
                )
            )
            conn.execute(text("PRAGMA foreign_keys=ON"))


def _migration_002_unique_cart_constraints(conn) -> None:
    if _table_exists(conn, "carts"):
        dups = conn.execute(
            text("SELECT user_id, COUNT(*) FROM carts GROUP BY user_id HAVING COUNT(*) > 1")
        ).fetchall()
        if dups:
            raise RuntimeError(
                f"Cannot add unique cart constraint: duplicate carts found for user_ids={[d[0] for d in dups]}"
            )
        conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ux_carts_user_id ON carts (user_id)"))

    if _table_exists(conn, "cart_items"):
        dups = conn.execute(
            text(
                "SELECT cart_id, dish_id, COUNT(*) FROM cart_items "
                "GROUP BY cart_id, dish_id HAVING COUNT(*) > 1"
            )
        ).fetchall()
        if dups:
            raise RuntimeError(
                f"Cannot add unique cart_item constraint: duplicate items found={dups}"
            )
        conn.execute(
            text(
                "CREATE UNIQUE INDEX IF NOT EXISTS ux_cart_items_cart_dish "
                "ON cart_items (cart_id, dish_id)"
            )
        )


def _migration_003_lowercase_emails(conn) -> None:
    if not _table_exists(conn, "users"):
        return
    collisions = conn.execute(
        text(
            "SELECT LOWER(TRIM(email)), COUNT(*) FROM users "
            "GROUP BY LOWER(TRIM(email)) HAVING COUNT(*) > 1"
        )
    ).fetchall()
    if collisions:
        raise RuntimeError(
            f"Cannot normalize emails: case-insensitive collisions found for {[c[0] for c in collisions]}"
        )
    conn.execute(text("UPDATE users SET email = LOWER(TRIM(email)) WHERE email != LOWER(TRIM(email))"))


def _migration_004_observability_and_admin(conn) -> None:
    if _table_exists(conn, "users"):
        cols = _columns(conn, "users")
        if "is_admin" not in cols:
            conn.execute(text("ALTER TABLE users ADD COLUMN is_admin BOOLEAN NOT NULL DEFAULT 0"))

    conn.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS ai_traces (
                id VARCHAR(64) PRIMARY KEY,
                session_id VARCHAR(64),
                user_ref VARCHAR(32) NOT NULL,
                model VARCHAR(128) NOT NULL,
                status VARCHAR(32) NOT NULL DEFAULT 'running',
                total_duration_ms INTEGER NOT NULL DEFAULT 0,
                ttfe_ms INTEGER,
                ttft_ms INTEGER,
                model_latency_ms INTEGER NOT NULL DEFAULT 0,
                mcp_latency_ms INTEGER NOT NULL DEFAULT 0,
                prompt_tokens INTEGER NOT NULL DEFAULT 0,
                completion_tokens INTEGER NOT NULL DEFAULT 0,
                estimated_cost_usd FLOAT,
                tool_call_count INTEGER NOT NULL DEFAULT 0,
                tool_failure_count INTEGER NOT NULL DEFAULT 0,
                guardrail_block_count INTEGER NOT NULL DEFAULT 0,
                created_at DATETIME NOT NULL,
                completed_at DATETIME
            )
            """
        )
    )
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_ai_traces_session_id ON ai_traces (session_id)"))
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_ai_traces_user_ref ON ai_traces (user_ref)"))
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_ai_traces_status ON ai_traces (status)"))
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_ai_traces_created_at ON ai_traces (created_at)"))

    conn.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS ai_trace_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                trace_id VARCHAR(64) NOT NULL REFERENCES ai_traces(id) ON DELETE CASCADE,
                parent_event_id INTEGER REFERENCES ai_trace_events(id) ON DELETE SET NULL,
                event_type VARCHAR(64) NOT NULL,
                tool_name VARCHAR(64),
                status VARCHAR(32) NOT NULL DEFAULT 'ok',
                duration_ms INTEGER,
                metadata_json JSON NOT NULL DEFAULT '{}',
                created_at DATETIME NOT NULL
            )
            """
        )
    )
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_ai_trace_events_trace_id ON ai_trace_events (trace_id)"))
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_ai_trace_events_event_type ON ai_trace_events (event_type)"))
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_ai_trace_events_tool_name ON ai_trace_events (tool_name)"))
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_ai_trace_events_created_at ON ai_trace_events (created_at)"))


def _migration_005_phase12_inventory_logistics_idempotency(conn) -> None:
    conn.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS dish_inventory (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                restaurant_id VARCHAR(32) NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
                dish_id VARCHAR(32) NOT NULL REFERENCES dishes(id) ON DELETE CASCADE,
                available_qty INTEGER NOT NULL DEFAULT 20 CHECK (available_qty >= 0),
                reserved_qty INTEGER NOT NULL DEFAULT 0 CHECK (reserved_qty >= 0),
                sold_qty INTEGER NOT NULL DEFAULT 0 CHECK (sold_qty >= 0),
                low_stock_threshold INTEGER NOT NULL DEFAULT 5,
                status VARCHAR(32) NOT NULL DEFAULT 'available',
                is_simulated BOOLEAN NOT NULL DEFAULT 1,
                updated_at DATETIME NOT NULL,
                UNIQUE (restaurant_id, dish_id)
            )
            """
        )
    )
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_dish_inventory_rest ON dish_inventory (restaurant_id)"))
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_dish_inventory_status ON dish_inventory (status)"))

    conn.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS inventory_ledger (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                inventory_id INTEGER NOT NULL REFERENCES dish_inventory(id) ON DELETE CASCADE,
                order_id INTEGER REFERENCES orders(id) ON DELETE SET NULL,
                event_type VARCHAR(32) NOT NULL,
                delta_available INTEGER NOT NULL DEFAULT 0,
                delta_reserved INTEGER NOT NULL DEFAULT 0,
                delta_sold INTEGER NOT NULL DEFAULT 0,
                note VARCHAR(255),
                created_at DATETIME NOT NULL
            )
            """
        )
    )
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_inv_ledger_inv_id ON inventory_ledger (inventory_id)"))

    conn.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS order_idempotency_keys (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                idempotency_key VARCHAR(128) NOT NULL,
                request_hash VARCHAR(64) NOT NULL,
                order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
                created_at DATETIME NOT NULL,
                UNIQUE (user_id, idempotency_key)
            )
            """
        )
    )
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_order_idem_user_id ON order_idempotency_keys (user_id)"))

    conn.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS delivery_partners (
                id VARCHAR(32) PRIMARY KEY,
                name VARCHAR(128) NOT NULL,
                status VARCHAR(32) NOT NULL DEFAULT 'available',
                current_order_id INTEGER REFERENCES orders(id) ON DELETE SET NULL,
                simulated_area VARCHAR(100) NOT NULL DEFAULT 'Central',
                is_simulated BOOLEAN NOT NULL DEFAULT 1,
                updated_at DATETIME NOT NULL
            )
            """
        )
    )
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_delivery_partners_status ON delivery_partners (status)"))

    conn.execute(
        text(
            """
            CREATE TABLE IF NOT EXISTS order_eta_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
                eta_minutes INTEGER NOT NULL,
                prep_minutes INTEGER NOT NULL DEFAULT 15,
                queue_delay_minutes INTEGER NOT NULL DEFAULT 0,
                travel_minutes INTEGER NOT NULL DEFAULT 15,
                source VARCHAR(64) NOT NULL DEFAULT 'simulated_dynamic',
                note VARCHAR(255),
                created_at DATETIME NOT NULL
            )
            """
        )
    )
    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_order_eta_history_order_id ON order_eta_history (order_id)"))


def _migration_006_user_profile_address_coords(conn) -> None:
    if _table_exists(conn, "user_profiles"):
        cols = _columns(conn, "user_profiles")
        if "address" not in cols:
            conn.execute(text("ALTER TABLE user_profiles ADD COLUMN address VARCHAR(500)"))
        if "lat" not in cols:
            conn.execute(text("ALTER TABLE user_profiles ADD COLUMN lat FLOAT"))
        if "lng" not in cols:
            conn.execute(text("ALTER TABLE user_profiles ADD COLUMN lng FLOAT"))


MIGRATIONS = [
    ("001_phase2_orders_and_confirmations", _migration_001_phase2_orders_and_confirmations),
    ("002_unique_cart_constraints", _migration_002_unique_cart_constraints),
    ("003_lowercase_emails", _migration_003_lowercase_emails),
    ("004_observability_and_admin", _migration_004_observability_and_admin),
    ("005_phase12_inventory_logistics_idempotency", _migration_005_phase12_inventory_logistics_idempotency),
    ("006_user_profile_address_coords", _migration_006_user_profile_address_coords),
]


def run_migrations(engine: Engine) -> list[str]:
    """Apply any unapplied SQLite schema migrations safely and idempotently."""
    if not str(engine.url).startswith("sqlite"):
        return []

    applied_now: list[str] = []
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version VARCHAR(128) PRIMARY KEY,
                    applied_at DATETIME NOT NULL
                )
                """
            )
        )
        existing = {
            r[0] for r in conn.execute(text("SELECT version FROM schema_migrations")).fetchall()
        }
        for version, fn in MIGRATIONS:
            if version in existing:
                continue
            logger.info("Applying migration %s", version)
            fn(conn)
            conn.execute(
                text("INSERT INTO schema_migrations (version, applied_at) VALUES (:v, :ts)"),
                {"v": version, "ts": datetime.now(timezone.utc).isoformat()},
            )
            applied_now.append(version)
    return applied_now
