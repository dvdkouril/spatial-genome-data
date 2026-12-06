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
        r"""
        # scNucleome cell-type genome models to Arrow

        [scNucleome](http://scnucleome.com/) accompanies Jiang et al.,
        **“Harmonizing single-cell 3D genome data with STARK and scNucleome”**
        (*Genome Biology*, 2026, [10.1186/s13059-026-03938-x](https://doi.org/10.1186/s13059-026-03938-x)).
        It is a multi-study portal, so this notebook converts one complete example rather
        than attempting to mirror the database: **GSE130711, human frontal cortex, sn-m3C**.
        The API currently returns 13 cell-type PDB files, each holding five alternative
        NucDynamics conformations. Every `MODEL` is one output structure.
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

    # None converts all 65 MODEL sections. A small positive integer converts only
    # that many models, downloading just enough leading PDB files to reach it.
    MAX_STRUCTURES = None

    PORTAL_ORIGIN = "https://wulab.bjmu.edu.cn/scnucleome"
    PDB_API_URL = f"{PORTAL_ORIGIN}/api/get_pdb_path/"
    REQUEST_PAYLOAD = {
        "gse_title": "GSE130711",
        "sample_type": "Human_frontal_cortex",
        "experiment_type": "sn_m3c",
    }
    MAX_FILE_BYTES = 5 * 1024**3  # refuse unexpectedly large files before a GET
    return (
        BASE_DIR,
        DATA_DIR,
        MAX_FILE_BYTES,
        MAX_STRUCTURES,
        OUT_DIR,
        PDB_API_URL,
        PORTAL_ORIGIN,
        REQUEST_PAYLOAD,
    )


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Discover PDBs through the portal API

        The structures are not static links in the page HTML. The browser application sends
        JSON to `POST /scnucleome/api/get_pdb_path/` using the three keys in
        `REQUEST_PAYLOAD`. The response below is checked and its relative paths are resolved
        against the working portal host. To explore another portal entry, inspect that
        entry's network request and change the payload; chromosome mappings and coordinate
        validation below are specific to this human example.
        """
    )
    return


@app.cell
def _():
    import json
    import os
    import shutil
    from urllib.request import Request, urlopen

    USER_AGENT = "scnucleome-arrow-converter/1.0"

    def post_json(url, payload):
        request = Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "User-Agent": USER_AGENT,
            },
            method="POST",
        )
        with urlopen(request, timeout=60) as response:
            return json.load(response)

    def download_file(url, destination, max_bytes):
        """HEAD-check size, then download atomically or reuse a complete cache file."""
        head = Request(url, headers={"User-Agent": USER_AGENT}, method="HEAD")
        with urlopen(head, timeout=60) as response:
            length = response.headers.get("Content-Length")
        if length is None:
            raise ValueError(f"Server did not provide Content-Length for {url}")
        expected_size = int(length)
        if not 0 < expected_size <= max_bytes:
            raise ValueError(
                f"Refusing {url}: reported size {expected_size:,} bytes is outside "
                f"the allowed range 1..{max_bytes:,}"
            )

        if destination.exists() and destination.stat().st_size == expected_size:
            return {"file": destination.name, "bytes": expected_size, "status": "cached"}

        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_suffix(destination.suffix + ".part")
        request = Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urlopen(request, timeout=60) as response, temporary.open("wb") as output:
                shutil.copyfileobj(response, output, length=1024 * 1024)
            actual_size = temporary.stat().st_size
            if actual_size != expected_size:
                raise OSError(
                    f"Short or long download for {url}: {actual_size:,} bytes, "
                    f"expected {expected_size:,}"
                )
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return {"file": destination.name, "bytes": expected_size, "status": "downloaded"}

    return download_file, post_json


