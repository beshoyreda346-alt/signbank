"""Create (or reset) a bank staff account.

    python create_staff.py staff@example.com "Mona Ali"

The password is asked on the keyboard (not shown), or taken from the
SIGNBANK_STAFF_PASSWORD environment variable. Staff cannot sign up from the website.
"""
import getpass
import os
import sys
from datetime import datetime, timezone

import db
from app import DEFAULT_DB
from auth_utils import hash_password


def main():
    if len(sys.argv) != 3:
        sys.exit('usage: python create_staff.py EMAIL "FULL NAME"')
    email, name = sys.argv[1].strip().lower(), sys.argv[2].strip()
    password = os.environ.get('SIGNBANK_STAFF_PASSWORD') or getpass.getpass('Password (8+ chars): ')
    if len(password) < 8:
        sys.exit('Password must be at least 8 characters.')
    path = os.environ.get('SIGNBANK_DB', DEFAULT_DB)
    db.init_db(path)
    conn = db.connect(path)
    conn.execute(
        """INSERT INTO users (email, full_name, password_hash, role, created_at)
           VALUES (?, ?, ?, 'staff', ?)
           ON CONFLICT(email) DO UPDATE SET password_hash=excluded.password_hash,
                                            full_name=excluded.full_name, role='staff'""",
        (email, name, hash_password(password), datetime.now(timezone.utc).isoformat(timespec='seconds')))
    conn.commit()
    conn.close()
    print('Staff account ready:', email)


if __name__ == '__main__':
    main()
