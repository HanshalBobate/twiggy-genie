"""Safe CLI script to grant admin access to an existing registered user.

Usage:
    python scripts/promote_admin.py user@example.com
"""
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select  # noqa: E402

from app.database import SessionLocal, init_db  # noqa: E402
from app.models.user import User  # noqa: E402


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python scripts/promote_admin.py <email>")
        return 1
    email = sys.argv[1].strip().lower()
    init_db()
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            print(f"User not found: {email}")
            return 1
        user.is_admin = True
        db.commit()
        print(f"Promoted {email} (id={user.id}) to admin.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
