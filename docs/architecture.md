# Proposed Application Architecture

## Application shape

Use a single Django application with server-rendered pages and ordinary Django views/forms. This keeps the project understandable while Django supplies the model layer, sessions, admin, CSRF protection, and permission primitives. Add a separate API or real-time service only if a later requirement truly needs it.

Use SQLite during local development. It is included with Python and keeps the first milestone simple. Move to PostgreSQL only if the class deployment environment requires a shared hosted database.

## Authentication and roles

Users sign in through Microsoft Entra ID using the Microsoft identity platform and MSAL. The app stores the Microsoft user ID, display name, school email, and application role needed by the requirements; it never handles or stores Microsoft passwords.

The server maps the verified Microsoft identity to a local Django user record and role. Role assignment and changes must be controlled by the server or a teacher/admin workflow, not by a value submitted from the browser. Each view checks both authentication and the user's role and class membership.

## Core records

- **User**: Microsoft identity ID, name, school email, and role (teacher or student). Microsoft-created users receive an unusable local password; the app must never collect or store their Microsoft password.
- **Class**: name, teacher/owner, join-code state, and active/inactive state.
- **Membership**: class, student, join date, and active membership state.
- **Discussion**: title, rich-text prompt, creator, and draft/scheduled/active/closed state.
- **DiscussionVersion**: immutable title and prompt snapshots, numbered per discussion, so edits after responses exist can be reviewed.
- **DiscussionAssignment**: discussion, class, discussion date, visibility and submission windows, late policy, and whether replies are enabled. Keeping assignments separate lets one discussion be assigned to multiple classes.
- **Post**: assignment, author, optional parent post for a reply, current content, timestamps, and moderation state.
- **PostVersion**: post, version number, immutable content snapshot, timestamp, and whether it is the initial submission or an edit.

## Server-side rules that must hold

1. Check authentication, role, class membership, and ownership on every relevant request.
2. Compare visibility and submission windows with timezone-aware server time.
3. Return no classmate posts until a valid initial student submission exists for that assignment. Editing later must not change the original qualifying submission.
4. Save each edit as a new `PostVersion`; never overwrite history.
5. Validate non-empty content after trimming whitespace.
6. Sanitize rich text before displaying it. Store moderation removals as soft deletions so teachers can review history.

The initial response and each edit are saved with a corresponding `PostVersion` in one database transaction. Student views withhold classmates' responses until the student has submitted an initial response. Prompt and post content are rendered as escaped text; rich-text editing is not enabled yet.

## Build boundaries

The project now includes server-rendered teacher and student workflows. Markdown is rendered with Mistune's safe defaults and sanitized with `nh3` before display; raw user HTML is not trusted. Microsoft identity still requires a school Entra app registration and credentials. Email notifications use a console backend during local development. Real-time updates remain a stretch goal after the access rules are manually verified.
