#!/usr/bin/env bash
# Tags the checked-out commit of main with its release version and prints the
# tag, or prints nothing where there is nothing to release.
#
#   default            v0.1.9 -> v0.1.10; numbers never roll over by themselves
#   `minor` label      v0.1.9 -> v0.2.0
#   `major` label      v0.1.9 -> v1.0.0
#
# The labels are read from every pull request merged since the last release, so
# one whose own run failed still counts in the next. Needs full history, tags,
# `gh`, and GITHUB_REPOSITORY.
set -euo pipefail

say() { echo "$*" >&2; }

# The first release tag on stdin, or nothing.
first_release() { sed -nE '/^v[0-9]+\.[0-9]+\.[0-9]+$/p' | sed -n 1p; }

# A re-run, or a commit tagged by hand, publishes the version it already has.
existing=$(git tag --points-at HEAD --sort=-v:refname | first_release)
if [[ -n $existing ]]; then
  say "Already tagged $existing"
  echo "$existing"
  exit 0
fi

last=$(git tag --list --sort=-v:refname | first_release)
last=${last:-v0.0.0}
range=HEAD
if [[ $last != v0.0.0 ]]; then
  # A slow run must not release an older commit over a newer one.
  if ! git merge-base --is-ancestor "$last" HEAD; then
    say "$last is not an ancestor of this commit: nothing to release"
    exit 0
  fi
  range="$last..HEAD"
  if git diff --quiet "$last" HEAD -- . ':(exclude)docs' ':(exclude,glob)**/*.md'; then
    say "Only documentation changed since $last: nothing to release"
    exit 0
  fi
fi

labels=""
for commit in $(git rev-list --first-parent "$range"); do
  labels+=$(gh api "repos/$GITHUB_REPOSITORY/commits/$commit/pulls" --jq '.[] | select(.merged_at) | .labels[].name')$'\n'
done

IFS=. read -r major minor patch <<<"${last#v}"
if grep -qx major <<<"$labels"; then
  tag="v$((major + 1)).0.0"
elif grep -qx minor <<<"$labels"; then
  tag="v$major.$((minor + 1)).0"
else
  tag="v$major.$minor.$((patch + 1))"
fi

# A merge commit's body is the pull request's title.
title=$(git log -1 --format=%b)
title=${title%%$'\n'*}
git tag -a "$tag" -m "$tag: ${title:-$(git log -1 --format=%s)}"
git push origin "refs/tags/$tag" >&2
say "Released $tag"
echo "$tag"
