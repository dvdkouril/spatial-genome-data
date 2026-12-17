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
        """
        # THP-1 differentiated HOXA structures → Arrow

        Convert Additional file 8 from Rousseau *et al.* (2011),
        **Three-dimensional modeling of chromatin structure from interaction
        frequency data using Markov chain Monte Carlo sampling**, DOI
        [10.1186/1471-2105-12-414](https://doi.org/10.1186/1471-2105-12-414).

        The supplement contains 501 numbered MCMC5C ensemble models and one
        best-structure model for the human HOXA locus in differentiated THP-1
        cells. Every model has 41 beads. The accompanying position map links
        the PDB atom serials to genomic positions on `chr7`.
        """
    )
    return (mo,)


@app.cell
def _():
    from pathlib import Path

    import numpy as np
    import pyarrow as pa

    BASE_DIR = Path(__file__).resolve().parent
    DATA_DIR = BASE_DIR / "data"
    OUT_DIR = BASE_DIR / "out"

    # Set to a small non-negative integer for a quick run; None converts all 502.
    MAX_STRUCTURES = None

    ARCHIVE_NAME = "1471-2105-12-414-S8.ZIP"
    SOURCE_URL = (
        "https://pmc.ncbi.nlm.nih.gov/articles/instance/3245522/bin/"
        "1471-2105-12-414-S8.ZIP?download=1"
    )
    EXPECTED_ARCHIVE_BYTES = 540_735
    EXPECTED_ARCHIVE_SHA256 = (
        "b7fe3044a88a1bb5246ca818d48fe0771aa1b4cec9eb51781798504f3d6a099a"
    )
    MAX_DOWNLOAD_BYTES = 5 * 1024**3
    MAP_MEMBER = "THP-1_diff_ensemble/genomicPositionMap_THP-1_diff.txt"

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    return (
        ARCHIVE_NAME,
        DATA_DIR,
        EXPECTED_ARCHIVE_BYTES,
        EXPECTED_ARCHIVE_SHA256,
        MAP_MEMBER,
        MAX_DOWNLOAD_BYTES,
        MAX_STRUCTURES,
        OUT_DIR,
        SOURCE_URL,
        np,
        pa,
    )


@app.cell
def _(mo):
    mo.md(
        """
        ## Download and cache the supplement

        PMC lists the ZIP as 540,735 bytes. The newer `/articles/PMC3245522/bin/`
        link currently returns 404, so this notebook uses PMC's equivalent
        `/articles/instance/3245522/bin/` download route. That route presents the
        same proof-of-work page an interactive browser receives: find a nonce whose
        SHA-256 hash starts with the requested zeroes, then return it in the
        `cloudpmc-viewer-pow` cookie. No browser automation or third-party package
        is needed. If PMC changes this mechanism, manually downloading Additional
        file 8 into `data/` under the expected filename also works.

        A valid cached archive is reused. Downloads are size-checked and saved via
        a temporary file.
        """
    )
    return


