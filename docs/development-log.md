# Development Log

## Milestone 0 and Milestone 1: Setup and data model

Completed:

- Created a Django project using Python 3.15 and Django 6.1.3.
- Copied the supplied requirements into `docs/requirements.md`.
- Added the architecture proposal, milestone plan, and project instructions.
- Added the custom user model with teacher/student roles and Microsoft identity ID.
- Added classes, memberships, discussions, class assignments, posts, discussion versions, and post versions.
- Registered the records in Django admin. Version records and student posts are read-only there.
- Generated the initial migration and applied it to the local SQLite database.

Testing:

- No tests were added or run in this milestone.
- Django generated and applied the migration successfully.

Remaining:

- Configure Microsoft Entra ID sign-in without handling users' Microsoft passwords.
- Implement the login callback and role checks before creating ordinary teacher/student accounts.
- Implement the transactional service that saves a post and its immutable version together.

## Milestone 2: Microsoft sign-in scaffold

- Added an MSAL authorization-code login and callback. The callback validates the response with MSAL, links users by Microsoft object ID, and creates new verified users with unusable local passwords.
- Added a simple home page with Microsoft sign-in and logout links.
- New users receive the student role; teacher roles must be granted by an authorized administrator.
- Added environment-based Entra configuration. A real app registration and its credentials are still required before sign-in can be used.
- Manual verification after configuration: visit `/`, click “Sign in with Microsoft,” complete the school sign-in in Microsoft's page, and confirm the home page shows the signed-in account. Then sign out and confirm it returns to the sign-in page.

## Milestone 3: Initial class workflow

- Added server-side role decorators for teacher-only and student-only pages.
- Teachers can create a class; ownership comes from the signed-in user, and the server generates the join code.
- Students can join active classes with a code. The server stores membership against the signed-in student and reactivates a prior inactive membership safely.
- The home page lists a teacher's own classes or a student's active memberships.
- Manual verification: sign in as a teacher, create a class, and note its code. Sign in as a student, use that code on “Join a class,” and confirm the class appears on the student home page. Try the teacher-only URL while signed in as a student and confirm access is denied.
- Added an owner-scoped class management page. Teachers can deactivate a class, rotate its code, and remove students by marking memberships inactive; records are preserved.
- Manual verification: open a class from the teacher home page, rotate its code and confirm the old code no longer joins, remove a student and confirm the roster updates, then deactivate the class and confirm it no longer accepts joins.

## Milestone 4: Create and schedule discussions

- Teachers can save a prompt as a draft or schedule it for one or more of their active classes.
- Scheduling records the discussion date, visibility/submission times, late policy, and reply setting. The server validates class ownership and time ordering.
- An immutable initial prompt version is recorded when the discussion is created.
- The teacher home page lists discussions and assigned classes. Prompt editing, duplication, and student visibility/submission enforcement are still pending.
- Manual verification: create a draft and confirm it appears with Draft status. Then schedule a prompt for an active class and confirm it appears with the chosen class/date. Try opening before/after submission times once student discussion pages are implemented.
