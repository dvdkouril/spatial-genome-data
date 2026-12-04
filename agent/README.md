# Agentic pipeline for spatial genome datasets discovery

- `search` agent: queries PMC to find papers, varies the keywords, and judges
  each paper as *relevant* / maybe / irrelevant
- `dataset` agent: reads the full text of each *relevant* paper, collects its
  data and code links, and marks each as produced / used / code
- `inspection` agent: opens the produced dataset links and judges whether the
  files contain 3D structures, writing notes for the next agent
- `extraction` agent: writes a marimo notebook that converts the structures to
  Arrow files for uchimata, and opens a pull request with it

<div align="center">
  
|file|contents|R2 URL|quak|
|---|---|---|---|
| papers.csv | Every paper the search agent judged, with its verdict (relevant / maybe / irrelevant) and a one-sentence reason | https://pub-af0e26b4990647828ce49fa2a4961a70.r2.dev/papers.csv | [open](https://manzt.github.io/quak/?source=https://pub-af0e26b4990647828ce49fa2a4961a70.r2.dev/papers.csv) |
| explorations.csv | Every relevant or maybe paper the dataset agent looked at, with the outcome (data_found / no_data / no_fulltext / failed) | https://pub-af0e26b4990647828ce49fa2a4961a70.r2.dev/explorations.csv | [open](https://manzt.github.io/quak/?source=https://pub-af0e26b4990647828ce49fa2a4961a70.r2.dev/explorations.csv) |
| datasets.csv | Data and code links found in the papers' full texts, one per row, with role (produced / used / code) and the sentence they come from | https://pub-af0e26b4990647828ce49fa2a4961a70.r2.dev/datasets.csv | [open](https://manzt.github.io/quak/?source=https://pub-af0e26b4990647828ce49fa2a4961a70.r2.dev/datasets.csv) |
| inspections.csv | Every produced dataset link the inspection agent looked at, with its judgement (has_structures / no_structures / too_large / unclear / failed), a note and the report handed to the extraction agent | https://pub-af0e26b4990647828ce49fa2a4961a70.r2.dev/inspections.csv | [open](https://manzt.github.io/quak/?source=https://pub-af0e26b4990647828ce49fa2a4961a70.r2.dev/inspections.csv) |
| extractions.csv | Every has_structures link the extraction agent worked on, with its folder in `datasets/`, the outcome (converted / not_converted / no_structures / failed) and the pull request with the notebook | https://pub-af0e26b4990647828ce49fa2a4961a70.r2.dev/extractions.csv | [open](https://manzt.github.io/quak/?source=https://pub-af0e26b4990647828ce49fa2a4961a70.r2.dev/extractions.csv) |

</div>

## How it works

A plain [Pi](https://pi.dev) install does the literature search. It gets its
task from `instructions.md`, searches Europe PMC with `bin/search.sh`, and
saves its verdicts with `bin/save.sh` into a SQLite database of papers.

Files:
- `models.json`: the e-INFRA LLM provider (`kimi-k3`). The API key is read
  from the `LLM_API_KEY` environment variable, so the file holds no secret.
- `instructions.md`: topic, how to search and save, round procedure.
  Change the agent's behavior here.
- `bin/search.sh '<query>'`: searches Europe PMC and prints only papers that
  are not in the database yet, in a compact form.
- `bin/save.sh batch.json`: checks a JSON array of judged papers and inserts
  the new ones.
- `schema.sql`: the `papers` table. `save.sh` creates it if needed.
- `data/papers.db`: the database (git-ignored).
- `docs/`: architecture notes.

Both scripts use the database at `$PAPERS_DB`. You can run them yourself too.

## Run locally

Requires `pi`, `curl`, `jq` and `sqlite3`. Commands are for fish, run from the
repo root.

Once per terminal session:
```fish
set -x PI_CODING_AGENT_DIR (pwd)/agent   # use this folder as Pi's config, not ~/.pi/agent
set -x LLM_API_KEY (grep '^LLM_API_KEY=' agent/.env | cut -d= -f2-)   # key from agent/.env (git-ignored)
set -x PAPERS_DB (pwd)/agent/data/papers.db
set -x PATH (pwd)/agent/bin $PATH        # so the agent finds search.sh and save.sh
mkdir -p agent/data
```

Run a round from the empty folder `agent/work/` (git-ignored), so the agent
has nothing else to explore and its temporary files stay out of the repo
(interactive, shows every step):
```fish
rm -rf agent/work; mkdir agent/work   # start empty; the last run's leftovers stay until here
cd agent/work
pi --no-session \
   --model einfra/kimi-k3 \
   --append-system-prompt $PI_CODING_AGENT_DIR/instructions.md \
   "Run today's search round."
cd -
```

Add `-p` to run it unattended: it prints only the final summary and exits.
This is how it will run on Kubernetes.

## Look at the results

```fish
sqlite3 $PAPERS_DB "SELECT verdict, count(*) FROM papers GROUP BY verdict"
```
For a spreadsheet, open the published `papers.csv` (see the table above).
