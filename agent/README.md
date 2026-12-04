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

Each agent is a plain [Pi](https://pi.dev) run with the `einfra/kimi-k3` model
(`models.json`). Its task comes from an instructions file, and it saves its
results into its own SQLite database through a save script. The agents form a
chain: each one reads the previous agent's database (never writes it) and
works on what is new there.

| agent | instructions | started by | reads | writes |
|---|---|---|---|---|
| search | `instructions.md` | `bin/search-round.sh` | Europe PMC | `papers.db` |
| dataset | `datasets-instructions.md` | `bin/explore.sh` | `papers.db` | `datasets.db` |
| inspection | `inspection-instructions.md` | `bin/inspect.sh` | `datasets.db` | `inspections.db` |
| extraction | `extraction-instructions.md` | `bin/extract.sh` | `inspections.db` | `extractions.db` + pull requests |

The search agent runs as one Pi conversation per round. The other three start
a fresh Pi conversation for every paper or link. After their work, the scripts
export the databases as CSV to R2 with `bin/publish.sh` (the table above).

To change what an agent does, edit its instructions file.

Files:
- `models.json`: the e-INFRA LLM provider. The API key is read from the
  `LLM_API_KEY` environment variable, so the file holds no secret.
- `*instructions.md`: each agent's task, as listed above.
- `schema.sql`, `datasets-schema.sql`, `inspection-schema.sql`,
  `extraction-schema.sql`: the agents' databases. The scripts create the tables
  if needed.
- `bin/`: the scripts:
  - `search-round.sh`, `explore.sh`, `inspect.sh`, `extract.sh`: start one
    agent pass, then publish its database.
  - `search.sh`, `fulltext.sh`: tools the agents call to search Europe PMC
    and fetch a paper's full text.
  - `save.sh`, `save-exploration.sh`, `save-inspection.sh`,
    `save-extraction.sh`: tools the agents call to save their results.
  - `publish.sh`: exports database tables as CSV to the R2 bucket.
- `Dockerfile`: one image for all four agents.
- `k8s/`: the deployment (see below).
- `docs/`: architecture notes.

## Where it runs

All four agents run on CERIT Kubernetes as CronJobs from the same image, with
the databases on one persistent volume (`/data`):

- search (`k8s/cronjob.yaml`): weekly, Mondays 03:00
- dataset (`k8s/dataset-agent.yaml`): daily, 04:30
- inspection (`k8s/inspection-agent.yaml`): daily, 05:30
- extraction (`k8s/extraction-agent.yaml`): daily, 06:30

The "Build and deploy agent" workflow builds the image and applies `k8s/` on
every push to `main` that changes `agent/`. The "Publish agent databases"
workflow exports the databases to R2 on demand. `k8s/setup/` holds the volume
and helper pods, applied by hand.

The header of each `k8s/*.yaml` shows how to start a pass right away and follow
its logs.

## Look at the results

Open the CSVs in the table above, e.g. in quak.
