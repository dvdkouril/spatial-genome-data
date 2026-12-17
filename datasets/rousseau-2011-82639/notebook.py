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

    mo.md(
        r"""
        # Rousseau et al. (2011): THP-1 HOXA structures → Arrow

        Convert supplementary file 7 from **“Three-dimensional modeling of chromatin
        structure from interaction frequency data using Markov chain Monte Carlo
        sampling”** ([DOI 10.1186/1471-2105-12-414](https://doi.org/10.1186/1471-2105-12-414)).
        The [PMC archive](https://pmc.ncbi.nlm.nih.gov/articles/PMC3245522/bin/1471-2105-12-414-S7.ZIP)
        contains 501 sampled MCMC5C structures and one maximum-likelihood structure
        of the human HOXA locus in undifferentiated THP-1 cells.

        Every PDB becomes one Apache Arrow IPC file for uchimata. Coordinates remain
        in their published, unspecified units. Each of the 41 rows receives `chr7`
        and the genomic position supplied by the archive's bead map.
        """
    )
    return (mo,)


@app.cell
def _():
    from pathlib import Path

    BASE_DIR = Path(__file__).resolve().parent
    DATA_DIR = BASE_DIR / "data"
    OUT_DIR = BASE_DIR / "out"
    DATA_DIR.mkdir(exist_ok=True)
    OUT_DIR.mkdir(exist_ok=True)

    ARCHIVE_NAME = "1471-2105-12-414-S7.ZIP"
    # The PMC endpoint can serve a CAPTCHA, so use the publisher's byte-identical file.
    ARCHIVE_URL = (
        "https://static-content.springer.com/esm/"
        "art%3A10.1186%2F1471-2105-12-414/MediaObjects/"
        "12859_2011_4879_MOESM7_ESM.ZIP"
    )
    EXPECTED_BYTES = 544_177
    EXPECTED_SHA256 = "c7ba6f8142183f8aa578000ea5a11913de20602099a7af954e1858d1c6ab7c0a"

    # None converts all 502 PDBs. A small integer converts the best structure first,
    # followed by structure_0000, structure_0001, and so on.
    MAX_STRUCTURES = None
    return (
        ARCHIVE_NAME,
        ARCHIVE_URL,
        BASE_DIR,
        DATA_DIR,
        EXPECTED_BYTES,
        EXPECTED_SHA256,
        MAX_STRUCTURES,
        OUT_DIR,
        Path,
    )


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Download and verify the supplement

        Only the 544,177-byte (about 532 KiB) ZIP is needed. Existing downloads are
        reused after checking their size and SHA-256; new downloads are written
        atomically. The ZIP also contains a PyMOL session and HOXA gene annotations,
        but those are not additional coordinate models.
        """
    )
    return


@app.cell
def _():
    import hashlib
    import os
    import shutil
    from urllib.request import Request, urlopen

    def file_sha256(path):
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            while chunk := stream.read(1024**2):
                digest.update(chunk)
        return digest.hexdigest()

    def download_archive(url, destination, expected_bytes, expected_sha256):
        if destination.exists():
            actual_bytes = destination.stat().st_size
            actual_sha256 = file_sha256(destination)
            if actual_bytes != expected_bytes or actual_sha256 != expected_sha256:
                raise ValueError(
                    f"Cached {destination} failed validation "
                    f"({actual_bytes:,} bytes, SHA-256 {actual_sha256}); delete it and rerun."
                )
            return "cached"

        request = Request(url, headers={"User-Agent": "rousseau-2011-arrow-converter/1.0"})
        temporary = destination.with_suffix(destination.suffix + ".part")
        try:
            with urlopen(request, timeout=90) as response:
                content_length = response.headers.get("Content-Length")
                if content_length is not None and int(content_length) != expected_bytes:
                    raise ValueError(
                        f"Remote size changed: {content_length} bytes; expected {expected_bytes}"
                    )
                with temporary.open("wb") as output:
                    shutil.copyfileobj(response, output)
            actual_bytes = temporary.stat().st_size
            actual_sha256 = file_sha256(temporary)
            if actual_bytes != expected_bytes or actual_sha256 != expected_sha256:
                raise ValueError(
                    f"Downloaded archive failed validation ({actual_bytes:,} bytes, "
                    f"SHA-256 {actual_sha256})"
                )
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return "downloaded"

    return (download_archive,)


@app.cell
def _(
    ARCHIVE_NAME,
    ARCHIVE_URL,
    DATA_DIR,
    EXPECTED_BYTES,
    EXPECTED_SHA256,
    download_archive,
):
    archive_path = DATA_DIR / ARCHIVE_NAME
    download_status = download_archive(
        ARCHIVE_URL, archive_path, EXPECTED_BYTES, EXPECTED_SHA256
    )
    print(f"{download_status}: {archive_path.name} ({EXPECTED_BYTES:,} bytes)")
    return archive_path, download_status


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Read the bead map and discover structures

        `genomicPositionMap_THP-1_undiff.txt` joins bead numbers 1–41 to one genomic
        position per bead (27,079,118–27,220,563 bp). The paper identifies this as the
        HOXA region of human chromosome 7. The deposit does not name a genome assembly;
        the positions and supplied HOXA transcription sites are consistent with the
        hg18/GRCh36-era locus, not hg19. No fragment boundaries are available, so `coord`
        is the supplied single position rather than an inferred interval endpoint.

        The ZIP has every numbered PDB from `structure_0000.pdb` through
        `structure_0500.pdb`, plus `best_structure_THP-1_undiff.pdb`. macOS metadata and
        the annotated `.pse` session are ignored.
        """
    )
    return


