"""Password hashing with scrypt (built into Python, so no extra install)."""
import hashlib
import hmac
import os

N, R, P = 2 ** 14, 8, 1


def hash_password(password):
    salt = os.urandom(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=N, r=R, p=P, dklen=32)
    return f'scrypt${salt.hex()}${digest.hex()}'


def verify_password(password, stored):
    try:
        _, salt_hex, digest_hex = stored.split('$')
        digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt_hex), n=N, r=R, p=P, dklen=32)
        return hmac.compare_digest(digest.hex(), digest_hex)
    except (ValueError, AttributeError):
        return False


# Used so that "unknown email" takes as long as "wrong password"
DUMMY_HASH = hash_password('not-a-real-password')
