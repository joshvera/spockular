#!/usr/bin/env bash
# Build the Spock arm's read-only reference directory.
# usage: build_spock_ref.sh SPOCK_CHECKOUT SPOCK_BIN OUT
# The trials used joshvera/spock test-generation ce67439e9a3a81f7e4326c0ec773253829f7780a.
set -euo pipefail
src=$1; bin=$2; out=$3
mkdir -p "$out/specs"
"$bin" skill > "$out/SKILL.md"
cp "$src/docs/rfds/RFD0001-spock-language.md" "$out/"
cp "$src"/specs/*.spock "$out/specs/"
# Drop anything about the system under test (Raft). Paxos-family specs stay.
{ grep -l -i -E "raft|requestvote" "$out"/specs/*.spock || true; } | xargs -r rm --
ls "$out/specs" | wc -l
