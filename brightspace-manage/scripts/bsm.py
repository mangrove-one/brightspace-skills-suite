#!/usr/bin/env python3
"""brightspace-manage entry point: one command for in-semester upkeep.

Why this exists
---------------
brightspace-manage owns no engine of its own — every verb is implemented in
the sibling brightspace-course skill (and a few read-only ones in
brightspace-grading). Documenting those as relative paths
(`../brightspace-course/scripts/...`) is fragile: `../` resolves against the
*current working directory*, not against the skill directory, so the commands
only work if the caller happens to have cd'd into this skill first.

This wrapper removes the guess. It locates its siblings from its OWN location
via Path(__file__).resolve(), the same way brightspace-grading/scripts/
grading.py does, so it can be invoked by absolute path from any cwd:

    python3 /path/to/brightspace-manage/scripts/bsm.py map --ou 644191 -v

All arguments after the verb are passed through untouched, so every flag
documented for the underlying scripts (--execute, --i-mean-production,
--hidden, -v, ...) behaves identically. Exit codes propagate.

Usage
-----
    bsm.py <verb> [args...]      run a verb (see --list)
    bsm.py --list                show every verb and where it routes
    bsm.py --where               print resolved skill paths (diagnostic)

Safety model is unchanged — this only resolves paths and delegates. Dry-run
is still the default in the underlying scripts; --execute and
--i-mean-production still mean exactly what they mean there.
"""

import os
import sys
from pathlib import Path

_here = Path(__file__).resolve().parent          # .../brightspace-manage/scripts
SKILL_DIR = _here.parent                          # .../brightspace-manage
SKILLS_ROOT = SKILL_DIR.parent                    # parent holding all skills

ENGINE = SKILLS_ROOT / "brightspace-course" / "scripts"
GRADING = SKILLS_ROOT / "brightspace-grading" / "scripts"

# verb -> (script path, owning skill folder name)
# No verb collides across the three scripts; keep it that way when extending.
ROUTES = {}
for _v in ("whoami", "courses", "token", "versions",
           "import-cookies", "save-token"):
    ROUTES[_v] = (ENGINE / "bsapi.py", "brightspace-course")
for _v in ("map", "setup", "syllabus", "upload", "page", "video",
           "assignment", "quiz-import", "quiz-publish", "rm-quiz",
           "announce", "validate", "apply", "module", "rm-module"):
    ROUTES[_v] = (ENGINE / "bscourse.py", "brightspace-course")
# Read-only grading verbs are fair game from the manage skill ("who has
# submitted?"). Grading WRITES deliberately stay in brightspace-grading, which
# carries the drafts-first review workflow and the instructor-approval gate.
for _v in ("folders", "submissions", "status"):
    ROUTES[_v] = (GRADING / "grading.py", "brightspace-grading")

GRADING_ONLY = {
    "pull": "downloads student submissions (FERPA-sensitive)",
    "feedback": "writes scores/feedback — needs the review-and-approve flow",
}


def _die(msg):
    sys.exit(f"ERROR: {msg}\n")


def _missing_skill(skill, script):
    _die(
        f"brightspace-manage needs the {skill} skill installed alongside it.\n"
        f"\n  looked for: {script}\n"
        f"  not found there.\n"
        f"\nFix: install the skills into the same parent directory, so the\n"
        f"layout is\n"
        f"    <skills>/brightspace-course/scripts/     (the shared engine)\n"
        f"    <skills>/brightspace-grading/scripts/    (grading verbs)\n"
        f"    <skills>/brightspace-manage/scripts/     (this skill)\n"
        f"and do not rename any of the folders.\n"
        f"\nCurrently resolved <skills> as: {SKILLS_ROOT}"
    )


def _list_verbs():
    print("brightspace-manage verbs (all args after the verb pass through):\n")
    groups = [
        ("session / discovery", ENGINE / "bsapi.py"),
        ("course content + announcements", ENGINE / "bscourse.py"),
        ("submission checks (read-only)", GRADING / "grading.py"),
    ]
    for label, script in groups:
        verbs = sorted(v for v, (s, _) in ROUTES.items() if s == script)
        status = "" if script.exists() else "   [MISSING — skill not installed]"
        print(f"  {label}{status}")
        print(f"    -> {script}")
        print(f"    {' '.join(verbs)}\n")
    print("  handled by the brightspace-grading skill directly:")
    for v, why in GRADING_ONLY.items():
        print(f"    {v:10s} {why}")
    print()


def main():
    argv = sys.argv[1:]
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        print()
        _list_verbs()
        return 0
    if argv[0] == "--list":
        _list_verbs()
        return 0
    if argv[0] == "--where":
        print(f"manage skill : {SKILL_DIR}")
        print(f"skills root  : {SKILLS_ROOT}")
        for label, p in (("engine", ENGINE), ("grading", GRADING)):
            print(f"{label:13s}: {p}  "
                  f"{'ok' if p.exists() else 'MISSING'}")
        return 0

    verb = argv[0]
    if verb in GRADING_ONLY:
        _die(
            f"'{verb}' is not a brightspace-manage verb — {GRADING_ONLY[verb]}.\n"
            f"Use the brightspace-grading skill for it:\n"
            f"  python3 {GRADING / 'grading.py'} {verb} ..."
        )
    if verb not in ROUTES:
        _die(f"unknown verb '{verb}'. Run with --list to see the verbs.")

    script, skill = ROUTES[verb]
    if not script.exists():
        _missing_skill(skill, script)

    cmd = [sys.executable, str(script), *argv]
    try:
        os.execv(sys.executable, cmd)
    except OSError as e:                      # pragma: no cover - exec rarely fails
        _die(f"could not run {script}: {e}")


if __name__ == "__main__":
    sys.exit(main())
