"""API for the Mergington High School extracurricular activities app."""

import base64
import binascii
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import time
from typing import Optional

from fastapi import Cookie, Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

app = FastAPI(title="Mergington High School API",
              description="API for viewing and signing up for extracurricular activities")

current_dir = Path(__file__).parent
TEACHER_CREDENTIALS_PATH = current_dir / "teachers.json"
SESSION_COOKIE_NAME = "teacher_session"
SESSION_DURATION_SECONDS = 8 * 60 * 60
PASSWORD_HASH_ITERATIONS = 310_000
configured_session_secret = os.environ.get("SESSION_SECRET")
if configured_session_secret and len(configured_session_secret.encode("utf-8")) < 32:
    raise RuntimeError("SESSION_SECRET must be at least 32 bytes.")
SESSION_SECRET = configured_session_secret or secrets.token_urlsafe(32)
SESSION_SECRET_BYTES = SESSION_SECRET.encode("utf-8")

app.mount("/static", StaticFiles(directory=os.path.join(current_dir, "static")),
          name="static")

# In-memory activity database
activities = {
    "Chess Club": {
        "description": "Learn strategies and compete in chess tournaments",
        "schedule": "Fridays, 3:30 PM - 5:00 PM",
        "max_participants": 12,
        "participants": ["michael@mergington.edu", "daniel@mergington.edu"]
    },
    "Programming Class": {
        "description": "Learn programming fundamentals and build software projects",
        "schedule": "Tuesdays and Thursdays, 3:30 PM - 4:30 PM",
        "max_participants": 20,
        "participants": ["emma@mergington.edu", "sophia@mergington.edu"]
    },
    "Gym Class": {
        "description": "Physical education and sports activities",
        "schedule": "Mondays, Wednesdays, Fridays, 2:00 PM - 3:00 PM",
        "max_participants": 30,
        "participants": ["john@mergington.edu", "olivia@mergington.edu"]
    },
    "Soccer Team": {
        "description": "Join the school soccer team and compete in matches",
        "schedule": "Tuesdays and Thursdays, 4:00 PM - 5:30 PM",
        "max_participants": 22,
        "participants": ["liam@mergington.edu", "noah@mergington.edu"]
    },
    "Basketball Team": {
        "description": "Practice and play basketball with the school team",
        "schedule": "Wednesdays and Fridays, 3:30 PM - 5:00 PM",
        "max_participants": 15,
        "participants": ["ava@mergington.edu", "mia@mergington.edu"]
    },
    "Art Club": {
        "description": "Explore your creativity through painting and drawing",
        "schedule": "Thursdays, 3:30 PM - 5:00 PM",
        "max_participants": 15,
        "participants": ["amelia@mergington.edu", "harper@mergington.edu"]
    },
    "Drama Club": {
        "description": "Act, direct, and produce plays and performances",
        "schedule": "Mondays and Wednesdays, 4:00 PM - 5:30 PM",
        "max_participants": 20,
        "participants": ["ella@mergington.edu", "scarlett@mergington.edu"]
    },
    "Math Club": {
        "description": "Solve challenging problems and participate in math competitions",
        "schedule": "Tuesdays, 3:30 PM - 4:30 PM",
        "max_participants": 10,
        "participants": ["james@mergington.edu", "benjamin@mergington.edu"]
    },
    "Debate Team": {
        "description": "Develop public speaking and argumentation skills",
        "schedule": "Fridays, 4:00 PM - 5:30 PM",
        "max_participants": 12,
        "participants": ["charlotte@mergington.edu", "henry@mergington.edu"]
    }
}


@app.get("/")
def root():
    return RedirectResponse(url="/static/index.html")


@app.get("/activities")
def get_activities():
    return activities


class TeacherLogin(BaseModel):
    username: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=1, max_length=1024)


def hash_teacher_password(password: str, salt: bytes) -> str:
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PASSWORD_HASH_ITERATIONS,
    ).hex()


def verify_teacher_password(password: str, teacher: dict) -> bool:
    salt = bytes.fromhex(teacher["salt"])
    expected_hash = bytes.fromhex(teacher["password_hash"])
    if len(salt) < 16 or len(expected_hash) != hashlib.sha256().digest_size:
        return False
    actual_hash = bytes.fromhex(hash_teacher_password(password, salt))
    return hmac.compare_digest(actual_hash, expected_hash)


