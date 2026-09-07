---
name: brightspace-manage
description: Day-to-day management of a running Brightspace (D2L) course - post announcements, publish this week's notes/slides/videos, adjust due dates and availability, check who has submitted, view the roster, audit course structure, and keep content current through the semester. Use whenever the user wants to "tell the class", "post this week's materials", "move the deadline", "who hasn't submitted", "what's in my course", or any in-semester course upkeep on brightspace.vanderbilt.edu / D2L. For building a NEW course or authoring quizzes/rubrics/pages use brightspace-course (design); for grading submissions use brightspace-grading. Writes are dry-run by default.
---

# Brightspace Course Management (in-semester)

The running-course companion to `brightspace-course` (design/creation)
and `brightspace-grading` (assessment). This skill owns no engine of its
own — every verb is implemented in those sibling skills (shared auth via
`bsapi.py`; same `BRIGHTSPACE_HOST`, dry-run, and production-flag rules;
capability limits in `brightspace-course/references/capability-map.md`).

**Run everything through `scripts/bsm.py` in this skill directory, using
its absolute path.** `bsm.py` finds the sibling skills from its own
location and passes all arguments through unchanged, so it works from any
working directory. Do **not** write `../brightspace-course/scripts/...` —
`../` resolves against the current working directory, not this skill
directory, so those paths break unless you have cd'd here first.

```bash
BSM="<absolute path to this skill dir>/scripts/bsm.py"

python3 "$BSM" --where          # confirm the sibling skills are found
python3 "$BSM" --list           # every verb, and where it routes
python3 "$BSM" whoami           # session check
python3 "$BSM" courses          # find the ou
```

If `--where` reports a sibling as MISSING, the skills are not installed
into a common parent directory — fix that before anything else; every
verb depends on it.

## Everyday verbs

All examples below assume `$BSM` is set as above. Flags pass straight
through to the underlying script, so `--execute`,
`--i-mean-production`, `--hidden`, and `-v` mean exactly what they mean
there.

**What's in the course / audit:**
`python3 "$BSM" map --ou N -v`
Full module tree + quizzes, assignments (with due dates), announcements.

**Post this week's materials:**
`upload` (files/slides/notes), `page` (HTML pages — follow the CCC kit
via the design skill for new page types), `video` (+ `--captions`).
Modules are matched by exact title — check `map` first.

**Announcements:** `announce --ou N --title ... --html-file ...`
(`--start` schedules, `--draft` holds, `--pin` pins).
⚠ Current tenant bug: the news-create API 500s (probed 2026-08-16) — the
verb fails with guidance; fall back to posting via the UI or
Claude-in-Chrome, and re-try the verb after the next LMS monthly update.

**New assignment mid-semester:** `assignment --ou N --title ... --due ...
--out-of ... [--hidden]` (UTC dates — 11:59 p.m. Central = 04:59Z next
day in CDT, 05:59Z in CST).

**Who's in the class:** `bsapi.py` + classlist routes
(`/d2l/api/le/{v}/{ou}/classlist/`) — extend on demand.

**Who has submitted:** `python3 "$BSM" submissions --ou N --folder F`
(also `folders`, `status`). These are read-only and routed to the
grading skill for you. The *write* side of grading — `pull` and
`feedback` — deliberately stays in `brightspace-grading`, which carries
the drafts-first review workflow and the instructor-approval gate;
`bsm.py` refuses those verbs and points you there.

## Changing existing items (due dates, visibility, renames)

There are no update verbs yet — and Brightspace **PUT deletes omitted
fields**, so never hand-craft a partial PUT. The safe pattern (extend
`bscourse.py` with it when first needed):
1. GET the full object (folder, topic, module, quiz shell).
2. Change only the intended field on the full body (convert RichText →
   RichTextInput fields, strip read-only fields — see
   `brightspace-course/references/api-quickref.md`).
3. PUT the whole object; GET again; compare the changed field.

Quiz setting changes: the design skill's `quiz-publish` transform shows
the exact GET→PUT conversion — reuse it.

## Visibility rules (in a live course)

- Course activation (`IsActive`) is never changed as a side effect.
- New content into a live course: create `--hidden` (or into a hidden
  module), let the instructor flip visibility in the UI or ask
  explicitly for it visible.
- Anything student-visible (announcement, unhiding, due-date change on a
  live assignment) → confirm with the instructor first, then verify by
  read-back and report what students now see.
