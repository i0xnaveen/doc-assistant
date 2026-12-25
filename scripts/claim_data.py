"""Move documents, chunks and chats that were created under an old free-form user id (before
accounts existed) to a real account.

    uv run python -m scripts.claim_data --from-user Naveen --email you@example.com          # dry run
    uv run python -m scripts.claim_data --from-user Naveen --email you@example.com --apply  # do it
"""
import argparse

from app.db import get_pool

TABLES = ("documents", "chunks", "conversations")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-user", required=True, help="the old user id, e.g. Naveen")
    ap.add_argument("--email", required=True, help="the account that should own the data")
    ap.add_argument("--apply", action="store_true", help="make the change (default: only show what would change)")
    args = ap.parse_args()

    with get_pool().connection() as conn:
        user = conn.execute("SELECT id, email FROM users WHERE lower(email) = lower(%s)", (args.email,)).fetchone()
        if user is None:
            raise SystemExit(f"No account with email {args.email}. Register in the app first.")
        new_id = str(user["id"])
        if new_id == args.from_user:
            raise SystemExit("Source and target are the same.")

        counts = {t: conn.execute(f"SELECT count(*) AS n FROM {t} WHERE user_id = %s", (args.from_user,)).fetchone()["n"] for t in TABLES}
        print(f"owned by {args.from_user!r}:", counts)
        print(f"target account: {user['email']} ({new_id}); it already owns:",
              {t: conn.execute(f"SELECT count(*) AS n FROM {t} WHERE user_id = %s", (new_id,)).fetchone()["n"] for t in TABLES})

        clash = conn.execute(
            """SELECT a.filename FROM documents a JOIN documents b ON a.sha256 = b.sha256
               WHERE a.user_id = %s AND b.user_id = %s""", (args.from_user, new_id)).fetchall()
        if clash:
            raise SystemExit("The account already has the same file(s): " + ", ".join(r["filename"] for r in clash)
                             + ". Delete them from one side first.")
        if not args.apply:
            print("\nDry run. Add --apply to move everything.")
            return
        for t in TABLES:  # one transaction: all or nothing
            conn.execute(f"UPDATE {t} SET user_id = %s WHERE user_id = %s", (new_id, args.from_user))
        print("\nMoved.")


if __name__ == "__main__":
    main()
