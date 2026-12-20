# Privacy Policy – Shorts Studio

Shorts Studio is a personal desktop tool. It runs only on its owner's own computer and is used by its owner only.
By using Shorts Studio you agree to this policy and to the [Terms of Use](TERMS.md).

## YouTube API Services

Shorts Studio uses **YouTube API Services**. By using it you are agreeing to be bound by the
[YouTube Terms of Service](https://www.youtube.com/t/terms). Google's handling of data is described in the
[Google Privacy Policy](https://policies.google.com/privacy) (http://www.google.com/policies/privacy).

**What it accesses through the YouTube API.** With the owner's permission (Google OAuth, scopes
`youtube.upload` and `youtube.force-ssl`), it:
- uploads the owner's own videos (`videos.insert`),
- reads comments on those videos (`commentThreads.list`) only to count "A" or "B" votes that decide which
  story episode is posted next,
- reads view, like and comment counts of those videos (`videos.list`) to show them in the local dashboard.

The same applies to Instagram and TikTok if the owner connects them.

## Where data is stored

The OAuth access token is stored in a local file (`tokens/youtube.json`). Vote counts and statistics are
stored in a local SQLite database. Comment texts are not stored: they are read, counted and discarded.
Nothing is sent to any server operated by the developer, nothing is sold or shared with third parties, and no
data is used for advertising. No cookies or tracking are used.

## Data retention and deletion

- Statistics are refreshed from the YouTube API at least every 30 days while the tool is in use.
- Data from the YouTube API that is not refreshed is deleted within 30 days.
- The owner can delete all stored data at any time by deleting the local `tokens/` folder and the
  database file (`studio.db`). Uninstalling the tool removes everything.

## Revoking access

Access can be revoked at any time on the Google security settings page
https://security.google.com/settings/security/permissions (Google account → Security → Third-party apps
with account access), and by deleting the local `tokens/` folder.

## Contact

Questions: open an issue at https://github.com/elhamjar/AgentGPT/issues

Last updated: 2026-12-20
