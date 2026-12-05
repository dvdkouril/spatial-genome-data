# /// script
# requires-python = ">=3.12"
# dependencies = ["marimo", "pyarrow", "numpy"]
# ///

import marimo

__generated_with = "0.25.2"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo

    return (mo,)


@app.cell
def _(mo):
    mo.md(
        """
        # PAK_P3 infection time-course structures to Arrow

        This notebook converts the seven PDB models deposited at
        [Zenodo 17529627](https://doi.org/10.5281/zenodo.17529627) for Bignaud et al.,
        **“Bacteriophage PAK_P3 genome structuration and dynamics during infection of
        *Pseudomonas aeruginosa* reveal specific interaction patterns”**
        ([10.1126/sciadv.aef2512](https://doi.org/10.1126/sciadv.aef2512)).

        Each PDB is one PASTIS-NB consensus model inferred from Hi-C data at 0, 3, 5,
        7, 10, 13, or 16 minutes after phage addition. Each output is one Arrow IPC
        file readable by uchimata. Coordinates are copied without rescaling.
        """
    )
    return


@app.cell
def _():
    from pathlib import Path

    BASE_DIR = Path(__file__).resolve().parent
    DATA_DIR = BASE_DIR / "data"
    OUT_DIR = BASE_DIR / "out"
    DATA_DIR.mkdir(exist_ok=True)
    OUT_DIR.mkdir(exist_ok=True)

    RECORD_API = "https://zenodo.org/api/records/17529627"
    PAPER_DOI = "10.1126/sciadv.aef2512"
    DATASET_DOI = "10.5281/zenodo.17529627"

    # None converts all seven models. Use a small non-negative integer for a trial;
    # selection is in chronological order (T0, T3, ..., T16).
    MAX_STRUCTURES = None

    return BASE_DIR, DATASET_DOI, DATA_DIR, MAX_STRUCTURES, OUT_DIR, PAPER_DOI, RECORD_API


@app.cell
def _(mo):
    mo.md(
        """
        ## Download only the coordinate files

        The immutable Zenodo API record supplies file URLs, byte sizes, and MD5
        checksums. Only the seven `PAKP3_T*.pdb` files and the small record JSON are
        downloaded into `data/`: **3,358,615 bytes of PDB data** in total. Existing
        files with the expected size and checksum are reused. Downloads are atomic.

        The record's other 27 bigWig tracks, 15 MCool matrices, and two BED tables are
        not coordinate structures and are not downloaded.
        """
    )
    return


@app.cell
def _():
    import hashlib
    import os as _os
    import shutil
    import time
    from urllib.request import Request, urlopen

    def file_md5(path):
        with path.open("rb") as stream:
            return hashlib.file_digest(stream, "md5").hexdigest()

    def download_file(url, destination, expected_size=None, expected_md5=None):
        """Reuse a verified cached file, or download it atomically with retries."""
        if expected_size is not None and expected_size > 5_000_000_000:
            raise ValueError(f"Refusing a file larger than 5 GB: {destination.name}")

        if destination.exists() and destination.stat().st_size > 0:
            size_ok = expected_size is None or destination.stat().st_size == expected_size
            md5_ok = expected_md5 is None or (
                size_ok and file_md5(destination) == expected_md5
            )
            if size_ok and md5_ok:
                return "cached"

        temporary = destination.with_name(destination.name + ".part")
        for attempt in range(3):
            try:
                request = Request(
                    url,
                    headers={"User-Agent": "bignaud-2026-arrow-converter/1.0"},
                )
                with urlopen(request, timeout=120) as response, temporary.open("wb") as output:
                    shutil.copyfileobj(response, output, length=1024 * 1024)
                if expected_size is not None and temporary.stat().st_size != expected_size:
                    raise OSError(
                        f"Short or oversized download for {destination.name}: "
                        f"{temporary.stat().st_size} bytes, expected {expected_size}"
                    )
                if expected_md5 is not None and file_md5(temporary) != expected_md5:
                    raise OSError(f"MD5 mismatch for {destination.name}")
                _os.replace(temporary, destination)
                return "downloaded"
            except Exception:
                temporary.unlink(missing_ok=True)
                if attempt == 2:
                    raise
                time.sleep(2**attempt)
        raise AssertionError("unreachable")

    return (download_file,)