@app.cell
def _(DATA_DIR, PDB_API_URL, PORTAL_ORIGIN, REQUEST_PAYLOAD, mo, post_json):
    from pathlib import PurePosixPath

    pdb_response = post_json(PDB_API_URL, REQUEST_PAYLOAD)
    if not pdb_response.get("success"):
        raise RuntimeError(f"PDB discovery failed: {pdb_response}")
    api_paths = pdb_response.get("paths", {}).get("base_files", [])
    if not api_paths:
        raise ValueError("The portal returned no base_files for this example")

    pdb_sources = []
    for api_path in api_paths:
        pure_path = PurePosixPath(api_path)
        if ".." in pure_path.parts or pure_path.suffix != ".pdb":
            raise ValueError(f"Unexpected PDB path from portal: {api_path!r}")
        try:
            relative_path = pure_path.relative_to("/backend-static/pdb/")
        except ValueError as error:
            raise ValueError(f"Unexpected PDB path prefix: {api_path!r}") from error
        pdb_sources.append(
            {
                "cell_type": pure_path.stem,
                "url": PORTAL_ORIGIN + api_path,
                "destination": DATA_DIR.joinpath(*relative_path.parts),
            }
        )

    mo.vstack(
        [
            mo.md(f"The API returned **{len(pdb_sources)}** cell-type PDB files."),
            mo.ui.table(
                [{"cell_type": source["cell_type"], "url": source["url"]} for source in pdb_sources]
            ),
        ]
    )
    return pdb_sources


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Read NucDynamics extended PDB

        Only `MODEL`, `ENDMDL`, and `HETATM` records are needed; trailing `CONECT` records
        are ignored. Cartesian values use the fixed PDB columns 31–38, 39–46, and 47–54.
        The final whitespace-separated integer is the **zero-based genomic start in bp**;
        starts occur at 100-kb intervals, with gaps. Atom serials and names are not genomic
        coordinates.

        NucDynamics assigns chain letters to the sorted chromosomes that are actually
        present. Here `a`–`u` are chr1–chr21 and `v` is **chrX**. Chr22 and chrY are absent:
        treating `v` as chr22 would put beads beyond 155 Mb on a roughly 51-Mb chromosome.
        The coordinate extents fit **hg38** (for example, chr1 ends at 248,900,000 bp and
        chr2 at 242,100,000 bp), and every row is checked against hg38 chromosome lengths.
        This is an inference from the PDBs and the paper's hg38/mm10 workflow. The portal's
        separate HiGlass viewer is hard-coded to display hg19 annotations for this entry, so
        that viewer label should not be used to reinterpret these PDB coordinates.
        """
    )
    return


@app.cell
def _():
    import math

    import pyarrow as pa

    CHAIN_TO_CHROMOSOME = {
        **{chr(ord("a") + index): f"chr{index + 1}" for index in range(21)},
        "v": "chrX",
    }
    HG38_LENGTHS = {
        "chr1": 248_956_422,
        "chr2": 242_193_529,
        "chr3": 198_295_559,
        "chr4": 190_214_555,
        "chr5": 181_538_259,
        "chr6": 170_805_979,
        "chr7": 159_345_973,
        "chr8": 145_138_636,
        "chr9": 138_394_717,
        "chr10": 133_797_422,
        "chr11": 135_086_622,
        "chr12": 133_275_309,
        "chr13": 114_364_328,
        "chr14": 107_043_718,
        "chr15": 101_991_189,
        "chr16": 90_338_345,
        "chr17": 83_257_441,
        "chr18": 80_373_285,
        "chr19": 58_617_616,
        "chr20": 64_444_167,
        "chr21": 46_709_983,
        "chrX": 156_040_895,
    }

    def iter_pdb_models(path):
        """Yield one dictionary of column arrays for each MODEL/ENDMDL section."""
        current = None
        model_numbers = set()
        saw_extended_header = False
        yielded = 0
        with path.open("r", encoding="ascii", newline=None) as source:
            for line_number, line in enumerate(source, start=1):
                if line.startswith("REMARK 210 Extended PDB format"):
                    saw_extended_header = True
                elif line.startswith("MODEL"):
                    if current is not None:
                        raise ValueError(f"{path}:{line_number}: MODEL before ENDMDL")
                    model_number = int(line[6:].strip())
                    if model_number in model_numbers:
                        raise ValueError(f"{path}:{line_number}: duplicate MODEL {model_number}")
                    model_numbers.add(model_number)
                    current = {
                        "model": model_number,
                        "x": [],
                        "y": [],
                        "z": [],
                        "chr": [],
                        "coord": [],
                    }
                    current["_seen"] = set()
                elif line.startswith("ENDMDL"):
                    if current is None:
                        raise ValueError(f"{path}:{line_number}: ENDMDL without MODEL")
                    if not current["x"]:
                        raise ValueError(f"{path}:{line_number}: empty MODEL")
                    del current["_seen"]
                    yield current
                    yielded += 1
                    current = None
                elif line.startswith("HETATM"):
                    if current is None:
                        raise ValueError(f"{path}:{line_number}: HETATM outside MODEL")
                    try:
                        chain = line[21]
                        chromosome = CHAIN_TO_CHROMOSOME[chain]
                        xyz = (
                            float(line[30:38]),
                            float(line[38:46]),
                            float(line[46:54]),
                        )
                        genomic_start = int(line.split()[-1])
                        residue_mb = int(line[22:26])
                    except (IndexError, KeyError, ValueError) as error:
                        raise ValueError(
                            f"{path}:{line_number}: unrecognized extended PDB atom row"
                        ) from error
                    if not all(math.isfinite(value) for value in xyz):
                        raise ValueError(f"{path}:{line_number}: non-finite coordinate")
                    if genomic_start < 0 or genomic_start % 100_000:
                        raise ValueError(
                            f"{path}:{line_number}: start is not a non-negative 100-kb bin"
                        )
                    if genomic_start >= HG38_LENGTHS[chromosome]:
                        raise ValueError(
                            f"{path}:{line_number}: {chromosome}:{genomic_start} exceeds hg38"
                        )
                    if residue_mb != genomic_start // 1_000_000 + 1:
                        raise ValueError(
                            f"{path}:{line_number}: residue number disagrees with genomic start"
                        )
                    locus = (chromosome, genomic_start)
                    if locus in current["_seen"]:
                        raise ValueError(f"{path}:{line_number}: duplicate locus {locus}")
                    current["_seen"].add(locus)
                    for axis, value in zip(("x", "y", "z"), xyz):
                        current[axis].append(value)
                    current["chr"].append(chromosome)
                    current["coord"].append(genomic_start)
        if current is not None:
            raise ValueError(f"{path}: final MODEL has no ENDMDL")
        if not yielded:
            raise ValueError(f"{path}: no MODEL sections found")
        if not saw_extended_header:
            raise ValueError(f"{path}: extended-position header not found")

    schema_metadata = {
        b"paper_doi": b"10.1186/s13059-026-03938-x",
        b"portal": b"http://scnucleome.com/",
        b"source_accession": b"GSE130711",
        b"sample_type": b"Human frontal cortex",
        b"experiment_type": b"sn-m3C",
        b"genome_assembly": b"hg38 (inferred from PDB coordinate extents)",
        b"coord_semantics": b"zero-based genomic start in bp; 100000-bp source bins",
        b"chain_mapping": b"a-u=chr1-chr21; v=chrX; chr22 and chrY absent",
        b"coordinate_units": b"NucDynamics model units; copied without rescaling",
    }
    output_schema = pa.schema(
        [
            pa.field("x", pa.float64(), nullable=False),
            pa.field("y", pa.float64(), nullable=False),
            pa.field("z", pa.float64(), nullable=False),
            pa.field("chr", pa.string(), nullable=False),
            pa.field("coord", pa.int64(), nullable=False),
        ],
        metadata=schema_metadata,
    )

    def write_model(model, source, destination):
        metadata = dict(schema_metadata)
        metadata[b"source_pdb_url"] = source["url"].encode()
        metadata[b"source_cell_type"] = source["cell_type"].encode()
        metadata[b"source_model"] = str(model["model"]).encode()
        schema = output_schema.with_metadata(metadata)
        table = pa.Table.from_arrays(
            [
                pa.array(model["x"], type=pa.float64()),
                pa.array(model["y"], type=pa.float64()),
                pa.array(model["z"], type=pa.float64()),
                pa.array(model["chr"], type=pa.string()),
                pa.array(model["coord"], type=pa.int64()),
            ],
            schema=schema,
        )
        temporary = destination.with_suffix(".arrow.tmp")
        try:
            with pa.ipc.new_file(temporary, table.schema) as writer:
                writer.write_table(table)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
        return {
            "file": destination.name,
            "arrow_file": destination,
            "cell_type": source["cell_type"],
            "model": model["model"],
            "rows": table.num_rows,
            "chromosomes": len(set(model["chr"])),
            "source_pdb": source["destination"],
        }

    return HG38_LENGTHS, iter_pdb_models, output_schema, pa, write_model


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Download and convert

        Each PDB is HEAD-checked (all current files are about 15.6 MB), cached under
        `data/`, and scanned sequentially. Downloads and Arrow writes use temporary files
        followed by atomic replacement. Output names include accession, sample, method,
        cell type, and model number. `MAX_STRUCTURES` limits **MODEL sections**, not PDB
        files, so a value of 2 downloads only `Astro.pdb` and converts models 1 and 2.
        Existing outputs are regenerated from their cached source when selected.
        """
    )
    return


