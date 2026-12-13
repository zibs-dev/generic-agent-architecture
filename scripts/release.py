"""Validate release intent and publish the exact commit tested by CI."""
import argparse
import json
import re
import subprocess
import sys

VERSION = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")
SHA = re.compile(r"[0-9a-f]{40}")


def git(*args):
    return subprocess.check_output(("git", *args), text=True).strip()


def committed_file(commit, path):
    entry = git("ls-tree", commit, "--", path)
    if not entry.startswith(("100644 blob ", "100755 blob ")):
        raise ValueError(f"{path} must be a regular file at {commit}.")
    return git("show", f"{commit}:{path}")


def version_at(commit):
    value = committed_file(commit, "VERSION")
    if not VERSION.fullmatch(value):
        raise ValueError(f"VERSION must be a stable MAJOR.MINOR.PATCH version: {value!r}")
    return value


def version_key(value):
    return tuple(map(int, value.split(".")))


def release_notes(version):
    changelog = committed_file("HEAD", "CHANGELOG.md")
    sections = re.split(r"^## ", changelog, flags=re.MULTILINE)[1:]
    headings = [section.partition("\n")[0] for section in sections]
    matching = [heading for heading in headings if heading.split(maxsplit=1)[:1] == [version]]
    if not headings or headings[0] != version or len(matching) != 1:
        raise ValueError("The first CHANGELOG.md release heading must match VERSION once.")
    notes = sections[0].partition("\n")[2].strip()
    if not re.search(r"^- \S", notes, re.MULTILINE):
        raise ValueError("Add release notes under the matching CHANGELOG.md heading.")
    return notes


def check(base):
    if not SHA.fullmatch(base):
        raise ValueError("Expected the GitHub event's full base commit SHA.")
    git("merge-base", "--is-ancestor", base, "HEAD")
    subprocess.run(
        ("git", "-c", "core.whitespace=blank-at-eol,blank-at-eof,space-before-tab",
         "diff", "--check", base, "HEAD"),
        stdout=sys.stderr, check=True,
    )
    previous, current = version_at(base), version_at("HEAD")
    if version_key(current) < version_key(previous):
        raise ValueError("VERSION must not decrease from the base version.")
    # Include tags from later commits so delayed CI runs cannot publish lower versions.
    stable_tags = [
        name for name in git("tag", "--list", "v*").splitlines()
        if VERSION.fullmatch(name[1:])
    ]
    if stable_tags:
        released_tag = max(stable_tags, key=lambda name: version_key(name[1:]))
        released = released_tag[1:]
        released_commit = git("rev-parse", f"refs/tags/{released_tag}^{{commit}}")
        if version_at(released_commit) != released:
            raise ValueError(f"Stable tag {released_tag} does not match VERSION at its commit.")
    else:
        released = previous
    if version_key(current) < version_key(released):
        raise ValueError("VERSION must not be less than the latest stable release.")
    if version_key(current) == version_key(released):
        tag = f"v{current}"
        if tag in stable_tags:
            tag_commit = git("rev-parse", f"refs/tags/{tag}^{{commit}}")
            if tag_commit == git("rev-parse", "HEAD"):
                return tag
        return ""
    tag = f"v{current}"
    if tag in stable_tags and git("rev-parse", f"refs/tags/{tag}^{{commit}}") != git("rev-parse", "HEAD"):
        raise ValueError(f"Stable tag {tag} already points to a different commit.")
    release_notes(current)
    return tag


def remote_tag_commit(ref):
    refs = {name: sha for sha, name in
            (line.split("\t") for line in git("ls-remote", "--tags", "origin", ref, f"{ref}^{{}}").splitlines())}
    return refs.get(f"{ref}^{{}}", refs.get(ref))


def published_release(tag, repo):
    result = subprocess.run(
        ("gh", "release", "view", tag, "--repo", repo,
         "--json", "tagName,isDraft,isPrerelease"),
        text=True, capture_output=True,
    )
    if result.returncode:
        return False
    release = json.loads(result.stdout)
    if release["tagName"] != tag or release["isDraft"] or release["isPrerelease"]:
        raise ValueError(f"Existing GitHub release for {tag} is not a published stable release.")
    return True


def publish(tag, repo):
    commit = git("rev-parse", "HEAD")
    current = version_at("HEAD")
    if tag != f"v{current}":
        raise ValueError("The requested tag does not match the tested VERSION.")
    notes = release_notes(current)
    ref = f"refs/tags/{tag}"
    remote_commit = remote_tag_commit(ref)
    if remote_commit is None:
        # Without force, Git rejects an update to an existing tag. A concurrent
        # run may create the ref first, so check the remote result either way.
        subprocess.run(("git", "push", "--no-follow-tags", "origin", f"{commit}:{ref}"))
        remote_commit = remote_tag_commit(ref)
    if remote_commit != commit:
        raise ValueError(f"Remote tag {tag} must point to the tested commit {commit}.")
    if published_release(tag, repo):
        print(f"{tag} is already published at {commit}.")
        return
    created = subprocess.run(
        ("gh", "release", "create", tag, "--repo", repo, "--verify-tag",
         "--title", tag, "--notes-file", "-"),
        input=notes, text=True,
    )
    if created.returncode and not published_release(tag, repo):
        created.check_returncode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    metadata = commands.add_parser("check")
    metadata.add_argument("base")
    publication = commands.add_parser("publish")
    publication.add_argument("tag")
    publication.add_argument("repo")
    args = parser.parse_args()
    try:
        if args.command == "check":
            print(check(args.base))
        else:
            publish(args.tag, args.repo)
    except (ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
