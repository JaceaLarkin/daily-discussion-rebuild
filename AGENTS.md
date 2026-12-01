# Daily Discussion Development Instructions

Read `docs/requirements.md` before implementing features and inspect the existing code first.

- Implement one small feature at a time; do not generate the whole application in one pass.
- Prefer simple Python and Django patterns that a student developer can explain.
- Keep authentication and authorization on the server. Never trust browser-supplied roles, class IDs, or permissions.
- Use Microsoft sign-in; never ask for or store a user's Microsoft password.
- Preserve every submitted response version. Never overwrite an earlier version.
- Do not reveal classmates' responses until the server confirms the student has made a qualifying initial submission.
- Enforce scheduling with server time and timezone-aware datetimes.
- Sanitize user-authored rich text before rendering it.
- Use soft deletion for moderated student content where required.
- Keep secrets in environment variables and out of source control.
- Explain important implementation choices and how a student can manually verify a feature.
- If a significant product decision is not resolved by the requirements, identify it before implementing that behavior.