@app.cell
def _(
    DATA_DIR,
    MAX_FILE_BYTES,
    MAX_STRUCTURES,
    OUT_DIR,
    download_file,
    iter_pdb_models,
    pdb_sources,
    write_model,
):
    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or isinstance(MAX_STRUCTURES, bool) or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")

    download_records = []
    conversions = []
    for source in pdb_sources:
        if MAX_STRUCTURES is not None and len(conversions) >= MAX_STRUCTURES:
            break
        download_record = download_file(
            source["url"], source["destination"], MAX_FILE_BYTES
        )
        download_records.append(download_record)
        print(
            f"{download_record['status']:10s} "
            f"{source['destination'].relative_to(DATA_DIR)} "
            f"({download_record['bytes']:,} bytes)"
        )

        for model in iter_pdb_models(source["destination"]):
            if MAX_STRUCTURES is not None and len(conversions) >= MAX_STRUCTURES:
                break
            output_name = (
                f"GSE130711_Human_frontal_cortex_sn_m3c_"
                f"{source['cell_type']}_model_{model['model']}.arrow"
            )
            result = write_model(model, source, OUT_DIR / output_name)
            conversions.append(result)
            print(f"wrote      {output_name} ({result['rows']:,} rows)")

    return conversions, download_records


@app.cell
def _(MAX_STRUCTURES, conversions, download_records, mo, pdb_sources):
    total_bytes = sum(record["bytes"] for record in download_records)
    mo.vstack(
        [
            mo.md(
                f"Discovered **{len(pdb_sources)}** PDB files; accessed "
                f"**{len(download_records)}** ({total_bytes / 1e6:.1f} MB) and wrote "
                f"**{len(conversions)}** Arrow structures "
                f"(`MAX_STRUCTURES={MAX_STRUCTURES!r}`)."
            ),
            mo.ui.table(
                [
                    {key: str(value) for key, value in record.items() if key != "arrow_file"}
                    for record in conversions
                ]
            ),
        ]
    )
    return


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Validate the Arrow IPC files

        Read every result back with `pyarrow.ipc.open_file`. The checks cover column names
        and types, non-null and finite coordinates, unique genomic loci, 100-kb starts,
        hg38 bounds, source model metadata, and row counts. Ranges and the first three rows
        provide a quick visual sanity check; no coordinate transformation is performed.
        """
    )
    return


@app.cell
def _(HG38_LENGTHS, conversions, output_schema, pa):
    import numpy as np

    validation = []
    for index, conversion_record in enumerate(conversions):
        path = conversion_record["arrow_file"]
        with pa.ipc.open_file(path) as reader:
            table = reader.read_all()
        expected_types = {
            "x": pa.float64(),
            "y": pa.float64(),
            "z": pa.float64(),
            "chr": pa.string(),
            "coord": pa.int64(),
        }
        if table.column_names != list(expected_types):
            raise ValueError(f"{path.name}: wrong columns {table.column_names}")
        for column, expected_type in expected_types.items():
            if table.schema.field(column).type != expected_type:
                raise TypeError(f"{path.name}: {column} is not {expected_type}")
            if table[column].null_count:
                raise ValueError(f"{path.name}: null values in {column}")
        if table.num_rows == 0 or table.num_rows != conversion_record["rows"]:
            raise ValueError(f"{path.name}: row count does not match conversion")

        row_summary = {
            "file": path.name,
            "cell_type": conversion_record["cell_type"],
            "model": conversion_record["model"],
            "rows": table.num_rows,
            "chromosomes": len(set(table["chr"].to_pylist())),
        }
        for axis in ("x", "y", "z"):
            values = table[axis].to_numpy(zero_copy_only=False)
            if not np.isfinite(values).all():
                raise ValueError(f"{path.name}: non-finite {axis}")
            row_summary[f"{axis}_range"] = (float(values.min()), float(values.max()))
        starts = table["coord"].to_numpy(zero_copy_only=False)
        if (starts < 0).any() or (starts % 100_000 != 0).any():
            raise ValueError(f"{path.name}: invalid genomic starts")
        chromosome_names = table["chr"].to_pylist()
        loci = set(zip(chromosome_names, starts.tolist()))
        if len(loci) != table.num_rows:
            raise ValueError(f"{path.name}: duplicate genomic loci")
        for chromosome, start in loci:
            if chromosome not in HG38_LENGTHS or start >= HG38_LENGTHS[chromosome]:
                raise ValueError(f"{path.name}: locus outside hg38: {chromosome}:{start}")
        metadata = table.schema.metadata
        if metadata[b"source_model"] != str(conversion_record["model"]).encode():
            raise ValueError(f"{path.name}: source model metadata mismatch")
        if metadata[b"paper_doi"] != output_schema.metadata[b"paper_doi"]:
            raise ValueError(f"{path.name}: DOI metadata mismatch")
        row_summary["coord_range_bp"] = (int(starts.min()), int(starts.max()))
        validation.append(row_summary)

        if index == 0:
            print(f"First three rows of {path.name}:")
            for row in table.slice(0, 3).to_pylist():
                print(row)
    return np, validation


@app.cell
def _(mo, np, validation):
    if validation:
        x_min = min(row["x_range"][0] for row in validation)
        x_max = max(row["x_range"][1] for row in validation)
        y_min = min(row["y_range"][0] for row in validation)
        y_max = max(row["y_range"][1] for row in validation)
        z_min = min(row["z_range"][0] for row in validation)
        z_max = max(row["z_range"][1] for row in validation)
        row_counts = sorted(set(row["rows"] for row in validation))
        summary = mo.md(
            f"Validated **{len(validation)}** structures and "
            f"**{sum(row['rows'] for row in validation):,}** total rows. "
            f"Rows per structure: **{row_counts}**. Across all outputs, ranges are "
            f"x **{x_min:.3f}…{x_max:.3f}**, y **{y_min:.3f}…{y_max:.3f}**, "
            f"z **{z_min:.3f}…{z_max:.3f}**. Both `chr` and `coord` are filled."
        )
    else:
        summary = mo.md("No structures selected; set `MAX_STRUCTURES` to a positive integer or `None`.")
    mo.vstack([summary, mo.ui.table(validation)])
    return


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Reviewer notes

        - These are five alternative NucDynamics conformations for each cell-type model,
          not five separately named single cells.
        - The PDBs do not declare an assembly. hg38 is strongly supported by chromosome
          extents and the STARK workflow, but the portal's hg19 viewer annotation conflicts;
          retain this caveat when comparing with external genomic tracks.
        - The bead start is copied exactly. A nominal end would be `coord + 100000`, clipped
          to the chromosome length, but no end column is invented here.
        - NucDynamics model coordinates are copied as published. Their physical calibration
          is not stated in these PDBs, despite PDB coordinates conventionally using Å.
        - Portal content can change. The API inventory is live, while cached PDBs are reused
          when their sizes match; delete a cached file to force a fresh download.
        """
    )
    return


if __name__ == "__main__":
    app.run()
