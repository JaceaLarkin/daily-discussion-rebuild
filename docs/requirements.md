# Daily Discussion Rebuild

## 1. Authentication and Users

- The application must use **Microsoft login** for authentication.
- The application will support two primary roles:
  - **Teacher**
  - **Student**
- The application should store only the Microsoft account information necessary to operate the system, such as:
  - Microsoft user ID
  - Name
  - School email address
  - Application role
- Authentication, permissions, and class membership must be validated by the server rather than relying on information supplied by the browser.

---

## 2. Classes

Teachers must be able to create and manage classes.

Each class should include:

- Class name
- Teacher/owner
- Student roster
- Join code/link
- Active/inactive status

### Joining a Class

- Students can join a class using a teacher-provided link or code.
- A student must be logged in through Microsoft before joining.
- Teachers can:
  - View the class roster.
  - Remove students.
  - Generate a new join code/link.
  - Deactivate a class.

Deactivating a class should **not delete its discussions, responses, or other historical data**.

---

## 3. Creating Discussions

Teachers can create Daily Discussions containing:

- Rich text
- Images
- Links
- Emojis
- Lists
- Inline code/code blocks

A discussion may be assigned to **one or multiple classes**.

Teachers should also be able to **duplicate an existing discussion** to make reuse easier.

### Discussion Status

Discussions can have the following states:

- Draft
- Scheduled
- Active
- Closed

---

## 4. Discussion Scheduling

Each discussion has an assigned **discussion date**.

Teachers can optionally control:

- When the discussion becomes visible.
- When students may begin submitting.
- When submissions close.
- Whether late submissions are allowed.

Late submission options should include:

- Prevent late submissions.
- Allow late submissions.
- Allow late submissions but mark them as late.

This allows a teacher to schedule several discussions in advance without allowing students to complete them early.

For example:

> **Discussion Date:** September 15  
> **Visible:** September 15 at 7:00 AM  
> **Submissions:** September 15 from 7:00 AM–11:59 PM

All visibility and submission restrictions must be enforced using **server time**. Changing the clock on a student's device must not allow early access or late submission.

---

## 5. Teacher Dashboard

When a teacher logs in, the dashboard should provide easy access to:

### Current/Past Discussions

- Default view.
- Discussions displayed in descending date order.
- Results paginated/lazy-loaded so only necessary records are retrieved.

### Upcoming Discussions

- Displayed in ascending date order.
- Paginated/lazy-loaded.

### Drafts

- Displays discussions that have not yet been scheduled/published.

Each discussion should show basic information such as:

- Prompt/title
- Assigned class(es)
- Discussion date
- Number of students who responded
- Total number of posts/replies

For example:

> **AI Coding Assistants**  
> August 26  
> Programming 10A  
> **21 of 24 students responded**  
> 37 total posts

---

## 6. Viewing a Discussion as a Teacher

Teachers can expand/open a discussion to view student activity.

Each student's initial response should display:

- Student name
- Response
- Submission timestamp
- Response length
- Whether the response was edited
- Number of replies

Replies should appear underneath the original response.

Teachers should always be able to see all responses regardless of whether the discussion is currently open or closed.

---

## 7. Participation Report

Each discussion should provide a quick participation report showing:

- Students who responded.
- Students who did not respond.
- Response length.
- Submission timestamp.
- Whether the submission was late.
- Number of replies made by the student.
- Whether the student submitted/edited their response multiple times.

For example:

| Student | Responded | Length | Replies | Submitted |
|---|---|---:|---:|---|
| Jane Smith | Yes | 147 chars | 2 | 8:14 AM |
| John Doe | Yes | 82 chars | 0 | 8:31 AM |
| Sam Jones | No | — | — | — |

Teachers should also be able to **export participation data to CSV**.

---

## 8. Student Dashboard

When a student logs in, the application should prominently display discussions requiring their attention.

Possible sections include:

### Needs Your Response

Displays currently available discussions that the student has not completed.

### Completed

Displays discussions the student has already answered.

### Previous Discussions

Allows the student to view their previous participation where appropriate.

Students should only have access to discussions belonging to classes in which they are enrolled.

---

## 9. Initial Student Responses

Each student may submit an initial response to a discussion.

The server must verify that a response:

- Is not empty after whitespace is trimmed.
- Is submitted during an allowed submission period.
- Belongs to a discussion/class accessible by that student.

The application may later support an optional teacher-configurable minimum response length.

---

## 10. Editing Responses and Response History

Students may edit their responses while the discussion remains open.

**Every submitted version must be permanently preserved.**

For example, if a student submits:

> Hello

and later changes the response to a legitimate answer, the teacher must still be able to see that the original submission was "Hello."

Likewise, if inappropriate content is submitted and subsequently removed, the original content must remain available to the teacher.