@app.cell
def _(
    ARCHIVE_NAME,
    DATA_DIR,
    EXPECTED_ARCHIVE_BYTES,
    EXPECTED_ARCHIVE_SHA256,
    MAX_DOWNLOAD_BYTES,
    SOURCE_URL,
):
    import hashlib
    import re
    import urllib.request

    def fetch(url, cookie=None):
        headers = {"User-Agent": "curl/8.0"}
        if cookie is not None:
            headers["Cookie"] = cookie
        request = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(request, timeout=120) as response:
            content_length = response.headers.get("Content-Length")
            if content_length is not None and int(content_length) > MAX_DOWNLOAD_BYTES:
                raise ValueError("Refusing a response larger than the 5 GiB limit")
            payload = response.read(MAX_DOWNLOAD_BYTES + 1)
        if len(payload) > MAX_DOWNLOAD_BYTES:
            raise ValueError("Response exceeded the 5 GiB download limit")
        return payload

    def archive_digest(path):
        digest = hashlib.sha256()
        with path.open("rb") as source:
            for chunk in iter(lambda: source.read(1024**2), b""):
                digest.update(chunk)
        return digest.hexdigest()

    if EXPECTED_ARCHIVE_BYTES > MAX_DOWNLOAD_BYTES:
        raise ValueError("Expected archive is larger than the allowed download size")

    archive_path = DATA_DIR / ARCHIVE_NAME
    if (
        archive_path.exists()
        and archive_path.stat().st_size == EXPECTED_ARCHIVE_BYTES
        and archive_digest(archive_path) == EXPECTED_ARCHIVE_SHA256
    ):
        print(f"Using cached {archive_path.name} ({EXPECTED_ARCHIVE_BYTES:,} bytes)")
    else:
        payload = fetch(SOURCE_URL)

        # A direct ZIP response needs no challenge; otherwise reproduce PMC's
        # documented browser proof-of-work step from its download page.
        if not payload.startswith(b"PK\x03\x04"):
            page = payload.decode("utf-8", errors="replace")
            challenge_match = re.search(r'const POW_CHALLENGE = "([^"]+)"', page)
            difficulty_match = re.search(r'const POW_DIFFICULTY = "(\d+)"', page)
            if challenge_match is None or difficulty_match is None:
                raise RuntimeError(
                    "PMC returned neither a ZIP nor its proof-of-work page. "
                    f"Download {ARCHIVE_NAME} manually into {DATA_DIR}. "
                    f"Response begins: {page[:200]!r}"
                )
            challenge = challenge_match.group(1)
            difficulty = int(difficulty_match.group(1))
            nonce = 0
            prefix = "0" * difficulty
            while True:
                candidate = hashlib.sha256(f"{challenge}{nonce}".encode()).hexdigest()
                if candidate.startswith(prefix):
                    break
                nonce += 1
            print(f"Solved PMC download challenge (difficulty {difficulty})")
            payload = fetch(
                SOURCE_URL, cookie=f"cloudpmc-viewer-pow={challenge},{nonce}"
            )

        if not payload.startswith(b"PK\x03\x04"):
            raise RuntimeError("PMC download did not produce a ZIP archive")
        if len(payload) != EXPECTED_ARCHIVE_BYTES:
            raise ValueError(
                f"Unexpected archive size: {len(payload):,}; "
                f"expected {EXPECTED_ARCHIVE_BYTES:,} bytes"
            )
        if hashlib.sha256(payload).hexdigest() != EXPECTED_ARCHIVE_SHA256:
            raise ValueError("Archive SHA-256 does not match the inspected supplement")

        _temporary = archive_path.with_name(archive_path.name + ".part")
        _temporary.write_bytes(payload)
        _temporary.replace(archive_path)
        print(f"Downloaded {archive_path.name} ({len(payload):,} bytes)")

    return (archive_path,)


@app.cell
def _(mo):
    mo.md(
        """
        ## Inspect the archive and genomic map

        PDB files are read directly from the ZIP; PyMOL sessions, feature labels,
        and macOS metadata are not needed. `genomicPositionMap_THP-1_diff.txt`
        contains `atom_serial<TAB>genomic_position` rows without a header. The
        map's single published positions are used as `coord`; no fixed bead size
        or fragment intervals are inferred.
        """
    )
    return


