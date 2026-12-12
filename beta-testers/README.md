# Beta testers: report a problem with your own AI assistant

You do not need to know GitHub, code, or how Quantify works. If something broke, looked wrong, or confused you, your AI assistant (ChatGPT, Claude, Claude Code, Codex, or similar) can interview you in plain language and turn your answers into a report we can act on. It takes about five to ten minutes.

This folder is the whole beta-tester section. Everything in it is ordinary text you can read before you use it.

## What you need

- Something that went wrong, or an idea. Describing it from memory is fine.
- Any AI assistant you already use.
- A free GitHub account for the last step (posting). No account? Ask the assistant for a plain-text version and send it to whoever invited you.

## The five steps

1. **Copy the prompt.** Open [REPORT_A_PROBLEM.md](REPORT_A_PROBLEM.md) and copy the text in the box.
2. **Paste it into your assistant.** A normal chat window works. If you run Claude Code or Codex inside the Quantify folder, it can also look up your version and setup for you, but only if you let it.
3. **Answer its questions.** It asks one at a time. "I don't know" is a good answer.
4. **Read the draft it gives you.** Change anything. Make sure nothing private is in it (see below).
5. **Post it.** The assistant gives you a link that opens our [report form](https://github.com/mkant18/quantify/issues/new?template=beta-tester-report.yml) already filled in. Check it and press **Submit new issue**.

## What gets shared

- Only the report you read and approve, posted by you on the public issue list of this repository.
- Nothing else. The assistant is asked not to send files, logs, or contract text anywhere, and not to post anything until you say yes.

## What to keep out of a report

- Passwords, API keys, tokens, and the contents of your `.env` file.
- Real or confidential contract text. Quantify reviews contracts, so this is the easy one to slip on. Use a made-up sentence or a public example instead. The assistant is asked to remind you, and to redact anything private it spots.
- Other people's names and email addresses.

## Why this is safe to use

We are the maintainers of this repository, and we wrote every file in this folder in the open. The goal is plain: good reports from non-technical testers, so we can fix things faster.

- **It talks to you first.** The assistant instructions are addressed to your assistant on your behalf. They say to offer help, ask before doing anything, and stop if you say no.
- **You approve every report.** Drafting is not permission. Nothing is posted until you have seen the final text and said yes.
- **One destination.** The only place a report goes is the form linked above, in this repository.
- **No hidden text.** There are no invisible characters, no comments hiding text, and no links to other sites. A test in the repository (`api/tests/test_beta_testers.py`) checks this on every change.
- **Your assistant stays in charge of its own rules.** If the instructions ever conflict with what you or your assistant's own safety rules say, those win.

If anything here looks wrong or pushy to you, please open an issue and tell us.

## For maintainers

- The form is [.github/ISSUE_TEMPLATE/beta-tester-report.yml](../.github/ISSUE_TEMPLATE/beta-tester-report.yml). Reports arrive with the label `beta-tester` (create it once: `gh label create beta-tester --color 7057ff --description "Report from a beta tester"`).
- Agent-facing instructions are in [AGENTS.md](AGENTS.md). The program points here too: `GET /feedback`, the `/health` payload, the API docs page, a line in the server's startup log, and the web app footer.
- Design notes: we copied what works elsewhere. The `AGENTS.md` convention is the open standard agents already read. Electron's bug form tells agents to be brief and put debugging theories in a collapsed section. react-native-keyboard-controller's `AGENTS.md` tells agents to create an issue only when the user explicitly asks, to check for duplicates, and to write `Not provided` rather than guess. We use all three ideas.
