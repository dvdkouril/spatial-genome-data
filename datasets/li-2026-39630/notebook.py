# /// script
# requires-python = ">=3.12"
# dependencies = ["marimo", "pyarrow", "numpy"]
# ///

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo
    return (mo,)


@app.cell
def _(mo):
    mo.md(
        r"""
        # Li et al. (2026): tri-nucleosome snapshots to Arrow

        Convert the 12 one-frame PDB models in
        [figshare 32372565](https://doi.org/10.6084/m9.figshare.32372565), accompanying
        **“Molecular dynamics guided all-atom reconstruction of cryo-ET maps reveals
        mechanisms of histone tail mediated chromatin compaction”**
        ([paper DOI](https://doi.org/10.1038/s41467-026-77871-9)). Each initial or final
        all-atom tri-nucleosome snapshot becomes one Apache Arrow IPC file for uchimata.

        The six large XTC files are inventories but deliberately not downloaded or expanded.
        The paper reports 40,000 frames per 4 µs run: 240,000 trajectory frames in this deposit.
        The static PDBs provide a bounded, complete set of one-frame configurations.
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

    # None converts all 12 static snapshots; set to a small integer for a trial.
    MAX_STRUCTURES = None
    ARTICLE_ID = 32372565
    API_URL = f"https://api.figshare.com/v2/articles/{ARTICLE_ID}"
    METADATA_PATH = DATA_DIR / "figshare_32372565.json"
    MAX_DOWNLOAD_BYTES = 5 * 1024**3

    PDB_NAMES = tuple(
        f"{stage}_withtail_{linker}bp_trj{replicate}.pdb"
        for linker in (26, 31)
        for stage in ("initial", "final")
        for replicate in (1, 2, 3)
    )
    XTC_NAMES = tuple(
        f"withtail_{linker}bp_trj{replicate}.xtc"
        for linker in (26, 31)
        for replicate in (1, 2, 3)
    )
    return (
        API_URL,
        DATA_DIR,
        MAX_DOWNLOAD_BYTES,
        MAX_STRUCTURES,
        METADATA_PATH,
        OUT_DIR,
        PDB_NAMES,
        XTC_NAMES,
    )


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Inventory the figshare record

        The record has 18 files: initial and final PDBs for two linker lengths (26 and
        31 bp) and three replicates, plus one XTC per linker/replicate. Metadata is cached
        in `data/`. Only selected PDBs are downloaded; the XTC entries remain here so the
        scope and skipped bytes are explicit.
        """
    )
    return


@app.cell
def _(API_URL, METADATA_PATH, PDB_NAMES, XTC_NAMES):
    import json
    import os as _os_inventory
    from urllib.request import Request as _InventoryRequest
    from urllib.request import urlopen as _inventory_urlopen

    def load_inventory():
        if METADATA_PATH.exists():
            payload = json.loads(METADATA_PATH.read_text(encoding="utf-8"))
        else:
            request = _InventoryRequest(
                API_URL, headers={"User-Agent": "li-2026-39630-arrow-converter/1.0"}
            )
            with _inventory_urlopen(request, timeout=60) as response:
                payload = json.load(response)
            temporary = METADATA_PATH.with_suffix(".json.tmp")
            temporary.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            _os_inventory.replace(temporary, METADATA_PATH)

        by_name = {item["name"]: item for item in payload["files"]}
        expected_names = set(PDB_NAMES + XTC_NAMES)
        if set(by_name) != expected_names or len(payload["files"]) != 18:
            raise ValueError(
                "Figshare inventory changed; expected the 12 PDB and 6 XTC files, found "
                f"{sorted(by_name)}"
            )

        rows = []
        for name in PDB_NAMES + XTC_NAMES:
            item = by_name[name]
            if not item["download_url"] or not item["supplied_md5"]:
                raise ValueError(f"Incomplete download metadata for {name}")
            rows.append(
                {
                    "name": name,
                    "kind": "PDB snapshot" if name.endswith(".pdb") else "XTC trajectory",
                    "size": int(item["size"]),
                    "md5": item["supplied_md5"],
                    "url": item["download_url"],
                }
            )
        return rows

    inventory = load_inventory()
    return (inventory,)