@app.cell
def _():
    import re
    import zipfile

    MAP_MEMBER = "THP-1_undiff_ensemble/genomicPositionMap_THP-1_undiff.txt"
    BEST_MEMBER = "THP-1_undiff_ensemble/best_structure_THP-1_undiff.pdb"
    NUMBERED_PATTERN = re.compile(
        r"^THP-1_undiff_ensemble/structure_(\d{4})\.pdb$"
    )

    def open_and_check_archive(path):
        archive = zipfile.ZipFile(path)
        corrupt_member = archive.testzip()
        if corrupt_member is not None:
            archive.close()
            raise ValueError(f"CRC check failed for ZIP member {corrupt_member}")
        return archive

    def read_bead_map(archive):
        rows = archive.read(MAP_MEMBER).decode("ascii").splitlines()
        bead_to_coord = {}
        for row_number, row in enumerate(rows, start=1):
            fields = row.split()
            if len(fields) != 2:
                raise ValueError(f"Bad bead-map row {row_number}: {row!r}")
            bead_id, coord = int(fields[0]), int(fields[1])
            if bead_id in bead_to_coord:
                raise ValueError(f"Duplicate bead {bead_id} in {MAP_MEMBER}")
            bead_to_coord[bead_id] = coord
        if sorted(bead_to_coord) != list(range(1, 42)):
            raise ValueError("Expected bead map keys 1 through 41")
        positions = [bead_to_coord[bead_id] for bead_id in range(1, 42)]
        if any(end <= start for start, end in zip(positions, positions[1:])):
            raise ValueError("Genomic positions are not strictly increasing")
        return bead_to_coord

    def discover_models(archive):
        numbered = {}
        for name in archive.namelist():
            match = NUMBERED_PATTERN.fullmatch(name)
            if match is not None:
                numbered[int(match.group(1))] = name
        expected_indexes = set(range(501))
        if set(numbered) != expected_indexes:
            missing = sorted(expected_indexes - set(numbered))
            extra = sorted(set(numbered) - expected_indexes)
            raise ValueError(f"Unexpected numbered PDB set; missing={missing}, extra={extra}")
        if BEST_MEMBER not in archive.namelist():
            raise ValueError(f"Missing {BEST_MEMBER}")
        # Put the useful maximum-likelihood model first for MAX_STRUCTURES=1 runs.
        return [BEST_MEMBER] + [numbered[index] for index in range(501)]

    return BEST_MEMBER, MAP_MEMBER, discover_models, open_and_check_archive, read_bead_map


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Convert PDB atoms to Arrow

        Fixed-width PDB fields supply atom serials and `x`, `y`, `z`. Serial numbers
        are checked against the bead map, then rows stay in serial/genomic order.
        `C`, `LIG`, and chain `A` are placeholders and are not copied. `CONECT` records
        must link consecutive beads. The PDB `COMPND` index and provenance are retained
        as Arrow schema metadata; the five table columns are `x`, `y`, `z`, `chr`, `coord`.
        """
    )
    return


@app.cell
def _(BEST_MEMBER, OUT_DIR, Path):
    import math
    import re as pdb_re

    import numpy as np
    import pyarrow as pa

    def convert_model(archive, member, bead_to_coord):
        text = archive.read(member).decode("ascii")
        lines = text.splitlines()
        header = next((line for line in lines if line.startswith("COMPND")), "")
        index_match = pdb_re.search(r"\bINDEX=\s*(\d+)", header)
        if index_match is None:
            raise ValueError(f"Missing COMPND INDEX in {member}")
        model_index = int(index_match.group(1))

        atom_lines = [line for line in lines if line.startswith("ATOM  ")]
        if any(line.startswith("HETATM") for line in lines):
            raise ValueError(f"Unexpected HETATM records in {member}")
        bead_ids = [int(line[6:11]) for line in atom_lines]
        if bead_ids != list(range(1, 42)):
            raise ValueError(f"Expected atom serials 1 through 41 in {member}")
        connections = [
            tuple(int(field) for field in line.split()[1:])
            for line in lines
            if line.startswith("CONECT")
        ]
        if connections != [(bead, bead + 1) for bead in range(1, 41)]:
            raise ValueError(f"Unexpected bead connectivity in {member}")

        xyz = [[float(line[start:end]) for line in atom_lines] for start, end in (
            (30, 38), (38, 46), (46, 54)
        )]
        if not all(math.isfinite(value) for axis in xyz for value in axis):
            raise ValueError(f"Non-finite coordinate in {member}")
        genomic_positions = [bead_to_coord[bead_id] for bead_id in bead_ids]
        is_best = member == BEST_MEMBER
        filename_index = None if is_best else int(Path(member).stem.split("_")[-1])
        if not is_best and model_index != filename_index:
            raise ValueError(f"COMPND INDEX and filename disagree in {member}")

        metadata = {
            b"paper_doi": b"10.1186/1471-2105-12-414",
            b"source_archive": b"1471-2105-12-414-S7.ZIP",
            b"source_member": member.encode(),
            b"model_index": str(model_index).encode(),
            b"model_kind": b"maximum_likelihood" if is_best else b"mcmc_sample",
            b"chromosome": b"chr7",
            b"genome_assembly": b"not stated; positions consistent with hg18/GRCh36",
            b"coordinate_units": b"unspecified; raw PDB ATOM coordinates",
            b"coord_semantics": b"one published genomic position per bead; intervals unavailable",
        }
        schema = pa.schema(
            [
                pa.field("x", pa.float64(), nullable=False),
                pa.field("y", pa.float64(), nullable=False),
                pa.field("z", pa.float64(), nullable=False),
                pa.field("chr", pa.string(), nullable=False),
                pa.field("coord", pa.int64(), nullable=False),
            ],
            metadata=metadata,
        )
        table = pa.Table.from_arrays(
            [pa.array(axis, type=pa.float64()) for axis in xyz]
            + [
                pa.array(["chr7"] * len(atom_lines), type=pa.string()),
                pa.array(genomic_positions, type=pa.int64()),
            ],
            schema=schema,
        )

        destination = OUT_DIR / f"{Path(member).stem}.arrow"
        temporary = destination.with_suffix(".arrow.tmp")
        try:
            with pa.ipc.new_file(str(temporary), table.schema) as writer:
                writer.write_table(table)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
        return {
            "file": destination.name,
            "path": destination,
            "source_member": member,
            "model_index": model_index,
            "model_kind": metadata[b"model_kind"].decode(),
            "rows": table.num_rows,
        }

    return convert_model, np, pa


@app.cell
def _(
    MAX_STRUCTURES,
    archive_path,
    convert_model,
    discover_models,
    open_and_check_archive,
    read_bead_map,
):
    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")

    with open_and_check_archive(archive_path) as archive:
        bead_to_coord = read_bead_map(archive)
        all_models = discover_models(archive)
        selected_models = (
            all_models if MAX_STRUCTURES is None else all_models[:MAX_STRUCTURES]
        )
        conversions = [
            convert_model(archive, member, bead_to_coord) for member in selected_models
        ]
    print(
        f"Converted {len(conversions)} of {len(all_models)} structures "
        f"(MAX_STRUCTURES={MAX_STRUCTURES!r})"
    )
    return all_models, bead_to_coord, conversions, selected_models


@app.cell
def _(conversions, mo):
    mo.vstack(
        [
            mo.md(f"### Wrote {len(conversions)} Arrow files"),
            mo.ui.table(
                [
                    {key: str(value) for key, value in record.items() if key != "path"}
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
        ## Read back and validate the outputs

        Check the IPC schema, row count, chromosome, genomic positions, finite coordinates,
        and model metadata for every selected file. The summary reports coordinate ranges
        across all converted structures without rescaling any values.
        """
    )
    return