@app.cell
def _(MAP_MEMBER, archive_path):
    from zipfile import ZipFile as _ZipFile

    with _ZipFile(archive_path) as _archive:
        bad_member = _archive.testzip()
        if bad_member is not None:
            raise ValueError(f"CRC check failed for ZIP member {bad_member}")

        names = _archive.namelist()
        all_structure_members = sorted(
            (name for name in names if name.lower().endswith(".pdb")),
            key=lambda name: (name.rsplit("/", 1)[-1].startswith("best_"), name),
        )
        map_text = _archive.read(MAP_MEMBER).decode("ascii")

    position_map = {}
    for line_number, line in enumerate(map_text.splitlines(), start=1):
        if not line.strip():
            continue
        fields = line.split()
        if len(fields) != 2:
            raise ValueError(f"Unexpected map row {line_number}: {line!r}")
        serial, position = int(fields[0]), int(fields[1])
        if serial in position_map:
            raise ValueError(f"Duplicate atom serial {serial} in genomic map")
        position_map[serial] = position

    output_stems = [name.rsplit("/", 1)[-1][:-4] for name in all_structure_members]
    if len(set(output_stems)) != len(output_stems):
        raise ValueError("PDB filenames do not produce unique output names")

    print(
        f"ZIP members: {len(names)}; PDB models: {len(all_structure_members)}; "
        f"mapped beads: {len(position_map)}"
    )
    print(
        f"Genomic positions: {min(position_map.values()):,}–"
        f"{max(position_map.values()):,} bp"
    )
    print(f"First model: {all_structure_members[0]}")
    print(f"Last model: {all_structure_members[-1]}")
    return all_structure_members, position_map


@app.cell
def _(mo):
    mo.md(
        """
        ## Convert one PDB model per Arrow IPC file

        Standard PDB fixed-width fields supply the atom serial and the `x`, `y`,
        `z` values. Atom serials, not row numbers alone, are the join keys to the
        genomic map. Rows retain their published PDB order. Coordinates are kept
        exactly as published and cast to float64; `chr` is string and `coord` is
        int64. `structure_0000` through `structure_0500` and the best structure
        are all included when `MAX_STRUCTURES` is `None`.
        """
    )
    return


@app.cell
def _(
    MAX_STRUCTURES,
    OUT_DIR,
    all_structure_members,
    archive_path,
    np,
    pa,
    position_map,
):
    from zipfile import ZipFile as _ZipFile

    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")
    selected_members = all_structure_members[:MAX_STRUCTURES]

    def pdb_to_table(pdb_bytes, member_name):
        records = []
        for line in pdb_bytes.decode("utf-8").splitlines():
            if line.startswith("ATOM"):
                records.append(
                    (
                        int(line[6:11]),
                        float(line[30:38]),
                        float(line[38:46]),
                        float(line[46:54]),
                    )
                )

        atom_order = [record[0] for record in records]
        if not records:
            raise ValueError(f"No ATOM records in {member_name}")
        if len(atom_order) != len(set(atom_order)):
            raise ValueError(f"Duplicate ATOM serials in {member_name}")
        if set(atom_order) != set(position_map):
            raise ValueError(f"ATOM serials and genomic map differ in {member_name}")

        xyz = np.asarray([record[1:] for record in records], dtype=np.float64)
        if not np.isfinite(xyz).all():
            raise ValueError(f"Non-finite coordinates in {member_name}")
        chromosomes = ["chr7"] * len(records)
        coordinates = [position_map[serial] for serial in atom_order]
        return pa.Table.from_arrays(
            [
                pa.array(xyz[:, axis], type=pa.float64()) for axis in range(3)
            ]
            + [
                pa.array(chromosomes, type=pa.string()),
                pa.array(coordinates, type=pa.int64()),
            ],
            names=["x", "y", "z", "chr", "coord"],
        )

    written_files = []
    with _ZipFile(archive_path) as _archive:
        for index, member_name in enumerate(selected_members, start=1):
            _table = pdb_to_table(_archive.read(member_name), member_name)
            stem = member_name.rsplit("/", 1)[-1][:-4]
            destination = OUT_DIR / f"{stem}.arrow"
            _temporary = destination.with_name(destination.name + ".tmp")
            with _temporary.open("wb") as sink:
                with pa.ipc.new_file(sink, _table.schema) as writer:
                    writer.write_table(_table)
            _temporary.replace(destination)
            written_files.append(destination)
            if index % 50 == 0 or index == len(selected_members):
                print(f"Converted {index}/{len(selected_members)}: {destination.name}")

    if not selected_members:
        print("No models selected; set MAX_STRUCTURES to None or a positive integer")
    return (written_files,)


