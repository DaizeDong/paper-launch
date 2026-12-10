# paper-launch Design Philosophy

Launching one research paper on every channel its readers use in a single reviewed pass, with copy that keeps the paper's numbers, formulas and links exactly.

## What It Will Not Trade Away

Posting anything the author has not seen on the review page, and copy that changes a number, a formula or a link of the paper.

## Boundaries

It does not write or edit the paper, reply to comments, grow accounts, solve captchas or log in for the author. Platforms without a working adapter get a ready-to-paste draft instead.

## Principles

### Nothing Is Posted Before the Author Approves the Review Page

Every post is public and speaks in the author's name; a wrong number on six platforms cannot be recalled. Rejected alternative: Publishing each platform as soon as its copy is generated, which is faster but puts unread text in public.

### Every Rewrite Must Keep the Source's Numbers, Formulas and Links, Checked by Code

Style rewriting by a model drifts facts quietly: a percentage changes, a formula loses a backslash, a link is dropped. Rejected alternative: Trusting the rewriting model, or a second model as judge, to notice its own changes.

### Follow Each Platform's Own Form Instead of One Template

Platforms check and render differently: a subreddit may only accept its tag near the end of the title, a Zhihu import keeps formulas only from Markdown, the first post of a thread is the only one most readers see. Rejected alternative: One cross-posted text trimmed to length, which fails checks and buries the links.

### Links Go in the Main Post, Never Only at the End or in a Reply

Readers act on the first post they see; links in a later reply are rarely opened. Rejected alternative: A thread whose links wait in its last post.

### An Owner-Approved Text Is Used Verbatim, Never Regenerated

Once the author has approved a text, a new generation can only change what was already accepted, and the author would have to review it again. Approved texts are copied as they are and only checked. Rejected alternative: Regenerating every run for consistency, which silently replaces wording the author chose.

### No New arXiv Version Before a Clean Number Audit

Every arXiv version stays public forever, so a wrong count or a stale number in a replacement cannot be taken back. The audit fingerprints the files it checked, and the replacement refuses to start when any of them changed since. Rejected alternative: Rebuilding and uploading as soon as the text is edited, and auditing afterwards.