Each version should maintain:

- Original content
- Timestamp
- Student
- Version number
- Whether it was the initial submission or an edit

The normal discussion view should display only the **current version**, along with an indication such as:

> Edited — View History

Teachers can view the complete response history.

Students should **not** be able to use editing to circumvent the rule preventing them from viewing classmates' responses before submitting their own work.

### Unlocking Classmate Responses

A student's first qualifying submission should determine whether responses are unlocked.

Editing that submission afterward does not change the original submission record.

The complete revision history must remain available to the teacher.

---

## 11. Viewing Other Student Responses

Before submitting their own response, students **cannot see responses from classmates**.

This restriction must be enforced by the server/API rather than simply hiding responses in the browser.

After the student makes a valid initial submission:

- Classmate responses become visible.
- The student may reply to classmates.

If a student never submits, classmate responses should remain hidden even after the submission deadline unless the teacher explicitly chooses otherwise.

---

## 12. Student Replies

After submitting their initial response, students can reply to classmates.

Replies should:

- Display the author's name.
- Display the timestamp.
- Appear underneath the response being discussed.
- Support editing while the discussion remains open.
- Maintain the same **complete version history** as initial responses.

Threads should generally be limited to:

**Initial Response → Replies**

Deeply nested reply chains are not necessary.

Teachers should have the option to disable student-to-student replies for an individual discussion.

---

## 13. Email Notifications

When another student replies to a student's response, the student should receive an email at their school Microsoft email address.

The notification should identify the discussion and contain a link back to it.

For example:

> A student replied to your response in **AI Coding Assistants**.
>
> View Discussion

The application does not need to include the complete response in the email.

---

## 14. Teacher Moderation

Teachers should be able to:

- Hide/remove inappropriate responses.
- Hide/remove replies.
- View removed content.
- View response/edit history.
- Lock a discussion.
- Disable additional replies.

Student content should generally use **soft deletion** rather than being permanently removed from the database.

This ensures that inappropriate content or other activity remains available to the teacher if it needs to be reviewed later.

---

## 15. Discussion Editing

Teachers can edit discussions.

Before student responses exist, discussions may be freely edited.

If a prompt is modified after students have begun responding:

- The modification should be recorded.
- The application should indicate that the prompt was edited.
- Previous prompt versions should be retained so the teacher can determine what students originally responded to.

---

## 16. Security and Data Integrity

The server must enforce all important application rules.

In particular:

- Students cannot access another class by changing an ID or URL.
- Students cannot retrieve classmates' responses before submitting their own.
- Students cannot access discussions before their scheduled visibility time.
- Submission deadlines must use server time.
- User/class/discussion permissions must be checked on every applicable request.
- Rich-text content must be sanitized to prevent malicious HTML/JavaScript.
- Posting endpoints should be protected against abuse/spam.
- Important content should use soft deletion/versioning when appropriate.

The browser interface should never be considered the security boundary.

---

## 17. Suggested Data Model

The application should distinguish between the **discussion content**, its **assignment to a class**, and student **posts**.

### Discussion

Represents the teacher-created prompt.

Typical data:

- ID
- Title
- Content
- Created by
- Created date
- Status

### Discussion Assignment

Connects a discussion to a class and controls scheduling.

Typical data:

- Discussion
- Class
- Discussion date
- Visible date/time
- Submission opening date/time
- Submission closing date/time
- Late submission policy
- Replies enabled/disabled

This allows the same discussion to be assigned to multiple classes without unnecessarily duplicating it.

### Post

Represents an initial student response or a reply.

Typical data:

- Assignment
- Student
- Parent post, if it is a reply
- Current content
- Created timestamp
- Edited timestamp
- Deleted/hidden status

### Post Version

Stores the immutable history of a post.

Typical data:

- Post
- Version number
- Content
- Created timestamp

**Post versions should never be overwritten when a student edits a response.**

---

## 18. Real-Time Updates — Stretch Goal

When a teacher or student is viewing an active discussion, new responses and replies should appear automatically without requiring a page refresh.

This could be implemented using technologies such as WebSockets or Socket.IO.

This is a **stretch goal** and should not complicate the initial version of the application.

---

## Initial Release Priorities

The first usable version should focus on:

1. Microsoft authentication and teacher/student roles.
2. Class creation and student enrollment.
3. Discussion creation and scheduling.
4. Assigning discussions to one or more classes.
5. Student responses.
6. Immutable response/edit history.
7. Preventing students from seeing responses before submitting.
8. Student replies.
9. Teacher response and participation views.
10. Email reply notifications.
11. Basic teacher moderation.
12. CSV participation export.

Real-time updates, advanced analytics, extensive searching/filtering, and other convenience features can be added after the core Daily Discussion workflow is working reliably.