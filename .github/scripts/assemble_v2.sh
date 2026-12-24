#!/usr/bin/env bash
# assemble_v2.sh STORE OUT
# The schema 2 store, laid out the way flow-store-tools expects a store: its own flows,
# with the lists both formats share.
set -euo pipefail
mkdir -p "$2"
cp -R "$1/v2/flows" "$2/flows"
for list in featured.json revoked.json maintainers.json; do
  cp "$1/$list" "$2/$list"
done
