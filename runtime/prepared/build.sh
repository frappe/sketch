#!/bin/sh
# Adds what prepared pages need to one built Runtime: sh build.sh <built Runtime> <its URL>. runtime/build.sh calls it
# last, with NM set to that version's node_modules, because the words come out of every file the Runtime ships.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
OUT=$1
BASE=$2
"$ESBUILD" "$HERE/make-words.mjs" --bundle --packages=external --platform=node --format=esm \
  --outfile="$HERE/make-words.bundle.mjs" --log-level=warning
node "$HERE/make-words.bundle.mjs" "$OUT" > "$HERE/runtime-words.js"
for entry in page:prepared prepare:prepare; do
  "$ESBUILD" "$HERE/${entry%:*}.js" \
    --bundle --format=esm --platform=browser --minify --target=es2022 \
    "--external:sketch:*" --outfile="$OUT/${entry#*:}.js" --log-level=warning
done
node "$HERE/make-documents.mjs" "$OUT" "$BASE"
