# Development Plan

## Milestone 0: Project setup and understanding

- Preserve the supplied requirements in `docs/requirements.md`.
- Set up the Django project, environment instructions, and project rules.
- Review and understand the architecture before adding features.

## Milestone 1: Data model and admin visibility

**Status: complete**

- Define users/roles, classes, memberships, discussions, assignments, posts, and immutable post versions.
- Register the useful models in Django admin for local development.
- Decide the custom user model before the first database migration.
- Generate the initial migration only after the custom user model is configured.
- Apply the initial migration to the local SQLite database.

## Milestone 2: Microsoft sign-in and role checks

**Status: implementation scaffold complete; requires Entra app registration to use**

- Configure Microsoft Entra ID sign-in with MSAL using environment variables for app configuration.
- Map verified identities to server-managed teacher/student roles.
- Deny protected views by default and verify role checks on the server.

Current scaffold: authorization-code sign-in, callback validation through MSAL, local session login/logout, and a safe student default role. Client ID, client secret, and tenant ID must be supplied through environment variables. Teacher and student routes use server-side role checks; local teacher workflows are available through a Django admin superuser session.

## Milestone 3: Classes and enrollment

**Status: core class and roster management implemented**

- Let teachers create, view, deactivate, and manage their own classes.
- Let signed-in students join with an active teacher-generated code/link.
- Enforce ownership and membership checks in every view.

## Milestone 4: Create and schedule discussions

**Status: core draft, schedule, edit, duplicate, activate, and close workflows implemented**

- Let teachers draft, duplicate, schedule, activate, edit, and close discussions.
- Assign a discussion to one or more classes.
- Enforce visibility and submission windows using server time.

## Milestone 5: Student dashboard and initial response

**Status: implemented**

- Show only discussions assigned to the student's active classes.
- Accept non-empty responses only during the allowed window.
- Save an immutable first version and unlock classmates' responses only after that valid initial submission.

## Milestone 6: Editing, history, and replies

**Status: student response/reply editing and author history implemented**

- Save edits as additional immutable versions.
- Allow replies only after the student qualifies and while replies are enabled.
- Preserve and display reply history.

## Milestone 7: Teacher review and moderation

**Status: review, histories, soft-delete moderation, and CSV export implemented**

- Show responses, timestamps, lengths, reply counts, and edit status to authorized teachers.
- Add soft-delete moderation and complete version-history views.
- Add CSV participation export.

## Milestone 8: Email notifications

**Status: reply notifications implemented; local development uses Django's console mailer**

- Notify a student when someone replies to their response.
- Include only the discussion identity and a link, not the full response content.

## Deferred stretch goal

- Add real-time updates only after the core permissions, scheduling, submissions, and history are reliable.
