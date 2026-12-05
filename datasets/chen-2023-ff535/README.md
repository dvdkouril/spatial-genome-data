# Chen et al. (2023) SOX9 ORCA traces

**Paper:** Chen LF et al., “Structural elements promote architectural stripe formation and facilitate ultra-long-range gene regulation at a human disease locus.” *Molecular Cell* (2023). DOI: [10.1016/j.molcel.2023.03.009](https://doi.org/10.1016/j.molcel.2023.03.009).

**Dataset:** [4DN experiment-set replicate 4DNESWPT973M](https://data.4dnucleome.org/experiment-set-replicates/4DNESWPT973M), experiment 4DNEX9OUQYFY.

## Data

Optical reconstruction of chromatin architecture (ORCA) traces of the human SOX9 locus in H9 embryonic stem cells differentiated to cranial neural crest cells. The FOF-CT v0.1 core table contains **1,757 chromatin traces with 92,536 observed DNA spots**. Each spot targets a 5-kb interval; the experiment used 80 imaging rounds with nominally 50-kb spacing over approximately 4 Mb. Table coordinates are in nanometres and genomic positions use GRCh38 (`chr17`).

The notebook downloads `4DNFIQBBDIA6.csv` from 4DN's public S3 storage: **7,924,883 bytes (7.6 MiB)**. It verifies the published MD5 (`08a2926a11ec571ff2981144421c3df1`) and reuses a valid cached file. The separate 2,016,623-byte spot-quality CSV and the target-region BED/oligo FASTA are not required for conversion.

## Output

One Arrow IPC file per trace, `out/trace_0001.arrow` through `out/trace_1757.arrow`, written with `pyarrow.ipc.new_file`. Every file contains:

- `x`, `y`, `z`: float64 coordinates, unscaled and in nm;
- `chr`: string chromosome;
- `coord`: int64 genomic start of the spot's 5-kb target interval, in bp.

Spots are ordered by `coord`. Schema metadata records the trace ID, units, assembly, source checksum, and paper/dataset links.

Missing detections are omitted in the source; the notebook does not insert NaN placeholder beads. There are 78 distinct target starts rather than 80, and traces contain **1–77 spots**. Three one-spot traces are retained. Consequently, files do not all have the same row count.

## Run

```sh
# Run the complete conversion non-interactively
uv run notebook.py

# Or inspect and edit the notebook in a dependency sandbox
uvx marimo edit --sandbox notebook.py
```

`MAX_STRUCTURES = None` near the top converts all traces. Set it to a positive integer for a smaller trial. Downloads go in `data/` and results in `out/` beside the notebook. Existing selected Arrow files are atomically replaced; narrowing the limit does not delete files from earlier runs.