@app.cell
def _(bead_to_coord, conversions, np, pa):
    expected_types = {
        "x": pa.float64(),
        "y": pa.float64(),
        "z": pa.float64(),
        "chr": pa.string(),
        "coord": pa.int64(),
    }
    validation = []
    first_rows = None
    for record in conversions:
        path = record["path"]
        with pa.ipc.open_file(str(path)) as reader:
            table = reader.read_all()
        if table.column_names != list(expected_types):
            raise ValueError(f"Unexpected columns in {path.name}: {table.column_names}")
        for column, expected_type in expected_types.items():
            if table.schema.field(column).type != expected_type:
                raise TypeError(f"{path.name}: {column} is not {expected_type}")
        if table.num_rows != 41 or table.num_rows != record["rows"]:
            raise ValueError(f"Wrong row count in {path.name}")
        if table["chr"].to_pylist() != ["chr7"] * 41:
            raise ValueError(f"Wrong chromosome labels in {path.name}")
        expected_coords = [bead_to_coord[bead] for bead in range(1, 42)]
        if table["coord"].to_pylist() != expected_coords:
            raise ValueError(f"Genomic map mismatch in {path.name}")
        metadata = table.schema.metadata
        if metadata[b"source_member"].decode() != record["source_member"]:
            raise ValueError(f"Source metadata mismatch in {path.name}")
        if int(metadata[b"model_index"]) != record["model_index"]:
            raise ValueError(f"Model index mismatch in {path.name}")

        row = {
            "file": path.name,
            "rows": table.num_rows,
            "model_index": record["model_index"],
            "model_kind": record["model_kind"],
        }
        for axis in ("x", "y", "z"):
            values = table[axis].to_numpy(zero_copy_only=False)
            if not np.isfinite(values).all():
                raise ValueError(f"Non-finite {axis} coordinates in {path.name}")
            row[f"{axis}_min"] = float(values.min())
            row[f"{axis}_max"] = float(values.max())
        validation.append(row)
        if first_rows is None:
            first_rows = table.slice(0, 3).to_pylist()

    global_ranges = {
        axis: (
            min(row[f"{axis}_min"] for row in validation),
            max(row[f"{axis}_max"] for row in validation),
        )
        for axis in ("x", "y", "z")
    } if validation else {}
    output_size = sum(record["path"].stat().st_size for record in conversions)
    print(f"Validated {len(validation)} files; {sum(row['rows'] for row in validation):,} rows total")
    print(f"Output size: {output_size:,} bytes; coordinate ranges: {global_ranges}")
    print("First three rows of the first selected structure:", first_rows)
    return first_rows, global_ranges, output_size, validation


