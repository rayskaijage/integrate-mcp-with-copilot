# Mergington High School Activities API

A super simple FastAPI application that allows students to view and sign up for extracurricular activities.

## Features

- View all available extracurricular activities
- View current participants
- Sign up and unregister students (teachers only)
- Browse activities and participants without signing in

## Getting Started

1. Install the dependencies:

   ```
   pip install fastapi uvicorn
   ```

2. Create a teacher account. The password is stored as a salted PBKDF2 hash in
   `src/teachers.json`; the file is excluded from Git:

   ```
   python src/create_teacher.py
   ```

   Run the command again to add another teacher or change an existing
   teacher's password.

3. Set a stable session-signing secret before starting the app:

   ```
   export SESSION_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
   ```

   Keep this value private and reuse it when restarting the app. If it is not
   set, the app creates a temporary secret and existing teacher sessions will
   end when the process restarts.

4. Run the application from the `src` directory:

   ```
   cd src
   uvicorn app:app --reload
   ```

5. Open your browser and go to:
   - API documentation: http://localhost:8000/docs
   - Alternative documentation: http://localhost:8000/redoc

## API Endpoints

| Method | Endpoint                                                          | Description                                                  |
| ------ | ----------------------------------------------------------------- | ------------------------------------------------------------ |
| GET    | `/activities`                                                     | Public activity details and participant lists               |
| POST   | `/auth/login`                                                     | Sign in as a teacher and set a signed session cookie         |
| GET    | `/auth/status`                                                    | Check whether the current visitor is signed in as a teacher  |
| POST   | `/auth/logout`                                                    | Sign out and clear the session cookie                        |
| POST   | `/activities/{activity_name}/signup?email=student@mergington.edu` | Sign up a student (teacher session required)                 |
| DELETE | `/activities/{activity_name}/unregister?email=student@mergington.edu` | Unregister a student (teacher session required)           |

Teacher credentials are stored in a local JSON file with salted PBKDF2 password
hashes, not plaintext passwords. Do not commit `src/teachers.json`. Teacher
sessions use an HTTP-only, SameSite cookie; it is marked Secure when served over
HTTPS.

## Data Model

The application uses a simple data model with meaningful identifiers:

1. **Activities** - Uses activity name as identifier:

   - Description
   - Schedule
   - Maximum number of participants allowed
   - List of student emails who are signed up

2. **Students** - Uses email as identifier:
   - Name
   - Grade level

Activity and enrollment data is stored in memory, so it resets when the server
restarts. Teacher credentials are stored separately in `src/teachers.json`.

Run the focused tests with:

```
PYTHONPATH=src python -m unittest discover -s tests
```