@app.cell
def _(MAX_STRUCTURES, PDB_NAMES, inventory, mo):
    if MAX_STRUCTURES is not None and (
        isinstance(MAX_STRUCTURES, bool)
        or not isinstance(MAX_STRUCTURES, int)
        or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")

    pdb_sources = [row for row in inventory if row["name"] in PDB_NAMES]
    selected_sources = (
        pdb_sources if MAX_STRUCTURES is None else pdb_sources[:MAX_STRUCTURES]
    )
    selected_names = {row["name"] for row in selected_sources}
    inventory_display = [
        {
            "file": row["name"],
            "kind": row["kind"],
            "MiB": round(row["size"] / 1024**2, 2),
            "action": "download and convert" if row["name"] in selected_names else "not selected",
        }
        for row in inventory
    ]
    selected_bytes = sum(row["size"] for row in selected_sources)
    skipped_xtc_bytes = sum(row["size"] for row in inventory if row["name"].endswith(".xtc"))
    print(
        f"Selected {len(selected_sources)} of {len(pdb_sources)} PDB snapshots; "
        f"download at most {selected_bytes / 1024**2:.1f} MiB. "
        f"Six XTC files ({skipped_xtc_bytes / 1024**3:.2f} GiB) are not downloaded."
    )
    mo.ui.table(inventory_display)
    return pdb_sources, selected_sources


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Download and verify the PDBs

        Files are stored directly in `data/` and reused only after their published byte
        count and MD5 match. Downloads stream to a temporary `.part` file and are renamed
        atomically. No file over 5 GiB is accepted.
        """
    )
    return


@app.cell
def _(DATA_DIR, MAX_DOWNLOAD_BYTES):
    import hashlib
    import os as _os_download
    from urllib.request import Request as _DownloadRequest
    from urllib.request import urlopen as _download_urlopen

    def file_md5(path):
        digest = hashlib.md5()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    def download_file(source):
        name = source["name"]
        destination = DATA_DIR / name
        if source["size"] > MAX_DOWNLOAD_BYTES:
            raise ValueError(f"Refusing to download {name}: larger than 5 GiB")
        if destination.exists():
            actual_size = destination.stat().st_size
            actual_md5 = file_md5(destination)
            if actual_size == source["size"] and actual_md5 == source["md5"]:
                return {"file": name, "status": "cached", "bytes": actual_size}
            raise ValueError(
                f"Cached {name} failed size or MD5 verification; delete it and run again"
            )

        temporary = destination.with_suffix(destination.suffix + ".part")
        for attempt in range(1, 4):
            digest = hashlib.md5()
            actual_size = 0
            try:
                request = _DownloadRequest(
                    source["url"],
                    headers={"User-Agent": "li-2026-39630-arrow-converter/1.0"},
                )
                with _download_urlopen(request, timeout=120) as response, temporary.open("wb") as output:
                    while chunk := response.read(1024**2):
                        output.write(chunk)
                        digest.update(chunk)
                        actual_size += len(chunk)
                if actual_size != source["size"] or digest.hexdigest() != source["md5"]:
                    raise IOError(
                        f"Downloaded {name} failed verification: {actual_size:,} bytes, "
                        f"MD5 {digest.hexdigest()}"
                    )
                _os_download.replace(temporary, destination)
                print(f"Downloaded and verified {name}")
                return {"file": name, "status": "downloaded", "bytes": actual_size}
            except Exception as error:
                temporary.unlink(missing_ok=True)
                if attempt == 3:
                    raise RuntimeError(f"Could not download {name}") from error
                print(f"Download attempt {attempt} failed for {name}: {error}; retrying")
        raise AssertionError("unreachable")

    return download_file, file_md5


@app.cell
def _(DATA_DIR, download_file, selected_sources):
    download_records = [download_file(source) for source in selected_sources]
    source_paths = {
        source["name"]: DATA_DIR / source["name"] for source in selected_sources
    }
    return download_records, source_paths


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Parse atoms and recover molecule/strand labels

        Every `ATOM` record is retained, including hydrogens: these are atomistic structures,
        not coarse-grained DNA bead traces. Fixed PDB columns supply atom serial/name,
        residue name/number, and x/y/z in ångströms; coordinates are not transformed.

        The PDBs have blank chain IDs and no `TER` records. A new molecule is inferred when
        the residue type changes between histone and DNA, or when a new residue number is not
        the previous number plus one. This recovers 24 histone chains and two DNA strands.
        Each molecule gets a 1-based `residue_index`; original relative DNA numbers remain in
        `residue_number`. The parser checks 24 histone chains in three repeating sets of eight,
        two equal-length DNA strands, and 493 or 503 nucleotides per strand for the 26- or
        31-bp-linker models respectively.

        `chr` and `coord` are **omitted**. The paper identifies the source DNA as human TP53
        sequence from GenBank EU877045.1:2486–2970, but supplies no reference-assembly mapping;
        the linker insertions also mean the 493/503-bp models are not one contiguous genomic
        interval. PDB DNA numbers are relative model labels, not genomic starts.
        """
    )
    return


