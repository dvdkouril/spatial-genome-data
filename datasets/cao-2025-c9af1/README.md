# Cao et al. (2025): motorized chromosome models

- **Paper:** “Motorized chromosome models of mitotic chromosome folding”
- **DOI:** [10.1038/s41467-025-66025-y](https://doi.org/10.1038/s41467-025-66025-y)
- **Data and code:** [https://github.com/CaOaC/Mitosis](https://github.com/CaOaC/Mitosis)

## Data

The deposit contains two static coarse-grained chromosome conformations: an interphase steady state without motor driving and a mitotic steady state with condensin I and II motors. Each is a 1,500-bead chain simulated with a hybrid molecular-dynamics/kinetic-Monte-Carlo motorized bead-spring model. These are species-agnostic simulations rather than 3D reconstructions of an organism's genome. The paper specifies **20 kb per bead**, so each model represents a relative 30 Mb chain. Coordinates are in reduced simulation units (`σ = 1`), not physical distance units.

The README-linked public Google Drive folder for representative trajectories listed no files when checked. The GitHub repository also has no checked-in `.dump` or `.data` trajectories, so only the two static input conformations are converted.

## Download and output

`notebook.py` downloads these two files from a pinned GitHub commit into `data/` beside the notebook, reusing complete existing downloads:

| Source file | Bytes | Output |
| --- | ---: | --- |
| `InputFile/input_interphase.txt` | 55,331 | `out/interphase.arrow` |
| `InputFile/mitotic_chromosome.txt` | 54,587 | `out/mitotic_chromosome.arrow` |

The total download is 109,918 bytes (about 107 KiB). Each Arrow IPC file has 1,500 rows and four columns: `x`, `y`, `z` (float64) and `coord` (int64). XYZ values are copied unchanged. `coord` is inferred as `(1-based bead ID - 1) × 20,000` bp, from 0 to 29,980,000; it is a relative simulated-chain start, not a mapped reference-genome position. `chr` is omitted because no chromosome or assembly is supplied.

Set `MAX_STRUCTURES` near the top of the notebook to `1` for a trial or `None` for both structures (the default).

## Run

```sh
uv run notebook.py
# or open interactively:
uvx marimo edit --sandbox notebook.py
```

The notebook validates the source layout and sequential bead IDs, writes one Arrow IPC file per conformation with `pyarrow.ipc.new_file`, reads the outputs back, and reports coordinate ranges and sample rows. Schema metadata records the source commit URL, reduced units, model description, and coordinate convention. No periodic unwrapping is needed: all periodic-image counts in both source files are zero.
