import hashlib

def sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()

def user_hash(username: str, salt: str) -> str:
    s = (username or "").lower()
    return sha256_hex(s + salt)

def text_hash(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()
