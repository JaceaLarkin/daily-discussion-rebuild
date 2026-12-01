# Daily Discussion Rebuild

A Python web application for classroom daily discussions. This repository is being developed one small, reviewable feature at a time against the supplied requirements.

## Current status

- Requirements copied to `docs/requirements.md`.
- Initial architecture and implementation milestones are documented in `docs/`.
- Django project scaffold and first data-model migration are initialized; sign-in and application workflows are not implemented yet.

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
python manage.py runserver
```

Microsoft sign-in uses the authorization-code flow. It requires a Microsoft Entra app registration with the redirect URI `http://127.0.0.1:8000/auth/callback/`. Set `MICROSOFT_CLIENT_ID`, `MICROSOFT_CLIENT_SECRET`, and `MICROSOFT_TENANT_ID` in the environment before starting Django. Keep the secret out of source files. New Microsoft accounts start as students; an authorized teacher/admin must assign teacher roles in Django admin.

The initial migration creates the custom user model. Run `python manage.py migrate` before creating a local Django admin superuser. Normal teacher and student accounts will be created by verified Microsoft sign-in and will not use local passwords.

## Development approach

Read `docs/requirements.md`, `docs/architecture.md`, and `docs/development-plan.md` before implementing a feature. Build one feature at a time and preserve the server-side access rules and response-version history in the requirements.
