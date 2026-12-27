import json
import sys
import tempfile
import unittest
from http.cookies import SimpleCookie
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException
from fastapi.routing import APIRoute
from starlette.requests import Request
from starlette.responses import Response

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from app import (
    SESSION_DURATION_SECONDS,
    TeacherLogin,
    app,
    create_teacher_session,
    get_teacher_from_session,
    hash_teacher_password,
    require_teacher,
    teacher_login,
    teacher_logout,
    teacher_status,
    verify_teacher_password,
)


class TeacherAuthenticationTests(unittest.TestCase):
    def test_password_hash_verifies_only_matching_password(self):
        salt = b"0123456789abcdef"
        teacher = {
            "salt": salt.hex(),
            "password_hash": hash_teacher_password("correct horse battery staple", salt),
        }

        self.assertTrue(verify_teacher_password("correct horse battery staple", teacher))
        self.assertFalse(verify_teacher_password("wrong password", teacher))

    def test_session_cookie_is_signed_and_expires(self):
        token = create_teacher_session("teacher@example.edu", now=100)
        payload, signature = token.rsplit(".", 1)
        tampered_signature = ("0" if signature[-1] != "0" else "1") + signature[1:]

        self.assertEqual(
            "teacher@example.edu",
            get_teacher_from_session(token, now=101),
        )
        self.assertIsNone(
            get_teacher_from_session(token, now=100 + SESSION_DURATION_SECONDS),
        )
        self.assertIsNone(
            get_teacher_from_session(
                f"{payload}.{tampered_signature}",
                now=101,
            ),
        )

    def test_teacher_dependency_rejects_missing_session(self):
        with self.assertRaises(HTTPException) as error:
            require_teacher(None)

        self.assertEqual(401, error.exception.status_code)

    def test_login_sets_http_only_session_and_logout_clears_it(self):
        salt = b"0123456789abcdef"
        teacher = {
            "username": "teacher@example.edu",
            "salt": salt.hex(),
            "password_hash": hash_teacher_password("correct horse battery staple", salt),
        }
        request = Request(
            {
                "type": "http",
                "asgi": {"version": "3.0", "spec_version": "2.3"},
                "http_version": "1.1",
                "method": "POST",
                "scheme": "https",
                "path": "/auth/login",
                "raw_path": b"/auth/login",
                "query_string": b"",
                "headers": [],
                "server": ("testserver", 443),
                "client": ("testclient", 12345),
            }
        )

        with tempfile.TemporaryDirectory() as directory:
            credentials_path = Path(directory) / "teachers.json"
            credentials_path.write_text(
                json.dumps({"teachers": [teacher]}),
                encoding="utf-8",
            )
            with patch("app.TEACHER_CREDENTIALS_PATH", credentials_path):
                login_response = Response()
                result = teacher_login(
                    TeacherLogin(
                        username="teacher@example.edu",
                        password="correct horse battery staple",
                    ),
                    request,
                    login_response,
                )

                self.assertEqual("teacher@example.edu", result["username"])
                cookie = SimpleCookie()
                cookie.load(login_response.headers["set-cookie"])
                session_cookie = cookie["teacher_session"]
                self.assertTrue(session_cookie["httponly"])
                self.assertTrue(session_cookie["secure"])
                self.assertEqual(
                    {"authenticated": True, "username": "teacher@example.edu"},
                    teacher_status(session_cookie.value),
                )

                logout_response = Response()
                teacher_logout(request, logout_response)
                self.assertIn("Max-Age=0", logout_response.headers["set-cookie"])

    def test_only_signup_and_unregister_routes_require_teacher(self):
        routes = {
            (route.path, method): route
            for route in app.routes
            if isinstance(route, APIRoute)
            for method in route.methods
        }

        for path, method in (
            ("/activities/{activity_name}/signup", "POST"),
            ("/activities/{activity_name}/unregister", "DELETE"),
        ):
            dependencies = routes[(path, method)].dependant.dependencies
            self.assertTrue(
                any(dependency.call is require_teacher for dependency in dependencies)
            )

        public_route = routes[("/activities", "GET")]
        self.assertFalse(
            any(
                dependency.call is require_teacher
                for dependency in public_route.dependant.dependencies
            )
        )


if __name__ == "__main__":
    unittest.main()
