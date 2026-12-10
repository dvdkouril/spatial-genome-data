#!/usr/bin/env bash
# Run the conversion notebooks of the merged datasets and upload their Arrow
# files to the data bucket, mirroring the repository:
#   datasets/<folder>/<name>.arrow and datasets/<folder>/manifest.json
# The manifest lists every structure with its URL; it is uploaded last, so it
# exists only for a completely converted folder.
#   convert-datasets.sh [folder ...]
# Without folders: every agent-made folder on main (hand-made ones are skipped)
# whose current notebook has not been converted yet; a failed one is retried
# after a week, or right away when its notebook changes. A folder whose Arrow
# files add up to more than $UPLOAD_LIMIT_GB (default 1 GB) is not uploaded and
# not retried until its notebook changes or it is named on the command line.
# Only a folder whose metadata.json states a license that allows redistribution
# (or the authors' permission) is run and uploaded; the others are recorded as
# not_allowed. The manifest repeats the paper, source and license (attribution).
# Writes $CONVERSIONS_DB. Data bucket: $DATA_R2_ENDPOINT, $DATA_R2_BUCKET,
# $DATA_R2_ACCESS_KEY_ID, $DATA_R2_SECRET_ACCESS_KEY, public at $DATA_PUBLIC_URL.
# Work files (the clone, downloads, outputs) go into the current directory.
set -uo pipefail