def load_teacher_credentials() -> list[dict[str, str]]:
    try:
        content = TEACHER_CREDENTIALS_PATH.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=503,
            detail="Teacher sign-in is not configured. Create src/teachers.json.",
        ) from exc

    try:
        config = json.loads(content)
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=503,
            detail="Teacher credentials are not valid JSON.",
        ) from exc

    teachers = config.get("teachers") if isinstance(config, dict) else None
    if not isinstance(teachers, list):
        raise HTTPException(
            status_code=503,
            detail="Teacher credentials must contain a teachers list.",
        )

    usernames = set()
    for teacher in teachers:
        if (
            not isinstance(teacher, dict)
            or not isinstance(teacher.get("username"), str)
            or not isinstance(teacher.get("salt"), str)
            or not isinstance(teacher.get("password_hash"), str)
        ):
            raise HTTPException(
                status_code=503,
                detail="A teacher credential entry is invalid.",
            )
        if teacher["username"] in usernames:
            raise HTTPException(
                status_code=503,
                detail="Teacher usernames must be unique.",
            )
        usernames.add(teacher["username"])
        try:
            salt = bytes.fromhex(teacher["salt"])
            password_hash = bytes.fromhex(teacher["password_hash"])
        except ValueError as exc:
            raise HTTPException(
                status_code=503,
                detail="A teacher credential entry is invalid.",
            ) from exc
        if len(salt) < 16 or len(password_hash) != hashlib.sha256().digest_size:
            raise HTTPException(
                status_code=503,
                detail="A teacher credential entry is invalid.",
            )

    return teachers


def create_teacher_session(username: str, now: Optional[int] = None) -> str:
    issued_at = int(time.time()) if now is None else now
    expires_at = issued_at + SESSION_DURATION_SECONDS
    payload = f"{username}\n{expires_at}".encode("utf-8")
    encoded_payload = base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")
    signature = hmac.new(
        SESSION_SECRET_BYTES,
        encoded_payload.encode("ascii"),
        hashlib.sha256,
    ).hexdigest()
    return f"{encoded_payload}.{signature}"


def get_teacher_from_session(
    session: Optional[str],
    now: Optional[int] = None,
) -> Optional[str]:
    if not session:
        return None

    try:
        encoded_payload, signature = session.rsplit(".", 1)
        expected_signature = hmac.new(
            SESSION_SECRET_BYTES,
            encoded_payload.encode("ascii"),
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(signature, expected_signature):
            return None

        padding = "=" * (-len(encoded_payload) % 4)
        payload = base64.urlsafe_b64decode(encoded_payload + padding).decode("utf-8")
        username, expires_at = payload.rsplit("\n", 1)
        expires = int(expires_at)
    except (ValueError, UnicodeDecodeError, binascii.Error):
        return None

    current_time = int(time.time()) if now is None else now
    if not username or expires <= current_time:
        return None
    return username


def require_teacher(
    teacher_session: Optional[str] = Cookie(default=None, alias=SESSION_COOKIE_NAME),
) -> str:
    username = get_teacher_from_session(teacher_session)
    if username is None:
        raise HTTPException(
            status_code=401,
            detail="Teacher sign-in is required to manage activity registrations.",
        )
    return username


@app.post("/auth/login")
def teacher_login(credentials: TeacherLogin, request: Request, response: Response):
    teachers = load_teacher_credentials()
    teacher = next(
        (item for item in teachers if item["username"] == credentials.username),
        None,
    )
    if teacher is None or not verify_teacher_password(credentials.password, teacher):
        raise HTTPException(status_code=401, detail="Invalid username or password.")

    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=create_teacher_session(teacher["username"]),
        max_age=SESSION_DURATION_SECONDS,
        httponly=True,
        secure=request.url.scheme == "https",
        samesite="lax",
        path="/",
    )
    return {"username": teacher["username"]}


@app.get("/auth/status")
def teacher_status(
    teacher_session: Optional[str] = Cookie(default=None, alias=SESSION_COOKIE_NAME),
):
    username = get_teacher_from_session(teacher_session)
    return {"authenticated": username is not None, "username": username}


@app.post("/auth/logout")
def teacher_logout(request: Request, response: Response):
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        httponly=True,
        secure=request.url.scheme == "https",
        samesite="lax",
        path="/",
    )
    return {"message": "Signed out"}


@app.post("/activities/{activity_name}/signup")
def signup_for_activity(
    activity_name: str,
    email: str,
    teacher: str = Depends(require_teacher),
):
    """Sign up a student for an activity"""
    # Validate activity exists
    if activity_name not in activities:
        raise HTTPException(status_code=404, detail="Activity not found")

    # Get the specific activity
    activity = activities[activity_name]

    # Validate student is not already signed up
    if email in activity["participants"]:
        raise HTTPException(
            status_code=400,
            detail="Student is already signed up"
        )

    # Add student
    activity["participants"].append(email)
    return {"message": f"Signed up {email} for {activity_name}"}


@app.delete("/activities/{activity_name}/unregister")
def unregister_from_activity(
    activity_name: str,
    email: str,
    teacher: str = Depends(require_teacher),
):
    """Unregister a student from an activity"""
    # Validate activity exists
    if activity_name not in activities:
        raise HTTPException(status_code=404, detail="Activity not found")

    # Get the specific activity
    activity = activities[activity_name]

    # Validate student is signed up
    if email not in activity["participants"]:
        raise HTTPException(
            status_code=400,
            detail="Student is not signed up for this activity"
        )

    # Remove student
    activity["participants"].remove(email)
    return {"message": f"Unregistered {email} from {activity_name}"}
