"""Create or update a teacher account for the activities app."""

import getpass
import json
import secrets
from pathlib import Path

from fastapi import HTTPException

from app import hash_teacher_password, load_teacher_credentials


CREDENTIALS_PATH = Path(__file__).with_name("teachers.json")


def main():
    username = input("Teacher username: ").strip()
    if not username or len(username) > 254:
        raise SystemExit("Username must contain 1 to 254 characters.")

    password = getpass.getpass("Teacher password (at least 12 characters): ")
    if len(password) < 12:
        raise SystemExit("Password must be at least 12 characters.")
    if password != getpass.getpass("Confirm password: "):
        raise SystemExit("Passwords do not match.")

    if CREDENTIALS_PATH.exists():
        try:
            teachers = load_teacher_credentials()
        except HTTPException as exc:
            raise SystemExit(exc.detail) from exc
    else:
        teachers = []

    salt = secrets.token_bytes(16)
    teacher = {
        "username": username,
        "salt": salt.hex(),
        "password_hash": hash_teacher_password(password, salt),
    }

    matching_entries = [
        index
        for index, entry in enumerate(teachers)
        if isinstance(entry, dict) and entry.get("username") == username
    ]
    if len(matching_entries) > 1:
        raise SystemExit("src/teachers.json contains duplicate usernames.")
    if matching_entries:
        teachers[matching_entries[0]] = teacher
    else:
        teachers.append(teacher)

    CREDENTIALS_PATH.write_text(
        json.dumps({"teachers": teachers}, indent=2) + "\n",
        encoding="utf-8",
    )
    CREDENTIALS_PATH.chmod(0o600)
    print(f"Saved credentials for {username} in {CREDENTIALS_PATH}.")


if __name__ == "__main__":
    main()
