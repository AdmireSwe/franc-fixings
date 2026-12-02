"""Publish each measured observation as an explicitly retrospective Git record."""

import argparse
import json
import os
import subprocess
import sys
from datetime import date, datetime, timezone
from pathlib import Path


OWNER_ID = "36468335"
PROJECTS = {
    "AdmireSwe/franc-fixings": "EUR/CHF",
    "AdmireSwe/basel-weather-ledger": "Basel weather",
}
FIRST = date(2018, 2, 14)
LAST = date(2026, 12, 1)


def git(root, *args, extra_env=None):
    env = os.environ.copy()
    env.update(extra_env or {})
    return subprocess.check_output(
        ["git", "-C", str(root), *args], env=env, text=True, encoding="utf-8"
    )


def pending_records(root):
    records = json.loads((root / "data/archive.json").read_text(encoding="utf-8"))
    if not isinstance(records, list) or not records:
        raise ValueError("archive.json must contain a nonempty array")
    if git(root, "status", "--porcelain", "--untracked-files=normal").strip():
        raise ValueError("Run from a clean checkout")

    previous = None
    expected_paths = set()
    pending = []
    for record in records:
        stamp = record.get("date") if isinstance(record, dict) else None
        if not isinstance(stamp, str):
            raise ValueError("Every observation needs a date string")
        observed = date.fromisoformat(stamp)
        if observed.isoformat() != stamp or not FIRST <= observed <= LAST:
            raise ValueError(f"Invalid observation date: {stamp}")
        if previous is not None and observed <= previous:
            raise ValueError(f"Dates must be unique and chronological: {stamp}")
        previous = observed
        relative = f"observations/{stamp[:4]}/{stamp}.json"
        path = root / relative
        if any(p.is_symlink() for p in (path.parent.parent, path.parent, path)):
            raise ValueError(f"Symbolic link in archive path: {relative}")
        content = (json.dumps(record, ensure_ascii=False, sort_keys=True, indent=2,
                              allow_nan=False) + "\n").encode("utf-8")
        if path.exists():
            if not path.is_file() or path.read_bytes() != content:
                raise ValueError(f"Previously archived observation differs: {relative}")
        else:
            pending.append((stamp, relative, content))
        expected_paths.add(relative)

    tracked = set(git(root, "ls-files", "--", "observations").splitlines())
    if tracked - expected_paths:
        raise ValueError("The manifest omits previously archived files")
    # A removed historical observation needs explicit review before any re-import.
    historical = set(git(root, "log", "HEAD", "--format=", "--name-only",
                         "--diff-filter=A", "--", "observations").split())
    if historical - tracked:
        raise ValueError("An observation was removed from the branch after being archived")
    if expected_paths - tracked != {path for _, path, _ in pending}:
        raise ValueError("An existing observation file is outside the Git index")
    return pending


def commit_records(root, pending, label):
    for stamp, relative, content in pending:
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as target:
            target.write(content)
        git(root, "add", "--", relative)
        env = {
            "GIT_AUTHOR_NAME": "AdmireSwe",
            "GIT_AUTHOR_EMAIL": f"{OWNER_ID}+AdmireSwe@users.noreply.github.com",
            "GIT_AUTHOR_DATE": f"{stamp}T12:00:00+00:00",
            "GIT_COMMITTER_NAME": "github-actions[bot]",
            "GIT_COMMITTER_EMAIL": "41898282+github-actions[bot]@users.noreply.github.com",
            "GIT_COMMITTER_DATE": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        git(root, "-c", "commit.gpgSign=false", "commit", "--quiet",
            "-m", f"Archive {label} observation for {stamp}",
            "-m", f"Retrospective data import. The author date identifies the measurement. "
                  f"The committer date identifies the actual import.\n\nObservation-Date: {stamp}",
            "--", relative, extra_env=env)


def verified_destination(root):
    slug = os.environ.get("GITHUB_REPOSITORY")
    branch = os.environ.get("ARCHIVE_DEFAULT_BRANCH")
    if (slug not in PROJECTS or os.environ.get("GITHUB_REPOSITORY_OWNER_ID") != OWNER_ID
            or os.environ.get("GITHUB_ACTIONS") != "true" or not branch
            or os.environ.get("GITHUB_REF") != f"refs/heads/{branch}"):
        raise ValueError("Publication runs only in the listed repositories on their default branch")
    url = git(root, "remote", "get-url", "--push", "origin").strip()
    if url.removesuffix(".git") != f"https://github.com/{slug}":
        raise ValueError("The origin push URL does not match the repository")
    if git(root, "branch", "--show-current").strip() != branch:
        raise ValueError("The checked-out branch must be the default branch")
    return PROJECTS[slug], f"HEAD:refs/heads/{branch}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", action="store_true", help="Commit and push from GitHub Actions")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    destination = verified_destination(root) if args.publish else None
    pending = pending_records(root)
    if destination and pending:
        label, refspec = destination
        commit_records(root, pending, label)
        git(root, "push", "origin", refspec)
        print(f"Published {len(pending)} retrospective observation commits.")
    else:
        print(f"{len(pending)} observations pending.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
