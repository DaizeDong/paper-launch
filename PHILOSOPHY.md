# paper-launch Design Philosophy

Launching one research paper on every channel its readers use in a single reviewed pass, with copy that keeps the paper's numbers, formulas and links exactly.

## What It Will Not Trade Away

Posting anything the author has not seen on the review page, and copy that changes a number, a formula or a link of the paper.

## Boundaries

It does not write the paper or rewrite whole sections; its only edit to the paper is a sentence-level polish the author reads as a diff and applies. It does not reply to comments, grow accounts, solve captchas or log in for the author. Platforms without a working adapter get a ready-to-paste draft instead.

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

### Polish Sees Only Unit Text, and the Author Applies It

A model asked to improve a paper also moves headings, merges lists, rewrites frozen sentences and drops a citation, and a whole-section rewrite makes every such change at once. The polish sends only one-paragraph units without their lead-ins, gates each unit in code, verifies the rebuilt structure byte for byte, and changes the source only when the author applies the diff. Rejected alternative: Section-by-section rewrites by a model, reviewed as whole sections, where a small loss hides in a large diff.

### One Ordered Release Check, Advisory Detectors Included

Checks that live in separate scripts get skipped one at a time, and a check run on a stale build passes for the wrong reason. The release check runs the paper's own build and checks in one order from `launch.json`, stops at the first hard failure, and an AI-style detector in it only reports. Rejected alternative: A detector that fails the release, which turns a style judge into a gate on owner text it cannot certify.

### Typeset Faults Are Fixed in the Layout Before the Words

Widows, a spilled abstract or a figure two pages after its citation are found only by reading the built pages, so the typeset step reads them from the PDF on every release. A fault is fixed with LaTeX controls first, then figure height, and only then a wording trim the author approves, because the text was settled before layout began. Rejected alternative: Trimming sentences until the page breaks fall right, which edits approved text for a layout reason.

### The arXiv Authors Field Holds Names Only

arXiv prints the Authors field literally, so an affiliation in brackets or a footnote number becomes part of every listing, citation and author search for that version, and only a new version can change it. Affiliations stay in the structured author list for the paper, README and copy; the arXiv field is derived from that list as plain names, the audit fails on anything else, and a replacement rewrites the field. Rejected alternative: Reusing the disclosure line with affiliations for arXiv, which is how a numbered affiliation list ended up in a published listing.