@app.cell
def _(mo, np, pa, written_files):
    expected_schema = pa.schema(
        [
            ("x", pa.float64()),
            ("y", pa.float64()),
            ("z", pa.float64()),
            ("chr", pa.string()),
            ("coord", pa.int64()),
        ]
    )
    verification = []
    first_rows = None

    for path in written_files:
        with pa.ipc.open_file(path) as reader:
            _table = reader.read_all()
        if not _table.schema.equals(expected_schema):
            raise ValueError(f"Unexpected schema in {path.name}: {_table.schema}")
        if _table.num_rows == 0:
            raise ValueError(f"Empty Arrow output: {path.name}")
        if set(_table["chr"].to_pylist()) != {"chr7"}:
            raise ValueError(f"Unexpected chromosome labels in {path.name}")

        record = {"file": path.name, "rows": _table.num_rows}
        for axis in ("x", "y", "z"):
            values = np.asarray(_table[axis].to_pylist(), dtype=np.float64)
            if not np.isfinite(values).all():
                raise ValueError(f"Non-finite {axis} values in {path.name}")
            record[axis] = (float(values.min()), float(values.max()))
        genomic_positions = _table["coord"].to_pylist()
        record["coord"] = (min(genomic_positions), max(genomic_positions))
        verification.append(record)
        if first_rows is None:
            first_rows = _table.slice(0, 3).to_pylist()

    if verification:
        row_counts = sorted({record["rows"] for record in verification})
        coordinate_summary = {
            axis: (
                min(record[axis][0] for record in verification),
                max(record[axis][1] for record in verification),
            )
            for axis in ("x", "y", "z")
        }
        genomic_summary = (
            min(record["coord"][0] for record in verification),
            max(record["coord"][1] for record in verification),
        )
        summary = {
            "structures": len(verification),
            "total_rows": sum(record["rows"] for record in verification),
            "rows_per_structure": row_counts,
            "coordinate_ranges": coordinate_summary,
            "genomic_range_bp": genomic_summary,
            "chromosomes": ["chr7"],
        }
        print("Arrow output summary:", summary)
        print("First three rows of the first output:", first_rows)
        print("First output range:", verification[0])
        if len(verification) > 1:
            print("Last output range:", verification[-1])

        mo.md(
            f"""
            ## Arrow output check

            Wrote **{len(verification):,} Arrow IPC files** with
            **{sum(record['rows'] for record in verification):,} total rows**.
            Rows per file: `{row_counts}`; all have the required five-column schema
            and `chr = chr7`.

            | Axis | Minimum | Maximum |
            |---|---:|---:|
            """
            + "\n".join(
                f"| {axis} | {coordinate_summary[axis][0]:.3f} | "
                f"{coordinate_summary[axis][1]:.3f} |"
                for axis in ("x", "y", "z")
            )
            + f"\n\n`coord` spans **{genomic_summary[0]:,}–{genomic_summary[1]:,} bp**. "
            "The first three rows and per-file extrema are also printed above."
        )
    else:
        mo.md("## Arrow output check\n\nNo files were selected for conversion.")
    return (verification,)


@app.cell
def _(mo):
    mo.md(
        """
        ## Interpretation notes

        - The paper identifies the human HOXA locus on chromosome 7, so `chr7` is
          supplied from study metadata. Neither the PDB files nor the map declare
          a genome assembly; these positions should not be silently treated as
          GRCh38 coordinates.
        - The map gives one position per modeled fragment, not start/end intervals.
          Its positions are copied to `coord` as the published bead locations;
          bead spacing is variable rather than a fixed-bp resolution.
        - Coordinate units are undeclared model-space units. Despite the PDB
          container, no ångström conversion or other rescaling is applied.
        - `LIG`, chain `A`, atom name `C`, occupancy, and B-factor are placeholders.
          `structure_0000` is the numbered run's initial/near-collapsed model and is
          retained because it is part of the deposit.
        """
    )
    return


if __name__ == "__main__":
    app.run()