@app.cell
def _(conversions, global_ranges, mo, output_size, validation):
    if conversions:
        ranges = "; ".join(
            f"{axis}={bounds[0]:.3f}…{bounds[1]:.3f}"
            for axis, bounds in global_ranges.items()
        )
        summary = (
            f"Validated **{len(validation)}** structures, all with **41 rows**, "
            f"`chr7`, and all 41 mapped genomic positions. Global ranges: {ranges}. "
            f"Arrow files total **{output_size:,} bytes**."
        )
    else:
        summary = "No structures selected; set `MAX_STRUCTURES` to a positive integer or `None`."
    mo.vstack([mo.md(summary), mo.ui.table(validation)])
    return


@app.cell
def _(mo):
    mo.md(
        r"""
        ### Interpretation notes

        - All 502 published PDBs are converted, including early MCMC samples; no filtering
          by likelihood or visual compactness is applied. `structure_0000.pdb` is an early,
          nearly collapsed sample and is not representative of the best model.
        - The assembly is not explicitly declared. Legacy positions are preserved exactly;
          confirm/lift over the assembly before combining them with modern annotations.
        - Coordinate units are unspecified in the deposit and PDB headers. The raw values
          are intentional; conventional PDB angstrom units should not be assumed.
        - The `.pse` file is a PyMOL visualization session, not a 503rd coordinate model.
        """
    )
    return


if __name__ == "__main__":
    app.run()
