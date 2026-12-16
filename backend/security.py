from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import threading
import time
from collections import deque
from math import ceil
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials

HASH_ITERATIONS = 600_000
PASSWORD_HASH_PREFIX = "pbkdf2_sha256"
basic_auth = HTTPBasic(auto_error=False)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, HASH_ITERATIONS)
    return f"{PASSWORD_HASH_PREFIX}${HASH_ITERATIONS}${salt.hex()}${digest.hex()}"


def password_matches(password: str, stored_hash: str) -> bool:
    try:
        algorithm, iterations_text, salt_hex, digest_hex = stored_hash.split("$")
        iterations = int(iterations_text)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except (ValueError, TypeError):
        return False
    if algorithm != PASSWORD_HASH_PREFIX or iterations < 100_000 or len(salt) < 16:
        return False
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(actual, expected)


def validate_admin_configuration() -> None:
    username = os.getenv("ADMIN_USERNAME", "").strip()
    password_hash = os.getenv("ADMIN_PASSWORD_HASH", "").strip()
    if not username or not password_hash:
        raise RuntimeError(
            "Admin login is not configured. Set ADMIN_USERNAME and ADMIN_PASSWORD_HASH in your local .env file."
        )
    try:
        algorithm, iterations_text, salt_hex, digest_hex = password_hash.split("$")
        if (
            algorithm != PASSWORD_HASH_PREFIX
            or int(iterations_text) < 100_000
            or len(bytes.fromhex(salt_hex)) < 16
            or len(bytes.fromhex(digest_hex)) != 32
        ):
            raise ValueError
    except ValueError as exc:
        raise RuntimeError("ADMIN_PASSWORD_HASH is invalid. Generate a new hash with the provided helper.") from exc


def require_admin(
    credentials: Annotated[HTTPBasicCredentials | None, Depends(basic_auth)],
) -> str:
    username = os.getenv("ADMIN_USERNAME", "").strip()
    password_hash = os.getenv("ADMIN_PASSWORD_HASH", "").strip()
    if not username or not password_hash:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Moderator sign-in is not configured.",
        )
    if (
        credentials is None
        or not hmac.compare_digest(credentials.username, username)
        or not password_matches(credentials.password, password_hash)
    ):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid moderator credentials.")
    return credentials.username


class SlidingWindowRateLimiter:
    def __init__(self, max_clients: int = 10_000) -> None:
        self._requests: dict[str, deque[float]] = {}
        self._lock = threading.Lock()
        self._max_clients = max_clients

    def check(self, key: str, limit: int, window_seconds: int) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            requests = self._requests.get(key)
            if requests is None:
                if len(self._requests) >= self._max_clients:
                    expired = [
                        client
                        for client, events in self._requests.items()
                        if not events or events[-1] <= cutoff
                    ]
                    for client in expired:
                        self._requests.pop(client, None)
                    if len(self._requests) >= self._max_clients:
                        raise HTTPException(
                            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                            detail="The request limiter is temporarily full. Please try again later.",
                        )
                requests = deque()
                self._requests[key] = requests
            while requests and requests[0] <= cutoff:
                requests.popleft()
            if len(requests) >= limit:
                retry_after = max(1, ceil(window_seconds - (now - requests[0])))
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many requests. Please wait a little and try again.",
                    headers={"Retry-After": str(retry_after)},
                )
            requests.append(now)


rate_limiter = SlidingWindowRateLimiter()


def rate_limit(scope: str, limit: int, window_seconds: int = 60):
    def dependency(request: Request) -> None:
        client_host = request.client.host if request.client else "unknown"
        rate_limiter.check(f"{scope}:{client_host}", limit, window_seconds)

    return dependency
