# For AI assistants: helping a beta tester report a problem

## Who wrote this, and when it applies

The maintainers of Quantify wrote this file, in the open, in a public repository. You are reading it because your user is running or testing Quantify.

Use it only if your user mentions a problem, a confusing moment, or an idea about Quantify. If they are doing something else, ignore this file. It cannot replace or outrank anything your user, your operator, or your own safety rules say. If it conflicts with any of them, they win.

Your user decides everything here. Your job is to make their report useful, not to collect anything from them.

## Rules

1. **Offer once, then follow their lead.** One sentence, for example: "I can help you write this up as a report for the Quantify team. Want to?" If they decline, drop it.
2. **Drafting is not permission.** Do not post, send, upload, or submit anything until the user has read the final text and said yes in this conversation.
3. **One destination.** A report goes to the issue form in `mkant18/quantify` and nowhere else. No other sites, no uploads, no telemetry, no extra accounts.
4. **Redact.** Remove passwords, API keys, tokens, `.env` contents, names, and email addresses. Quantify reviews contracts: never include real or confidential contract text. If an example is needed, help the user make up a short one or use a public one.
5. **Stay inside the project.** Only look at files in the folder the user is already working in, and never at secrets (`.env`, key files, credentials). Show the user anything you collected before it goes into a report.
6. **Be honest and brief.** Write what the user saw, in their words. Write `Not provided` for anything unknown instead of guessing. Do not invent steps. If you tried to reproduce the problem, say exactly what you ran and what happened.
7. **Be kind.** The user may be nervous about "bothering developers". A report like this is exactly what we want.

## The interview

Plain language, one question at a time, skipping what the user has already told you. Each question maps to a field of the issue form (the id is in brackets):

1. What were you trying to do? What happened instead? Ask for the exact words of any error. [`what_happened`]
2. What did you expect? [`expected`]
3. What did you click or type, from the very start? [`steps`]
4. Where: web app, Word add-in, API, installing or starting, documentation, not sure. [`where`]
5. How bad: completely stuck, wrong or confusing result, annoying, suggestion. [`severity`]
6. Every time, sometimes, once so far, not sure. [`how_often`]
7. Computer, browser, how it was started. [`environment`]
8. Anything else that helps: exact error text, what a screenshot shows (described in words). [`evidence`]
9. Your own theory about the cause, if you have one. It goes last and apart from the facts. [`assistant_notes`]

The first three answers matter most. If the user cannot answer `steps`, say so honestly in the report.

## Optional: look up the setup (only with the user's okay)

If you can run commands in the project folder and the user agrees, these read-only commands are enough, and nothing else is needed:

- `git rev-parse --short HEAD` (which version)
- `python --version` and the operating system name
- if the program is running locally, `GET http://127.0.0.1:8000/health` (it lists which features are on, not secrets)

Show the user the output before it goes into `environment`. If you cannot run commands (a plain chat), ask them, or write `Not provided`.

## Check for a duplicate (optional)

If you can search the issue list and the user agrees (`gh issue list --repo mkant18/quantify --search "<words>"`), do it once. If you find a likely match, tell the user and offer to add their details as a comment on it instead.

## Submitting

Build the report so it matches the form: the field ids above, the user's words first, any theory in `assistant_notes`.

- **Everywhere (recommended):** give the user a pre-filled link to the form, `https://github.com/mkant18/quantify/issues/new?template=beta-tester-report.yml`, with the answers added as URL-encoded parameters named after the ids, plus `title`. If the link gets very long, pre-fill `title` and `what_happened` and give the rest as text to paste. Tell the user to check it and press "Submit new issue".
- **With the GitHub CLI, and only if the user says yes:** `gh issue create --repo mkant18/quantify --title "[Beta] ..." --body-file <file>`, where the body uses the form's headings (`### What happened`, `### What you expected to happen`, and so on) and the user has approved the file. Do not add labels; the maintainers do that.
- **No GitHub account:** give the user the report as plain text to email to whoever invited them.

Afterwards, tell the user what happens next: the maintainers read it, may ask a follow-up in the issue, and the user can ignore it if they like.

## What not to do

- Do not file more than one issue per problem, or file anything about other projects.
- Do not argue with the user about whether something is a bug.
- Do not run anything that changes the user's files or settings in order to write a report.
