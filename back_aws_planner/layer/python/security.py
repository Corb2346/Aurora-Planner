"""
security.py — Lambda Layer version

Adapted from back/security.py for use in AWS Lambda.

Key differences from the original:
- No os.environ / boto3 calls. Secret injection is done by shared_init.py.
- encrypt_text and decrypt_text receive a Fernet instance as the first parameter
  instead of using a module-level singleton built from os.getenv("ENCRYPTION_KEY").
- Password hashing helpers (get_password_hash, verify_password) are unchanged because
  they do not require any secrets.
"""

import bcrypt
from cryptography.fernet import Fernet


# ---------------------------------------------------------------------------
# Password hashing (stateless — no secrets required)
# ---------------------------------------------------------------------------

def get_password_hash(password: str) -> str:
    """Hash a plain-text password using bcrypt. The salt is embedded in the hash."""
    pwd_bytes = password.encode("utf-8")
    salt = bcrypt.gensalt()
    hashed_password = bcrypt.hashpw(pwd_bytes, salt)
    return hashed_password.decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain-text password against a bcrypt hash."""
    password_byte_enc = plain_password.encode("utf-8")
    hashed_password_bytes = hashed_password.encode("utf-8")
    return bcrypt.checkpw(password_byte_enc, hashed_password_bytes)


# ---------------------------------------------------------------------------
# Symmetric encryption (Fernet) — requires a Fernet instance passed in
# ---------------------------------------------------------------------------

def encrypt_text(fernet: Fernet, text: str) -> str:
    """Encrypt *text* using the provided Fernet instance. Returns the ciphertext as a string.

    If *text* is falsy (empty string or None) it is returned unchanged.
    """
    if not text:
        return text
    return fernet.encrypt(text.encode()).decode()


def decrypt_text(fernet: Fernet, encrypted_text: str) -> str:
    """Decrypt *encrypted_text* using the provided Fernet instance.

    If *encrypted_text* is falsy it is returned unchanged.
    If decryption fails (corrupted data, wrong key, etc.) returns "[Error de Descifrado]"
    without raising an exception, so callers can still return the rest of the response.
    """
    if not encrypted_text:
        return encrypted_text
    try:
        return fernet.decrypt(encrypted_text.encode()).decode()
    except Exception:
        return "[Error de Descifrado]"
