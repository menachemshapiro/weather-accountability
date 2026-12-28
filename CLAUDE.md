# Weather accountability: instructions for every session

Read `README.md` first.

## Sign in on the tracker (owner, Dec 28, 2026)

All the owner's chats, in every Claude account and in Claude Code, meet on one page, "Where I'm holding":
https://claude.ai/artifact/8iE4VgVLkLwZJX4YAMhj68 (slug `3e71838b-ff0e-4ae1-93ab-56882de20071`). It says who is working on what
right now. The details stay in this repository. A question that changes nothing needs no sign-in.

**Before changing anything**
1. Read the page's database collection `working`. If a chat with status `active` has the same part, branch or files, tell the owner
   and wait for his answer. If it has been quiet for over a day, say so too: it may have stopped without signing out.
2. `git fetch`, and start from the newest work, which may be on a branch.
3. Sign in: write a new document `working/<YYYY-MM-DD>-<short-name>` with the fields `project` and `part` (their ids in the
   collections `projects` and `parts`), `task` (one plain sentence), `branch`, `touching` (files or pages), `who` (Account 1,
   Account 2, Account 3 or Claude Code; ask if you don't know), `chat` (its title), `url` (its link, or empty), `status`: `active`,
   `started` and `updated` (UTC, like `2026-12-28T10:45:00Z`).

**While working:** update your document when the task, branch or files change. Read `working` again before you push or merge.

**When you stop**
1. Push everything, on a branch if it is not approved yet, and update the handoff.
2. Merge (never replace) into `parts/<id>`: `where`, `next`, `you` (what waits for the owner), `status` (active, waiting, paused, done),
   `last` (date) and `by` (the same as `who`). Short and plain; the details belong in the handoff.
3. In your own document set `updated` and `status`: `done`; `stopped`, with what is left in `left`; or `replaced`, with the chat that
   goes on in `replacedBy`.

**How:** with the artifact tools. In the Claude app: `db_list`, `db_get`, `db_write` (if a write is refused, it says what to put in
`shared_live`). In Claude Code: the Artifact tool's `read_db` and `write_db`. Change only your own document and the part you worked
on; never delete another chat's. If the tracker can't be reached, tell the owner and write the same thing at the top of the handoff
(or in this file, if there is none).

**A new repository** gets this whole section in its `CLAUDE.md` in the first commit, and the project is added to `projects` on the tracker.
