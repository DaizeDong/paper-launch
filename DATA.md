# Data

paper-launch keeps every launch in the PRIVATE companion repository `paper-launch-config`, found
through `fleet_guards.runtime` (the `PAPER_LAUNCH_CONFIG` variable, or the sibling clone). The public
repository never holds a launch file, and there is no fallback to it.

## Initialize

1. Create an empty PRIVATE repository named `paper-launch-config` and clone it next to this repository.
2. `python skills/paper-launch/scripts/config_cli.py init --config-dir <clone>`, then set the
   required settings with `config_cli.py set` (see [CONFIG.md](CONFIG.md)) and check with `doctor`.
3. For each paper, write `data/launches/<launch>/launch.json` (fields in SKILL.md, Inputs).

## Behavior

- **Reads degrade.** A missing companion or launch file stops the command with what to create; it
  never reads from the public repository.
- **Writes fail hard.** `copy.json`, `approval.json` and `log.jsonl` are written only through their
  layout addresses; a write that cannot reach the companion raises.
- **Exactly once.** `log.jsonl` is append-only. A platform logged as `posted` is never posted again
  for that launch; `unclear` means check the platform by hand before rerunning.
- **Local files** (banners, review page, Zhihu import files, the Chinese translation and blog, `audit.json`, the arXiv source zip and `after_arxiv.md`) live outside both repositories under
  the skill's local folder and are rebuilt by `review`.

## Retention

Keep `copy.json`, `approval.json` and `log.jsonl` for as long as the posts exist: they are the only
record of what was published where and with which text. Commit and push the companion after each
launch.

## Layout

<!-- generated:layout -->
Generated from `layout.json`. Code asks for an address; the tree decides the path.

- `config/`: owner-written settings, never written by the skill
  - `settings.json` `settings`: Owner-written settings overrides; absent keys take their schema defaults (validated by `config.schema.json` document `settings`).
- `data/`: everything else the skill keeps
  - `launches/{launch}/` `launches`: One folder per paper launch.
    - `launch.json` `launch-spec`: Paper source path, title, links, figures and target date the author writes for one launch (written by the owner).
    - `copy.json` `launch-copy`: Generated and de-AI'd copy per platform with the fidelity report; the reviewed text.
    - `approval.json` `launch-approval`: Per platform, the hash of the copy the author approved on the review page and when.
    - `log.jsonl` `launch-log`: Every post attempt with platform, status and the public URL it produced.
    - `approved/` `launch-approved`: Owner-approved texts used verbatim: the Chinese blog and per-platform copy files that launch.json names (written by the owner).
- local, `%LOCALAPPDATA%/skill-local/paper-launch-<id8>/`: losable caches, logs and scratch
  - `work/` `work`: Banners, review pages and browser screenshots; rebuilt from the launch files.

Skeleton: `.companion`, `.skill-config.json`, `README.md`, `.gitignore`.
<!-- /generated:layout -->
