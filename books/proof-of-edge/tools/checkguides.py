"""Check that the session guides match the code and the code's output.

Two checks, run with the Python environment that has the workshop's libraries:

1. Outputs. Run each session's notebook and confirm that every line of every
   untagged code block in its guide (the blocks that show output) appears in
   the run.
2. Listings. Build a fresh project from the code listings in the guides alone,
   as a participant would, then run the tests and every notebook against it.

Usage, from the repository root:

    EDGAR_IDENTITY="Your Name you@example.com" python books/proof-of-edge/tools/checkguides.py

Add --outputs or --listings to run one check. Exit status is 1 if anything fails.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

BOOK = Path(__file__).resolve().parents[1]
LAB = BOOK / "lab"
CHAPTERS = BOOK / "chapters"
MODULE_REF = re.compile(r"`edgelab/(\w+)\.py`")
VERB = re.compile(r"\b(write|add|create|start)\b", re.I)


def sessions() -> list[tuple[Path, Path]]:
    """(guide, notebook) pairs for every session that has a notebook."""
    pairs = []
    only = os.environ.get("CHECK_SESSIONS")  # for example "06,07" to check two sessions
    for guide in sorted(CHAPTERS.glob("[0-9][0-9]-*.md")):
        nb = sorted((LAB / "notebooks").glob(f"s{guide.name[:2]}_*.py"))
        if only and guide.name[:2] not in only.split(","):
            continue
        if nb:
            pairs.append((guide, nb[0]))
    return pairs


def blocks(text: str) -> list[tuple[str, list[str], str]]:
    """(language tag, lines, the last prose line before it) for every fenced block."""
    out, inside, tag, body, last = [], False, "", [], ""
    for line in text.splitlines():
        if line.strip().startswith("```"):
            if not inside:
                inside, tag, body = True, line.strip()[3:], []
            else:
                out.append((tag, body, last))
                inside = False
            continue
        if inside:
            body.append(line)
        elif line.strip():
            last = line
    return out


def norm(line: str) -> str:
    return re.sub(r"\s+", " ", line).strip()


def run(notebook: Path, cwd: Path) -> tuple[int, str]:
    env = dict(os.environ, MPLBACKEND="Agg")
    p = subprocess.run([sys.executable, "-W", "ignore", str(notebook)], cwd=cwd,
                       capture_output=True, text=True, env=env)
    return p.returncode, p.stdout + p.stderr


def check_outputs() -> bool:
    ok = True
    for guide, nb in sessions():
        code, out = run(nb, LAB)
        seen = {norm(l) for l in out.splitlines()}
        lines = [l for tag, body, _ in blocks(guide.read_text()) if tag == "" for l in body if norm(l)]
        missing = [l for l in lines if norm(l) not in seen]
        status = "ok" if code == 0 and not missing else "FAIL"
        ok &= status == "ok"
        print(f"outputs  {guide.name}: {len(lines)} lines, {len(missing)} missing, exit {code}  {status}")
        for m in missing:
            print("    missing:", m)
    return ok


def check_listings() -> bool:
    with tempfile.TemporaryDirectory() as tmp:
        project = Path(tmp) / "my-edge"
        shutil.copytree(LAB, project, ignore=shutil.ignore_patterns("data", "__pycache__", "*.egg-info"))
        for f in (project / "edgelab").glob("*.py"):
            if f.name != "__init__.py":
                f.unlink()
        for guide in sorted(CHAPTERS.glob("[0-9][0-9]-*.md")):
            for tag, body, last in blocks(guide.read_text()):
                m = MODULE_REF.search(last)
                if tag == "python" and m and VERB.search(last):
                    with open(project / "edgelab" / f"{m.group(1)}.py", "a") as fh:
                        fh.write("\n".join(body) + "\n\n")
        env = dict(os.environ, PYTHONPATH=str(project), EDGELAB_CACHE=str(LAB / "data" / "cache"))
        t = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:warnings", "-p", "no:cacheprovider"],
                           cwd=project, capture_output=True, text=True, env=env)
        ok = t.returncode == 0
        print(f"listings pytest: {t.stdout.strip().splitlines()[-1] if t.stdout.strip() else t.stderr[-300:]}")
        for _, nb in sessions():
            p = subprocess.run([sys.executable, "-W", "ignore", str(project / "notebooks" / nb.name)],
                               cwd=project, capture_output=True, text=True,
                               env=dict(env, MPLBACKEND="Agg"))
            ok &= p.returncode == 0
            print(f"listings {nb.name}: {'ok' if p.returncode == 0 else 'FAIL'}")
            if p.returncode:
                print("   ", p.stderr.strip().splitlines()[-1])
        return ok


if __name__ == "__main__":
    which = set(sys.argv[1:]) or {"--outputs", "--listings"}
    good = True
    if "--outputs" in which:
        good &= check_outputs()
    if "--listings" in which:
        good &= check_listings()
    sys.exit(0 if good else 1)