@app.cell
def _():
    import re
    from collections import Counter

    import numpy as np
    import pyarrow as pa

    DNA_RESIDUES = frozenset({"DA", "DT", "DG", "DC"})
    AMINO_ACID_RESIDUES = frozenset(
        {
            "ALA", "ARG", "ASN", "ASP", "CYS", "GLN", "GLU", "GLY", "HIS", "ILE",
            "LEU", "LYS", "MET", "PHE", "PRO", "SER", "THR", "TRP", "TYR", "VAL",
        }
    )
    NAME_PATTERN = re.compile(r"(initial|final)_withtail_(26|31)bp_trj([123])\.pdb")

    def parse_pdb(path, expected_dna_length):
        coordinates = []
        atom_serials = []
        atom_names = []
        residue_names = []
        residue_numbers = []
        molecule_ids = []
        molecule_types = []
        residue_indices = []
        molecule_residue_counts = {}
        dna_residue_numbers = {"dna_strand_1": [], "dna_strand_2": []}

        previous_residue_key = None
        previous_residue_number = None
        current_molecule_type = None
        current_molecule_id = None
        current_residue_index = 0
        protein_count = 0
        dna_count = 0

        with path.open("r", encoding="ascii") as lines:
            for line_number, line in enumerate(lines, start=1):
                if line.startswith(("MODEL", "ENDMDL")):
                    raise ValueError(f"{path.name}: expected one unwrapped PDB model")
                if line.startswith("HETATM"):
                    raise ValueError(f"{path.name}: unexpected HETATM record on line {line_number}")
                if not line.startswith("ATOM"):
                    continue
                try:
                    serial = int(line[6:11])
                    atom_name = line[12:16].strip()
                    residue_name = line[17:20].strip()
                    residue_number = int(line[22:26])
                    xyz = (
                        float(line[30:38]),
                        float(line[38:46]),
                        float(line[46:54]),
                    )
                except ValueError as error:
                    raise ValueError(f"Bad ATOM record at {path.name}:{line_number}") from error
                if line[16] != " " or line[21] != " ":
                    raise ValueError(f"Unexpected altloc/chain ID at {path.name}:{line_number}")

                if residue_name in DNA_RESIDUES:
                    molecule_type = "DNA"
                elif residue_name in AMINO_ACID_RESIDUES:
                    molecule_type = "histone"
                else:
                    raise ValueError(
                        f"Unknown residue {residue_name!r} at {path.name}:{line_number}"
                    )

                residue_key = (residue_name, residue_number, line[26])
                if residue_key != previous_residue_key:
                    starts_molecule = (
                        current_molecule_type is None
                        or molecule_type != current_molecule_type
                        or residue_number != previous_residue_number + 1
                    )
                    if starts_molecule:
                        if molecule_type == "DNA":
                            dna_count += 1
                            current_molecule_id = f"dna_strand_{dna_count}"
                        else:
                            protein_count += 1
                            current_molecule_id = f"protein_{protein_count:02d}"
                        current_molecule_type = molecule_type
                        current_residue_index = 0
                        molecule_residue_counts[current_molecule_id] = 0
                    current_residue_index += 1
                    molecule_residue_counts[current_molecule_id] += 1
                    if molecule_type == "DNA":
                        if current_molecule_id not in dna_residue_numbers:
                            raise ValueError(f"{path.name}: more than two DNA strands")
                        dna_residue_numbers[current_molecule_id].append(residue_number)
                    previous_residue_key = residue_key
                    previous_residue_number = residue_number

                coordinates.append(xyz)
                atom_serials.append(serial)
                atom_names.append(atom_name)
                residue_names.append(residue_name)
                residue_numbers.append(residue_number)
                molecule_ids.append(current_molecule_id)
                molecule_types.append(current_molecule_type)
                residue_indices.append(current_residue_index)

        xyz = np.asarray(coordinates, dtype=np.float64)
        if xyz.ndim != 2 or xyz.shape[1] != 3 or not len(xyz):
            raise ValueError(f"{path.name}: no valid ATOM coordinates")
        if not np.isfinite(xyz).all():
            raise ValueError(f"{path.name}: non-finite coordinates")
        if atom_serials != list(range(1, len(atom_serials) + 1)):
            raise ValueError(f"{path.name}: atom serials are not consecutive from one")
        if protein_count != 24 or dna_count != 2 or len(molecule_residue_counts) != 26:
            raise ValueError(
                f"{path.name}: found {protein_count} histone chains and {dna_count} DNA strands"
            )

        protein_lengths = [
            count for name, count in molecule_residue_counts.items() if name.startswith("protein_")
        ]
        if protein_lengths != protein_lengths[:8] * 3:
            raise ValueError(f"{path.name}: histone chains do not repeat across three nucleosomes")
        strand_1 = dna_residue_numbers["dna_strand_1"]
        strand_2 = dna_residue_numbers["dna_strand_2"]
        for strand in (strand_1, strand_2):
            if len(strand) != expected_dna_length:
                raise ValueError(
                    f"{path.name}: DNA strand has {len(strand)} residues, "
                    f"expected {expected_dna_length}"
                )
            if strand != list(range(strand[0], strand[0] + expected_dna_length)):
                raise ValueError(f"{path.name}: DNA residue numbers are not consecutive")
        if strand_1 != strand_2:
            raise ValueError(f"{path.name}: DNA strands use different relative numbering")

        return {
            "xyz": xyz,
            "atom_serial": atom_serials,
            "atom_name": atom_names,
            "residue_name": residue_names,
            "residue_number": residue_numbers,
            "molecule_id": molecule_ids,
            "molecule_type": molecule_types,
            "residue_index": residue_indices,
            "molecule_residue_counts": molecule_residue_counts,
        }

    return AMINO_ACID_RESIDUES, Counter, DNA_RESIDUES, NAME_PATTERN, np, pa, parse_pdb


