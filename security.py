# security.py
"""
Password hashing and document encryption for the ACS app.

- Passwords: PBKDF2-HMAC-SHA256 with per-user random salt.
- File encryption: uses Cryptography (Fernet/AES-128 in CBC-like w/ HMAC) if available.
  If the 'cryptography' package is NOT installed, a lightweight XOR fallback is used.
  (Fallback is OK for local testing, but install 'cryptography' for real security.)

Place this file next to app.py.
"""

import os, base64, hashlib, hmac
from typing import Tuple

# We read/write the secret key under the app's data folder
try:
    from acs_app.utils.paths_db import DATA_DIR
except Exception:
    # Minimal fallback: store beside this file if paths_db not present yet
    DATA_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "data"))

os.makedirs(DATA_DIR, exist_ok=True)

# ---------- Password hashing ----------

PBKDF2_ALGO = "pbkdf2_sha256"
PBKDF2_ITERATIONS = 200_000  # strong & fast enough for desktop
SALT_LEN = 16

def hash_password(password: str) -> str:
    """
    Returns a string like: pbkdf2_sha256$200000$<salt_b64>$<hash_b64>
    """
    if password is None:
        raise ValueError("Password must not be None")
    salt = os.urandom(SALT_LEN)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"{PBKDF2_ALGO}${PBKDF2_ITERATIONS}${base64.b64encode(salt).decode()}${base64.b64encode(dk).decode()}"

def check_password(password: str, stored: str) -> bool:
    try:
        algo, iters_s, salt_b64, hash_b64 = stored.split("$", 3)
        if algo != PBKDF2_ALGO:
            return False
        iters = int(iters_s)
        salt = base64.b64decode(salt_b64)
        old = base64.b64decode(hash_b64)
    except Exception:
        return False
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iters)
    return hmac.compare_digest(dk, old)

# ---------- Encryption key management ----------

KEY_PATH = os.path.join(DATA_DIR, "secret.key")

# Try to use real crypto if present; otherwise fallback
try:
    from cryptography.fernet import Fernet, InvalidToken  # type: ignore
    _HAVE_CRYPTO = True
except Exception:
    Fernet = None  # type: ignore
    InvalidToken = Exception  # type: ignore
    _HAVE_CRYPTO = False

def _load_or_create_key() -> bytes:
    """
    Loads the app's symmetric key, creating it if missing.
    If crypto is available, this is a Fernet key. Otherwise, a 32-byte random seed (used for XOR).
    """
    if os.path.exists(KEY_PATH):
        with open(KEY_PATH, "rb") as f:
            return f.read()
    if _HAVE_CRYPTO:
        key = Fernet.generate_key()  # urlsafe base64
    else:
        key = base64.urlsafe_b64encode(os.urandom(32))  # still base64-ish so file looks similar
    with open(KEY_PATH, "wb") as f:
        f.write(key)
    return key

# ---------- Bytes helpers ----------

def encrypt_bytes(raw: bytes) -> bytes:
    key = _load_or_create_key()
    if _HAVE_CRYPTO:
        return Fernet(key).encrypt(raw)
    # XOR fallback (development only)
    k = hashlib.sha256(key).digest()
    return bytes(b ^ k[i % len(k)] for i, b in enumerate(raw))

def decrypt_bytes(enc: bytes) -> bytes:
    key = _load_or_create_key()
    if _HAVE_CRYPTO:
        try:
            return Fernet(key).decrypt(enc)
        except InvalidToken:
            raise ValueError("Decryption failed (invalid key or corrupted data).")
    # XOR fallback (development only)
    k = hashlib.sha256(key).digest()
    return bytes(b ^ k[i % len(k)] for i, b in enumerate(enc))

# ---------- File helpers used by the app ----------

def encrypt_file(src_path: str, dst_path: str) -> None:
    """
    Read src_path, encrypt, and write dst_path (overwrites if exists).
    """
    with open(src_path, "rb") as f:
        raw = f.read()
    enc = encrypt_bytes(raw)
    os.makedirs(os.path.dirname(dst_path) or ".", exist_ok=True)
    with open(dst_path, "wb") as f:
        f.write(enc)

def decrypt_file(src_path: str, dst_path: str) -> None:
    """
    Read src_path (encrypted), decrypt, and write dst_path (overwrites if exists).
    """
    with open(src_path, "rb") as f:
        enc = f.read()
    raw = decrypt_bytes(enc)
    os.makedirs(os.path.dirname(dst_path) or ".", exist_ok=True)
    with open(dst_path, "wb") as f:
        f.write(raw)

# ---------- Optional: quick self-test ----------
if __name__ == "__main__":
    # Password test
    hpw = hash_password("admin")
    assert check_password("admin", hpw) and not check_password("wrong", hpw)

    # Crypto test (writes to DATA_DIR)
    test_in = os.path.join(DATA_DIR, "test.txt")
    test_out = os.path.join(DATA_DIR, "test.enc")
    test_back = os.path.join(DATA_DIR, "test.out.txt")
    with open(test_in, "wb") as f:
        f.write(b"hello secret world")
    encrypt_file(test_in, test_out)
    decrypt_file(test_out, test_back)
    assert open(test_back, "rb").read() == b"hello secret world"
    print("security.py self-test passed.")