@app.cell
def _(DATA_DIR, MAX_STRUCTURES, RECORD_API, download_file):
    import json
    import re

    if MAX_STRUCTURES is not None and (
        isinstance(MAX_STRUCTURES, bool)
        or not isinstance(MAX_STRUCTURES, int)
        or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")

    record_path = DATA_DIR / "zenodo-record.json"
    try:
        record = json.loads(record_path.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        record_path.unlink(missing_ok=True)
        download_file(RECORD_API, record_path)
        record = json.loads(record_path.read_text())

    structure_entries = []
    for entry in record["files"]:
        match = re.fullmatch(r"PAKP3_T(\d+)\.pdb", entry["key"])
        if match:
            structure_entries.append(
                {
                    "name": entry["key"],
                    "time_minutes": int(match.group(1)),
                    "size": entry["size"],
                    "md5": entry["checksum"].removeprefix("md5:"),
                    "url": entry["links"]["self"],
                }
            )
    structure_entries.sort(key=lambda entry: entry["time_minutes"])
    if [entry["time_minutes"] for entry in structure_entries] != [0, 3, 5, 7, 10, 13, 16]:
        raise ValueError("Zenodo record does not contain the expected seven time points")

    selected_files = (
        structure_entries
        if MAX_STRUCTURES is None
        else structure_entries[:MAX_STRUCTURES]
    )
    for entry in selected_files:
        status = download_file(
            entry["url"],
            DATA_DIR / entry["name"],
            entry["size"],
            entry["md5"],
        )
        print(f"{status:10s} {entry['name']} ({entry['size']:,} bytes)")
    print(f"Selected {len(selected_files)} of {len(structure_entries)} structures")

    return (selected_files,)


@app.cell
def _(mo):
    mo.md(
        """
        ## PDB coordinates and chromosome mapping

        Coordinates come from the fixed-width PDB `ATOM` fields (columns 31–54), which
        remain unambiguous even where adjacent negative values touch. The authors'
        [reference FASTA](https://github.com/mmarbout/PAK_P3_infection_analysis/blob/main/ref/PAK_PAKP3.fa)
        and 3D Genome Builder's FASTA-order chromosome assignment establish:

        - chain **A**, residue **C01**: *P. aeruginosa* PAK, `LR657304.1` (6,395,872 bp);
        - chain **B**, residue **C02**: phage PAK_P3, `NC_022970.1` (88,097 bp).

        The nominal modeling bin size is 1 kb (the phage has at most 89 beads).
        Nevertheless, **`coord` is deliberately omitted**. The modeling workflow filters
        low-count bins, interpolates internal gaps, drops uncovered chromosome ends,
        deletes outlier beads, and the published postprocessing renumbers atoms
        sequentially. The retained PDBs contain 5,591–5,816 beads rather than the full
        6,396 + 89 bins, but no original bin IDs. Thus cleaned-PDB row `i` is not
        necessarily genomic bin `i`; assigning `1000*i` would create false positions.
        Chromosome names are retained because their mapping is unambiguous.

        The source does not declare physical coordinate units. The values below are
        exactly the published numeric PDB fields; no ångström conversion is assumed.
        """
    )
    return


@app.cell
def _(DATASET_DOI, PAPER_DOI):
    import os as _os

    import numpy as np
    import pyarrow as pa

    # Chain/residue pairs, rather than resSeq (which is uninformative here), carry
    # the chromosome identities in the postprocessed PDB files.
    CHROMOSOME_BY_CHAIN = {
        ("A", "C01"): "LR657304.1",
        ("B", "C02"): "NC_022970.1",
    }

    def read_pdb(path):
        xyz = []
        chromosomes = []
        model_records = 0
        with path.open(encoding="ascii") as stream:
            for line_number, line in enumerate(stream, start=1):
                if line.startswith("MODEL "):
                    model_records += 1
                if not line.startswith("ATOM  "):
                    continue
                key = (line[21].strip(), line[17:20].strip())
                if key not in CHROMOSOME_BY_CHAIN:
                    raise ValueError(
                        f"Unrecognized chain/residue {key} at {path.name}:{line_number}"
                    )
                try:
                    bead = [float(line[start:end]) for start, end in ((30, 38), (38, 46), (46, 54))]
                except ValueError as error:
                    raise ValueError(
                        f"Bad fixed-width coordinates at {path.name}:{line_number}"
                    ) from error
                xyz.append(bead)
                chromosomes.append(CHROMOSOME_BY_CHAIN[key])

        if model_records > 1:
            raise ValueError(f"Expected one coordinate model in {path.name}")
        coordinates = np.asarray(xyz, dtype=np.float64)
        if coordinates.ndim != 2 or coordinates.shape[1] != 3 or not len(coordinates):
            raise ValueError(f"No three-dimensional ATOM beads in {path.name}")
        if not np.isfinite(coordinates).all():
            raise ValueError(f"Non-finite coordinate in {path.name}")
        if set(chromosomes) != set(CHROMOSOME_BY_CHAIN.values()):
            raise ValueError(f"Expected both host and phage chains in {path.name}")
        return coordinates, chromosomes

    def convert_structure(source, out_dir):
        source_path = source["data_path"]
        coordinates, chromosomes = read_pdb(source_path)
        schema = pa.schema(
            [
                pa.field("x", pa.float64(), nullable=False),
                pa.field("y", pa.float64(), nullable=False),
                pa.field("z", pa.float64(), nullable=False),
                pa.field("chr", pa.string(), nullable=False),
            ],
            metadata={
                b"paper_doi": PAPER_DOI.encode(),
                b"dataset_doi": DATASET_DOI.encode(),
                b"source_file": source["name"].encode(),
                b"time_after_phage_addition_minutes": str(source["time_minutes"]).encode(),
                b"nominal_hic_resolution_bp": b"1000",
                b"coordinate_units": b"not declared in source; values unchanged",
                b"chromosome_mapping": b"A/C01=LR657304.1; B/C02=NC_022970.1",
                b"coord_column": b"omitted because retained PDB beads lack original bin IDs",
            },
        )
        table = pa.Table.from_arrays(
            [
                pa.array(coordinates[:, axis], type=pa.float64())
                for axis in range(3)
            ]
            + [pa.array(chromosomes, type=pa.string())],
            schema=schema,
        )

        destination = out_dir / f"{source_path.stem}.arrow"
        temporary = destination.with_suffix(".arrow.tmp")
        try:
            with pa.ipc.new_file(str(temporary), table.schema) as writer:
                writer.write_table(table)
            _os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)

        with pa.ipc.open_file(str(destination)) as reader:
            written = reader.read_all()
        if written.schema != table.schema or written.num_rows != table.num_rows:
            raise ValueError(f"Arrow round-trip validation failed for {destination.name}")

        result = {
            "file": destination.name,
            "time_minutes": source["time_minutes"],
            "rows": written.num_rows,
            "host_rows": chromosomes.count("LR657304.1"),
            "phage_rows": chromosomes.count("NC_022970.1"),
            "first_rows": written.slice(0, 3).to_pylist(),
        }
        for axis, name in enumerate("xyz"):
            values = written[name].to_numpy(zero_copy_only=False)
            result[f"{name}_range"] = (float(values.min()), float(values.max()))
        print(
            f"Wrote {destination.name}: {result['rows']:,} rows "
            f"({result['host_rows']:,} host + {result['phage_rows']:,} phage); "
            + ", ".join(f"{axis}={result[f'{axis}_range']}" for axis in "xyz")
        )
        return result

    return CHROMOSOME_BY_CHAIN, convert_structure, pa, read_pdb


@app.cell
def _(DATA_DIR, OUT_DIR, convert_structure, selected_files):
    summaries = []
    for source in selected_files:
        source = {**source, "data_path": DATA_DIR / source["name"]}
        summaries.append(convert_structure(source, OUT_DIR))
    print(f"Converted {len(summaries)} structures into Arrow IPC files")
    return (summaries,)


@app.cell
def _(mo, summaries):
    if not summaries:
        summary_display = mo.md("No structures selected; set `MAX_STRUCTURES` above.")
    else:
        lines = [
            "## Validation summary",
            "",
            "Each file was reopened with `pyarrow.ipc.open_file`. All rows have finite "
            "`x`, `y`, `z` (`float64`) and non-null `chr` (`string`); `coord` is absent. "
            "The first three source rows are also printed below for inspection.",
            "",
            "| Arrow file | time (min) | rows | host | phage | x range | y range | z range |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for row in summaries:
            lines.append(
                f"| {row['file']} | {row['time_minutes']} | {row['rows']:,} | "
                f"{row['host_rows']:,} | {row['phage_rows']:,} | "
                + " | ".join(
                    f"{row[f'{axis}_range'][0]:.3f}…{row[f'{axis}_range'][1]:.3f}"
                    for axis in "xyz"
                )
                + " |"
            )
            print(f"First three rows of {row['file']}:")
            for bead in row["first_rows"]:
                print(" ", bead)
        summary_display = mo.md("\n".join(lines))
    summary_display
    return


if __name__ == "__main__":
    app.run()