@app.cell
def _(DATA_DIR, NAME_PATTERN, OUT_DIR, Path, np, pa, parse_pdb, selected_sources, source_paths):
    import os as _os_convert

    def convert_snapshot(source):
        name = source["name"]
        match = NAME_PATTERN.fullmatch(name)
        if match is None:
            raise ValueError(f"Unexpected PDB filename: {name}")
        stage, linker_text, replicate_text = match.groups()
        linker = int(linker_text)
        expected_dna_length = 485 + 2 * (linker - 22)
        parsed = parse_pdb(source_paths[name], expected_dna_length)
        xyz = parsed["xyz"]
        arrays = [
            pa.array(xyz[:, 0], type=pa.float64()),
            pa.array(xyz[:, 1], type=pa.float64()),
            pa.array(xyz[:, 2], type=pa.float64()),
            pa.array(parsed["atom_serial"], type=pa.int64()),
            pa.array(parsed["atom_name"], type=pa.string()),
            pa.array(parsed["residue_name"], type=pa.string()),
            pa.array(parsed["residue_number"], type=pa.int64()),
            pa.array(parsed["molecule_id"], type=pa.string()),
            pa.array(parsed["molecule_type"], type=pa.string()),
            pa.array(parsed["residue_index"], type=pa.int64()),
        ]
        metadata = {
            b"paper_doi": b"10.1038/s41467-026-77871-9",
            b"dataset_doi": b"10.6084/m9.figshare.32372565",
            b"source_file": name.encode(),
            b"source_url": source["url"].encode(),
            b"snapshot": stage.encode(),
            b"linker_length_bp": str(linker).encode(),
            b"replicate": replicate_text.encode(),
            b"coordinate_units": b"angstrom; PDB values unchanged",
            b"contents": b"All ATOM records: 24 histone chains and two DNA strands",
            b"molecule_inference": b"Residue-type transitions and non-+1 residue-number transitions; source has no chain IDs or TER records",
            b"dna_source": b"Human TP53 sequence based on GenBank EU877045.1:2486-2970 with linker insertions",
            b"genomic_coordinates": b"chr/coord omitted: no reference-assembly mapping; PDB DNA residue numbers are relative model labels",
        }
        schema = pa.schema(
            [
                pa.field("x", pa.float64(), nullable=False),
                pa.field("y", pa.float64(), nullable=False),
                pa.field("z", pa.float64(), nullable=False),
                pa.field("atom_serial", pa.int64(), nullable=False),
                pa.field("atom_name", pa.string(), nullable=False),
                pa.field("residue_name", pa.string(), nullable=False),
                pa.field("residue_number", pa.int64(), nullable=False),
                pa.field("molecule_id", pa.string(), nullable=False),
                pa.field("molecule_type", pa.string(), nullable=False),
                pa.field("residue_index", pa.int64(), nullable=False),
            ],
            metadata=metadata,
        )
        table = pa.Table.from_arrays(arrays, schema=schema)
        destination = OUT_DIR / f"{Path(name).stem}.arrow"
        temporary = destination.with_suffix(".arrow.tmp")
        try:
            with pa.ipc.new_file(str(temporary), schema) as writer:
                writer.write_table(table)
            _os_convert.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)

        dna_rows = sum(kind == "DNA" for kind in parsed["molecule_type"])
        return {
            "file": destination.name,
            "path": destination,
            "source": name,
            "stage": stage,
            "linker_bp": linker,
            "replicate": int(replicate_text),
            "rows": table.num_rows,
            "dna_atoms": dna_rows,
            "histone_atoms": table.num_rows - dna_rows,
            "dna_nucleotides_per_strand": expected_dna_length,
            "source_md5": source["md5"],
        }

    conversions = []
    for number, _source_row in enumerate(selected_sources, start=1):
        conversions.append(convert_snapshot(_source_row))
        print(
            f"Converted {number}/{len(selected_sources)}: {conversions[-1]['file']} "
            f"({conversions[-1]['rows']:,} atoms)"
        )
    return (conversions,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Read back and validate

        Each output is opened as an Arrow IPC file and checked for its exact schema, row
        count, consecutive source atom serials, 26 inferred molecules, non-null values, and
        finite coordinates. Ranges below are in ångströms. The output has no `chr` or `coord`
        columns for the reason given above.
        """
    )
    return


@app.cell
def _(conversions, mo, np, pa):
    validation = []
    preview_rows = []
    for result in conversions:
        path = result["path"]
        with pa.memory_map(str(path), "r") as _arrow_source:
            table = pa.ipc.open_file(_arrow_source).read_all()
        expected_types = {
            "x": pa.float64(),
            "y": pa.float64(),
            "z": pa.float64(),
            "atom_serial": pa.int64(),
            "atom_name": pa.string(),
            "residue_name": pa.string(),
            "residue_number": pa.int64(),
            "molecule_id": pa.string(),
            "molecule_type": pa.string(),
            "residue_index": pa.int64(),
        }
        if table.schema.names != list(expected_types):
            raise ValueError(f"Unexpected columns in {path.name}: {table.schema.names}")
        for column, expected_type in expected_types.items():
            if table.schema.field(column).type != expected_type:
                raise TypeError(f"{path.name}: {column} is not {expected_type}")
            if table.schema.field(column).nullable:
                raise TypeError(f"{path.name}: {column} unexpectedly nullable")
            if table[column].null_count:
                raise ValueError(f"{path.name}: null values in {column}")
        if table.num_rows != result["rows"]:
            raise ValueError(f"{path.name}: row count changed after writing")
        if not np.array_equal(
            table["atom_serial"].to_numpy(zero_copy_only=False),
            np.arange(1, table.num_rows + 1, dtype=np.int64),
        ):
            raise ValueError(f"{path.name}: atom serial check failed")
        if len(set(table["molecule_id"].to_pylist())) != 26:
            raise ValueError(f"{path.name}: molecule count changed after writing")
        xyz = np.column_stack(
            [table[axis].to_numpy(zero_copy_only=False) for axis in ("x", "y", "z")]
        )
        if not np.isfinite(xyz).all():
            raise ValueError(f"{path.name}: non-finite output coordinates")
        row = {
            "file": path.name,
            "rows": table.num_rows,
            "DNA atoms": result["dna_atoms"],
            "histone atoms": result["histone_atoms"],
            "nt/strand": result["dna_nucleotides_per_strand"],
            "Arrow MiB": round(path.stat().st_size / 1024**2, 2),
        }
        for axis_index, axis in enumerate(("x", "y", "z")):
            row[f"{axis} range (Å)"] = (
                f"{xyz[:, axis_index].min():.3f} … {xyz[:, axis_index].max():.3f}"
            )
        validation.append(row)
        if not preview_rows:
            preview_rows = table.slice(0, 5).to_pylist()

    print(f"Read back and validated {len(validation)} Arrow IPC files")
    mo.vstack(
        [
            mo.ui.table(validation),
            mo.md("### First five atom rows of the first converted snapshot"),
            mo.ui.table(preview_rows),
        ]
    )
    return (validation,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Trajectory extension notes

        The six XTC files contain coordinates but no atom identities; a future trajectory
        converter should pair each with the matching PDB topology and emit frame/time-specific
        filenames. Native XTC coordinates are nanometres, unlike these ångström PDBs, so its
        unit policy must be explicit. The paper reports coordinates every 100 ps and 40,000
        frames per run. Expanding all six runs would create about 240,000 large Arrow files;
        a documented stride or selected time windows would be more practical than doing so.
        """
    )
    return


if __name__ == "__main__":
    app.run()
