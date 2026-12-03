# Daily Discussion Rebuild

A Python web application for classroom daily discussions. This repository is being developed one small, reviewable feature at a time against the supplied requirements.

## Current status

- Microsoft sign-in scaffold and server-side role checks are implemented. A school Entra app registration is still required to use Microsoft sign-in.
- Teachers can create/manage classes; draft, schedule, edit, duplicate, activate, and close discussions; review/moderate posts; inspect histories; and export participation.
- Students can join classes, submit/edit a response, view classmates' posts after submitting, reply, and inspect their own response history.
- Prompts and responses support safe Markdown formatting, including links, URL-based images, lists, tables, and code blocks.
- Markdown raw HTML is escaped and rendered HTML is sanitized before display. Uploaded image files and a visual editor are not implemented.
- Reply notifications use Django's console mailer locally, so messages appear in the runserver terminal rather than being sent to inboxes.
- The current development status and manual verification steps are in `docs/development-plan.md` and `docs/development-log.md`.

## Planned technology

- Python 3.15
- Django 6.1.3
- SQLite for local development
- Microsoft Entra ID sign-in using the Microsoft identity platform and MSAL

## Local setup

Create and activate a virtual environment, install the pinned requirements, and start the development server:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

The `createsuperuser` account is a local development teacher account for Django admin. It uses the email and password entered in the terminal. The password is not your Microsoft password. Sign in at `http://localhost:8000/admin/`, then open `http://localhost:8000/` in the same browser to use teacher pages.

Microsoft sign-in uses the authorization-code flow. It requires a Microsoft Entra app registration with the redirect URI `http://localhost:8000/auth/callback/`. Copy `.env.example` to `.env`, then set `MICROSOFT_CLIENT_ID`, `MICROSOFT_CLIENT_SECRET`, and `MICROSOFT_TENANT_ID` from the app registration. Keep `.env` private; it is excluded from source control. New Microsoft accounts start as students; an authorized teacher/admin must assign teacher roles in Django admin.

Normal teacher and student accounts are created through verified Microsoft sign-in and do not use local passwords. Without Entra app credentials, student sign-in and student workflow verification are unavailable.

## Development approach

Read `docs/requirements.md`, `docs/architecture.md`, and `docs/development-plan.md` before implementing a feature. Build one feature at a time and preserve the server-side access rules and response-version history in the requirements.
