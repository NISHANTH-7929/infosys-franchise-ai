"""Synchronize the configured admin account using the notebook's final admin-sync cell."""
import hashlib
import sqlite3
import authx
import config

def main():
    # Ensure app_users exists before applying the notebook's admin synchronization.
    authx.init()
    admin_email = config.ADMIN_EMAIL_ID.strip().lower()
    admin_password = config.ADMIN_PASSWORD

    with authx._c() as conn:
        admin = conn.execute(
            "SELECT * FROM app_users WHERE lower(username)=?", ("admin",)
        ).fetchone()
        email_owner = conn.execute(
            "SELECT * FROM app_users WHERE lower(email)=?", (admin_email,)
        ).fetchone()

        if email_owner and email_owner["username"].lower() != "admin":
            raise RuntimeError(
                "Admin email is already assigned to another username. Database was not changed."
            )

        if admin:
            conn.execute(
                "UPDATE app_users SET email=?, pw=?, role='Admin', failed=0, "
                "lock_until=NULL, status='active' WHERE lower(username)='admin'",
                (admin_email, authx.hash_pw(admin_password)),
            )
        else:
            conn.execute(
                "INSERT INTO app_users "
                "(email, username, pw, role, sq, sa, created) "
                "VALUES (?, 'admin', ?, 'Admin', ?, ?, ?)",
                (
                    admin_email,
                    authx.hash_pw(admin_password),
                    authx.QUESTIONS[0],
                    hashlib.sha256(b"infosys").hexdigest(),
                    authx.now(),
                ),
            )

    print(f"Admin account synchronized: {admin_email}")

if __name__ == "__main__":
    main()
