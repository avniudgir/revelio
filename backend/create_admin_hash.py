from __future__ import annotations

import getpass

from backend.security import hash_password


def main() -> None:
    password = getpass.getpass("Choose a moderator password (12+ characters): ")
    if len(password) < 12:
        raise SystemExit("Use a password with at least 12 characters.")
    confirmation = getpass.getpass("Enter it again: ")
    if password != confirmation:
        raise SystemExit("The passwords did not match.")
    print("\nCopy this hash into ADMIN_PASSWORD_HASH in your local .env file:\n")
    print(hash_password(password))
    print("\nThis is a password hash, not the password. Keep the .env file private.")


if __name__ == "__main__":
    main()
