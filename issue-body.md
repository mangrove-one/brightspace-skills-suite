Four defects found in a read-through of the suite at `86e17d8`, each verified
against the source (one candidate finding was investigated and **retracted** —
noted at the bottom so it isn't re-raised).

Ordered by user-visible impact.

---

### 1. Every command in `brightspace-manage/SKILL.md` is cwd-relative, so they fail unless cwd happens to be the skill directory

`brightspace-manage/SKILL.md:16` establishes the path prefix used by every
command in the skill:

```bash
BC=../brightspace-course/scripts   # relative to this skill directory
```

`../` is resolved by the shell against the **current working directory**, not
against the skill directory. Nothing in the file instructs the agent to `cd`
into the skill directory first, and an agent's cwd is normally the user's
working directory. So `python3 $BC/bsapi.py whoami` — the documented first
step — resolves to `<user-cwd>/../brightspace-course/scripts/bsapi.py` and
fails with "No such file or directory". The same applies to every other verb
in the skill, plus the cross-skill call at line 47
(`python3 ../brightspace-grading/scripts/grading.py submissions ...`) and the
reference links at lines 12 and 57.

The contrast with `brightspace-grading` shows the intended pattern: `grading.py`
derives its path from `Path(__file__).resolve()`, so it is genuinely
cwd-independent. Verified — invoked by absolute path from an unrelated cwd, it
runs fine:

```
$ cd /tmp && python3 /tmp/tA/brightspace-grading/scripts/grading.py --help
usage: grading.py [-h] {folders,submissions,status,pull,feedback} ...
```

There is also an inconsistent cwd convention across the docs, which is probably
the root cause: `TECHNICAL.md` writes every command relative to the **repo
root** (`python3 brightspace-course/scripts/bscourse.py ...`), while
`brightspace-course/SKILL.md` and `brightspace-manage/SKILL.md` write theirs
relative to the **skill directory**. A reader (human or agent) moving between
the two silently picks up the wrong base.

**Suggested fix:** have `brightspace-manage/SKILL.md` resolve the engine
absolutely rather than relatively — e.g. instruct the agent to set
`BC="$(cd "$(dirname "$0")/../brightspace-course/scripts" && pwd)"`, or state
explicitly that all commands assume `cd` into the skill directory first, or
(most robust) ship a thin `brightspace-manage/scripts/bsm.py` that does the
`Path(__file__)` resolution the way `grading.py` already does. Also pick one
cwd convention and use it in all four docs.

---

### 2. `grading.py` dies with a raw traceback when `brightspace-course` isn't installed alongside

`brightspace-grading/scripts/grading.py:28-29`:

```python
sys.path.insert(0, str(_here.parent.parent / "brightspace-course/scripts"))
from bsapi import BS, LE, die  # noqa: E402
```

The path math is correct, and the dependency *is* declared in the skill's
frontmatter description ("Requires the brightspace-course skill installed
alongside"). But the import is unguarded, so when the sibling skill is absent
— a user who uploads only `brightspace-grading`, or renames the folder — the
failure surfaces as a stack trace with no indication of the cause or the fix.
Verified in a tree containing only `brightspace-grading`:

```
Traceback (most recent call last):
  File ".../brightspace-grading/scripts/grading.py", line 29, in <module>
    from bsapi import BS, LE, die  # noqa: E402
ModuleNotFoundError: No module named 'bsapi'
```

For a suite whose whole premise is that non-technical instructors never see a
command line, a bare `ModuleNotFoundError` is the wrong failure mode — and it's
the *first* thing that happens, before any friendlier guidance can run.

**Suggested fix:** wrap the import and exit with the actionable message:

```python
try:
    from bsapi import BS, LE, die
except ModuleNotFoundError:
    sys.exit(
        "brightspace-grading needs the brightspace-course skill installed "
        "alongside it (it provides the shared auth/API client).\n"
        f"Looked in: {_here.parent.parent / 'brightspace-course/scripts'}\n"
        "Install both skills into the same directory and retry."
    )
```

---

### 3. Stale Playwright login path in `brightspace-course/SKILL.md`

`brightspace-course/SKILL.md:59` points auth path 4 at:

```
approaches/playwright-skill/scripts/login.py
```

No `approaches/` directory exists in the repo. The script is at
`tools/login.py`, which is what `TECHNICAL.md:96`, `TECHNICAL.md:263`, and
`brightspace-publish/SKILL.md:36` all correctly say — so `brightspace-course`
is the lone outlier, and it happens to be the doc an agent is most likely to
be reading when it needs that path.

**Suggested fix:** one-line change to `tools/login.py`.

---

### 4. `qti.py` is duplicated byte-for-byte as `make_qti.py`

```
b9e09b048bc69342c7c944e98c1bffab  brightspace-course/scripts/qti.py
b9e09b048bc69342c7c944e98c1bffab  course-video-prep/scripts/make_qti.py
```

Identical content under two names. This looks deliberate rather than
accidental — `course-video-prep` imports nothing from its siblings, so
vendoring the QTI generator is what keeps that skill standalone (the same
choice `brightspace-publish` makes with its own `bs_session.py`). That's a
defensible design, so this isn't a request to de-duplicate.

The risk is silent divergence: a fix to QTI generation applied to one copy
leaves the other subtly wrong, and the two skills document the format in
separate places (`brightspace-course/references/quiz-format.md` vs
`course-video-prep/references/quiz-authoring.md`), so a mismatch wouldn't be
obvious from the docs either.

**Suggested fix:** a header comment in both files naming the other as a
vendored copy that must be kept in sync, and/or a CI check comparing hashes.

---

### Retracted: token-file permissions

Worth recording so it isn't raised again. Initial concern was that the cached
full-scope `*:*:*` JWT might land in a working directory with loose
permissions. It does not, and the handling is correct:

- `bsapi.py:40-41` — the cache is `~/.config/brightspace-skill/token-<host>.json`,
  outside any repo or working directory.
- `bsapi.py:117` — `TOKEN_CACHE.chmod(0o600)`; `bsapi.py:277` does the same for
  `storage_state.json`.
- `.gitignore` already covers `storage_state.json`, `token-*.json`, and
  `submissions-*/`.

No change needed.

---

### Also retracted: "sibling coupling breaks on Cowork"

An earlier reading suggested that because `TECHNICAL.md` tells Cowork users to
zip and upload each skill folder separately, `grading.py`'s
`_here.parent.parent / "brightspace-course/scripts"` would fail to resolve.
On inspection the path math is right — `_here` is already the `scripts/`
directory, so `.parent.parent` is the common parent — and it resolves wherever
the two skills sit side by side, independent of cwd. The real issue is only the
unguarded import in finding 2. Recorded so the correct version is on file.

---

*Findings verified against `86e17d8` by reading the source and reproducing
items 1, 2, and 4. No changes made to the repo.*
