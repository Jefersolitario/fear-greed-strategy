#!/usr/bin/env bash
# Index every committed version of one file in a blobless clone and fetch the blobs in one request.
# usage: a0_index_vintages.sh <repo_dir> <path_in_repo> <out_tsv>
set -euo pipefail
repo="$1"; path="$2"; out="$3"
: > "$out"
git -C "$repo" log --reverse --format='%H %cI' -- "$path" | while read -r h t; do
  oid=$(git -C "$repo" ls-tree "$h" -- "$path" | awk '{print $3}')
  [ -n "$oid" ] && printf '%s\t%s\t%s\n' "$h" "$t" "$oid" >> "$out"
done
cut -f3 "$out" | sort -u > "$out.oids"
git -C "$repo" -c fetch.negotiationAlgorithm=noop fetch origin --no-tags --no-write-fetch-head --recurse-submodules=no --filter=blob:none --stdin < "$out.oids" 2>&1 | tail -2
wc -l "$out" "$out.oids"