db=${CONVERSIONS_DB:?set CONVERSIONS_DB to the conversions database}
repo=${GITHUB_REPO:-dvdkouril/spatial-genome-data}
endpoint=${DATA_R2_ENDPOINT:?set DATA_R2_ENDPOINT}
bucket=${DATA_R2_BUCKET:?set DATA_R2_BUCKET}
public=${DATA_PUBLIC_URL:?set DATA_PUBLIC_URL, e.g. https://pub-....r2.dev}
: "${DATA_R2_ACCESS_KEY_ID:?set DATA_R2_ACCESS_KEY_ID}" "${DATA_R2_SECRET_ACCESS_KEY:?set DATA_R2_SECRET_ACCESS_KEY}"
per_folder=${FOLDER_TIMEOUT:-6h}
limit_gb=${UPLOAD_LIMIT_GB:-1}
max_bytes=$(awk -v gb="$limit_gb" 'BEGIN { printf "%.0f", gb * 1e9 }')
here=$(cd "$(dirname "$0")/.." && pwd)
work=$(pwd)

sqlite3 "$db" <"$here/conversion-schema.sql"
# A database from before the not_allowed status has the old CHECK, which SQLite
# can't change in place: the table is recreated once, with its rows.
if ! sqlite3 "$db" "SELECT sql FROM sqlite_master WHERE name = 'conversions'" | grep -q not_allowed; then
  { echo "BEGIN; ALTER TABLE conversions RENAME TO conversions_old;"
    cat "$here/conversion-schema.sql"
    echo "INSERT INTO conversions SELECT * FROM conversions_old; DROP TABLE conversions_old; COMMIT;"
  } | sqlite3 -bail "$db" || exit 1
  echo "Conversions table migrated (not_allowed status)."
fi

# The data bucket has its own token; the aws command gets it only here.
data_s3() {
  AWS_ACCESS_KEY_ID=$DATA_R2_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY=$DATA_R2_SECRET_ACCESS_KEY \
    AWS_DEFAULT_REGION=auto aws s3 "$@" --endpoint-url "$endpoint" --only-show-errors
}

# Time limit per folder; coreutils timeout is gtimeout on macOS.
limit=()
if command -v timeout >/dev/null; then limit=(timeout "$per_folder")
elif command -v gtimeout >/dev/null; then limit=(gtimeout "$per_folder")
else echo "No timeout command found; folders run without a time limit."
fi

# A fresh clone of main (public, so no token needed).
clone=$work/repo
rm -rf "$clone"
git clone --quiet --depth 1 "https://github.com/$repo.git" "$clone" || exit 1

record() { # folder hash status structures bytes note manifest-url
  local f=${1//\'/\'\'} note=${6//\'/\'\'} url=${7//\'/\'\'}
  sqlite3 "$db" "INSERT OR REPLACE INTO conversions
                   (folder, notebook, status, structures, bytes, converted_at, note, manifest_url)
                 VALUES ('$f', '$2', '$3', ${4:-NULL}, ${5:-NULL}, date('now'), '$note', nullif('$url', ''))"
}

# Redistributable: the license in metadata.json is on the allow-list, or the
# authors gave permission (recorded by hand as license_from).
allowed() { # metadata.json
  jq -e '.source | (.license // "" | test("^(CC0-1\\.0|CC-BY(-SA)?(-[0-9.]+)?|MIT|GPL-[23]\\.0-(only|or-later)|LicenseRef-NCBI-no-restrictions)$"))
                   or .license_from == "permission from authors"' "$1" >/dev/null 2>&1
}

# The folders to convert, with the git hash of their notebook.
queue=()
if [[ $# -gt 0 ]]; then
  candidates=("$@")
else
  # Agent-made folders end in 5 hex characters (<author>-<year>-<hash>);
  # the hand-made ones (stevens-2017, tan-2018, ...) don't follow the notebook conventions.
  candidates=()
  for d in "$clone"/datasets/*/; do
    f=$(basename "$d")
    [[ $f =~ -[0-9a-f]{5}$ ]] && candidates+=("$f")
  done
fi
for f in "${candidates[@]}"; do
  hash=$(git -C "$clone" rev-parse --verify --quiet "HEAD:datasets/$f/notebook.py") ||
    { echo "$f: no notebook.py on main, skipped."; continue; }
  # Checked first and on every run, so a converted folder that turns out not to
  # be allowed loses its "converted", and an allowed one is converted right away.
  meta=$clone/datasets/$f/metadata.json
  if ! allowed "$meta"; then
    reason=$(jq -r '.source // {} | "no redistributable license: \(.license // "none stated") (\(.license_from // "no source in metadata.json"))"' "$meta" 2>/dev/null) ||
      reason="no redistributable license: no metadata.json"
    record "$f" "$hash" not_allowed "" "" "$reason" ""
    echo "$f: not allowed, $reason"
    continue
  fi
  # Done: converted with this notebook, too large with it, or failed with it in
  # the last week (a download server can be down for a day; a broken notebook
  # isn't retried daily, and a too large one would only be too large again).
  if [[ $# -eq 0 && $(sqlite3 "$db" "SELECT count(*) FROM conversions
                                     WHERE folder = '${f//\'/\'\'}' AND notebook = '$hash'
                                       AND status != 'not_allowed'
                                       AND (status = 'converted' OR note LIKE 'too large%'
                                            OR converted_at > date('now', '-7 days'))") != 0 ]]; then
    continue
  fi
  queue+=("$f $hash")
done
echo "${#queue[@]} folders to convert."
# The not_allowed rows show up even when there is nothing to convert.
"$here/bin/publish.sh" "$db" || echo "Publishing failed; continuing."

n=0
for line in "${queue[@]}"; do
  n=$((n + 1))
  read -r folder hash <<<"$line"
  dir=$clone/datasets/$folder
  echo
  echo "=== [$n/${#queue[@]}] $folder (notebook $hash) ==="
  rm -rf "$dir/data" "$dir/out"
  start=$(date +%s)

  # The notebook is code from a pull request: it runs without any token.
  (cd "$dir" && ${limit[@]+"${limit[@]}"} \
    env -u DATA_R2_ACCESS_KEY_ID -u DATA_R2_SECRET_ACCESS_KEY \
        -u AWS_ACCESS_KEY_ID -u AWS_SECRET_ACCESS_KEY -u GITHUB_TOKEN -u LLM_API_KEY \
    uv run notebook.py </dev/null) 2>&1 | tee "$work/notebook.log"
  code=${PIPESTATUS[0]}
  took="$(( ($(date +%s) - start) / 60 )) min"

  files=()
  if [[ -d $dir/out ]]; then
    while IFS= read -r -d '' p; do files+=("${p#"$dir/out/"}"); done \
      < <(find "$dir/out" -type f -name '*.arrow' -print0 | sort -z)
  fi

  if [[ $code != 0 || ${#files[@]} == 0 ]]; then
    if [[ $code == 124 ]]; then reason="timed out after $per_folder"
    # The last line of a Python traceback is the error itself.
    elif [[ $code != 0 ]]; then reason="notebook failed (exit code $code): $(grep -v '^[[:space:]]*$' "$work/notebook.log" | tail -1 | cut -c1-300)"
    else reason="notebook wrote no .arrow files to out/"
    fi
    record "$folder" "$hash" failed "" "" "$reason" ""
    echo "Failed: $reason"
  else
    # Replace any earlier upload: its manifest goes first, so a half-finished
    # upload never has one; files the new notebook no longer writes are removed.
    prefix=datasets/$folder
    manifest=$work/manifest.json
    for p in "${files[@]}"; do
      printf '%s\t%s\n' "$p" "$(wc -c <"$dir/out/$p" | tr -d ' ')"
    done | jq -R -s --arg id "$folder" --arg notebook "$hash" --arg base "$public/$prefix" \
         --slurpfile meta "$dir/metadata.json" '
      split("\n") | map(select(. != "") | split("\t")) as $rows
      | {id: $id, paper: $meta[0].paper, source: $meta[0].source, notebook: $notebook, converted_at: (now | strftime("%Y-%m-%d")),
         structures: [$rows[] | {name: (.[0] | sub("\\.arrow$"; "")),
                                 url: ($base + "/" + (.[0] | split("/") | map(@uri) | join("/"))),
                                 bytes: (.[1] | tonumber)}]}' >"$manifest"
    count=${#files[@]}
    bytes=$(jq '[.structures[].bytes] | add' "$manifest")

    if ((bytes > max_bytes)); then
      reason="too large to upload: $count structures, $(awk -v b="$bytes" 'BEGIN { printf "%.1f", b / 1e9 }') GB (limit $limit_gb GB)"
      record "$folder" "$hash" failed "$count" "$bytes" "$reason" ""
      echo "Failed: $reason"
    elif data_s3 rm "s3://$bucket/$prefix/manifest.json" &&
      data_s3 sync "$dir/out" "s3://$bucket/$prefix" --delete \
        --exclude '*' --include '*.arrow' --content-type application/vnd.apache.arrow.file &&
      data_s3 cp "$manifest" "s3://$bucket/$prefix/manifest.json" --content-type application/json; then
      record "$folder" "$hash" converted "$count" "$bytes" "took $took" "$public/$prefix/manifest.json"
      echo "Converted: $count structures, $bytes bytes, took $took: $public/$prefix/manifest.json"
    else
      record "$folder" "$hash" failed "$count" "$bytes" "upload failed" ""
      echo "Failed: upload failed."
    fi
  fi

  # Downloads can be large; free the space before the next folder.
  rm -rf "$dir/data" "$dir/out"
  "$here/bin/publish.sh" "$db" || echo "Publishing failed; continuing."
done

echo
echo "Conversions so far:"
sqlite3 "$db" "SELECT '  ' || status || ': ' || count(*) FROM conversions GROUP BY status"
