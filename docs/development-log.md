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
- Added permanent deletion for empty classes with a separate confirmation page. Classes with any student membership or discussion assignment remain protected and can be deactivated instead.
- Manual verification: open an empty class and delete it through the confirmation page; confirm it disappears from the teacher home page. Try the delete URL for a class with a membership or discussion assignment and confirm it redirects without deleting the class.
- Added confirmed permanent deletion for unassigned draft discussions. Assigned discussions and student response history remain protected; deleting an unused draft also removes its prompt revision history.
- Manual verification: delete an unassigned draft through the confirmation page and confirm it disappears. Try the delete URL for a scheduled/assigned discussion and confirm it is preserved.

## Milestone 4: Create and schedule discussions

- Teachers can save a prompt as a draft or schedule it for one or more of their active classes.
- Scheduling records the discussion date, visibility/submission times, late policy, and reply setting. The server validates class ownership and time ordering.
- An immutable initial prompt version is recorded when the discussion is created.
- The teacher home page lists discussions and assigned classes. Prompt editing, duplication, and student visibility/submission enforcement are still pending.
- Manual verification: create a draft and confirm it appears with Draft status. Then schedule a prompt for an active class and confirm it appears with the chosen class/date. Try opening before/after submission times once student discussion pages are implemented.

## Milestone 5: Student dashboard and initial response

- Students see only visible discussions for their active class memberships. Direct assignment URLs are scoped by the signed-in student's membership and class activity.
- Prompts are hidden until the server-side visibility time. Scheduled discussions default to midnight on their discussion date when no visibility time is supplied; submissions default to that visibility time unless a later opening time is set.
- Initial responses must contain non-whitespace text and are accepted only during the server-side submission window. Late policies are enforced, with the "mark late" option recorded on the post.
- The initial response and immutable version 1 are created in one database transaction. A unique constraint prevents multiple initial responses for one student and assignment.
- Classmate responses are withheld until the student's own initial post exists, even after a deadline. Displayed prompt and response text remains template-escaped.
- Manual verification: sign in as a student with an active class membership; confirm future prompts are absent and direct URLs return not found. Once visible/open, submit a response; confirm it appears and classmates' current responses become visible. Try an empty response, an early submission, and a closed deadline to confirm they are rejected. For late policies, test both allowed-late choices and the prevent option.

## Milestone 6: Edits, history, and replies

- Students can edit their own initial response or reply while the server considers the discussion open. Each edit adds a new immutable version and updates only the current post content/timestamp.
- Students can reply only after their own initial post exists, only to another student's initial response, and only when replies are enabled. Replies remain one level deep.
- The discussion page shows current replies and lets students edit their own. A student's own response/reply history is scoped by author and active class access; classmates' full histories are not exposed.
- Editing and replying use the server-side discussion window/status checks. Removed posts cannot be edited or retrieved from the student history page.
- Manual verification: submit an initial response, edit it twice, and confirm history retains all three versions. Reply to a classmate, edit the reply, and confirm version history. Check that replying before initial submission, replying to one's own post, editing another student's post, editing after closure, and replying when disabled are blocked.

## Milestone 7: Teacher review and moderation

- Teachers can review responses and replies for their own discussion assignments, including when the discussion is closed. The view shows roster participation, submission times, response lengths, late status, and edit status.
- Teachers can inspect every immutable post version. Student posts can be hidden and restored with a teacher note; content and history stay in the database.
- Added a CSV export with active roster members plus previously responding students, participation, length, submission time, late flag, reply count, and initial-response version count.
- Every teacher route checks that the signed-in teacher created the discussion and owns the assigned class.
- Manual verification: open a teacher assignment, inspect a student's history, hide and restore a response, and download the CSV. Attempt the same URLs with a teacher who does not own the assignment and confirm access is denied.

## Milestone 8: Reply email notifications

- After a reply is saved, the response owner receives an email naming the discussion and linking back to it. The email does not include the reply content.
- Email is queued with `transaction.on_commit`, so a failed mail delivery does not undo the saved reply. Delivery errors are logged.
- Local settings use Django's console mailer, so development notifications appear in the runserver terminal. Configure a real mailer only for a deployment that is intended to send email.
- Manual verification: post a reply and inspect the development server terminal for the email. Confirm its body includes the discussion name and link but not the reply text.

## Milestone 4 follow-up: Teacher discussion controls

- Teachers can edit prompts. Each edit adds a numbered, immutable `DiscussionVersion`; the student discussion page indicates when the prompt has been edited.
- Drafts can be edited and scheduled with class assignments from the draft editor. Teachers can duplicate discussions into a new draft or scheduled discussion.
- Teachers can activate scheduled discussions and close or reopen active discussions. Student visibility and submission windows still run through server-side checks.
- Teacher response view now shows prompt version history.
- Manual verification: edit a discussion twice and confirm all prompt versions remain; duplicate a prompt and confirm it is a separate discussion; schedule a draft; activate and close/reopen a scheduled discussion.

## Teacher dashboard follow-up

- Split teacher assignments into current/past, upcoming, and draft sections. Current/past is sorted newest first; upcoming is sorted soonest first.
- Assignment rows show response count, active class roster count, and total posts. Current/past, upcoming, and drafts are paginated in groups of ten.
- Manual verification: create assignments with dates before and after today; confirm section placement and sort order. Add more than ten records and use each section's paging links.

## Rich text formatting

- Prompts, responses, and replies now accept Markdown for links, URL-based images, lists, tables, emphasis, emojis, inline code, and fenced code blocks.
- Mistune renders Markdown with raw HTML escaped, then `nh3` sanitizes the generated HTML to an allowlist before templates render it.
- Added and applied a migration for the prompt field's Markdown help text.
- Uploaded image files and a visual rich-text editor are not included; users can reference image URLs in Markdown.
- Manual verification: render formatting examples and an unsafe HTML/script example; confirm formatting works and unsafe tags/URLs cannot execute.
