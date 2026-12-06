# /// script
# requires-python = ">=3.12"
# dependencies = ["marimo", "pyarrow"]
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
        # Rousseau et al. (2011): the HB-1119 HoxA ensemble

        Convert supplementary archive 4 from
        [“MCMC5C: a Bayesian framework for the analysis of 3D chromatin structure”](https://doi.org/10.1186/1471-2105-12-414)
        into one Apache Arrow IPC file per PDB structure. These are 41-bead MCMC5C models
        of the human HoxA locus in the MLL-ENL fusion cell line HB-1119, based on 5C data.

        The original PMC `/bin/1471-2105-12-414-S4.ZIP` URL no longer serves the file, so
        this notebook downloads the same supplementary archive from the publisher's static
        content service. Coordinates are retained exactly as published; no physical unit or
        coordinate transformation is assumed.
        """
    )
    return


@app.cell
def _():
    from pathlib import Path as _Path

    BASE_DIR = _Path(__file__).resolve().parent
    DATA_DIR = BASE_DIR / "data"
    OUT_DIR = BASE_DIR / "out"
    DATA_DIR.mkdir(exist_ok=True)
    OUT_DIR.mkdir(exist_ok=True)

    ARCHIVE_NAME = "1471-2105-12-414-S4.ZIP"
    ARCHIVE_URL = (
        "https://static-content.springer.com/esm/"
        "art%3A10.1186%2F1471-2105-12-414/MediaObjects/"
        "12859_2011_4879_MOESM4_ESM.ZIP"
    )
    EXPECTED_ARCHIVE_SIZE = 526_250
    EXPECTED_ARCHIVE_SHA256 = (
        "9775d35893e9340511c3343831dc6e030bb923d71253fe53b75f4ed5fd6e13c5"
    )

    # None converts all 502 PDBs. Set a small integer for a quick trial.
    MAX_STRUCTURES = None
    return (
        ARCHIVE_NAME,
        ARCHIVE_URL,
        BASE_DIR,
        DATA_DIR,
        EXPECTED_ARCHIVE_SHA256,
        EXPECTED_ARCHIVE_SIZE,
        MAX_STRUCTURES,
        OUT_DIR,
    )


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Download and inventory the archive

        The 526,250-byte ZIP is reused when present. A size and SHA-256 check prevents an
        HTML error page or incomplete download from being mistaken for the supplement.
        """
    )
    return


@app.cell
def _():
    import hashlib
    import os
    import shutil
    from urllib.request import Request, urlopen

    def download_file(url, destination, expected_size, expected_sha256):
        if destination.exists():
            if destination.stat().st_size != expected_size:
                raise ValueError(f"Cached {destination} has an unexpected size")
            digest = hashlib.sha256(destination.read_bytes()).hexdigest()
            if digest != expected_sha256:
                raise ValueError(f"Cached {destination} has an unexpected SHA-256")
            return "cached"

        request = Request(url, headers={"User-Agent": "rousseau-2011-arrow-converter/1.0"})
        temporary = destination.with_suffix(destination.suffix + ".part")
        try:
            with urlopen(request, timeout=60) as response, temporary.open("wb") as output:
                shutil.copyfileobj(response, output)
            if temporary.stat().st_size != expected_size:
                raise ValueError(f"Downloaded {destination.name} has an unexpected size")
            digest = hashlib.sha256(temporary.read_bytes()).hexdigest()
            if digest != expected_sha256:
                raise ValueError(f"Downloaded {destination.name} has an unexpected SHA-256")
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return "downloaded"

    return (download_file,)


@app.cell
def _(
    ARCHIVE_NAME,
    ARCHIVE_URL,
    DATA_DIR,
    EXPECTED_ARCHIVE_SHA256,
    EXPECTED_ARCHIVE_SIZE,
    download_file,
):
    archive_path = DATA_DIR / ARCHIVE_NAME
    download_status = download_file(
        ARCHIVE_URL, archive_path, EXPECTED_ARCHIVE_SIZE, EXPECTED_ARCHIVE_SHA256
    )
    print(f"{archive_path.name}: {download_status} ({archive_path.stat().st_size:,} bytes)")
    return (archive_path,)


@app.cell
def _(archive_path):
    import re as _re
    from zipfile import ZipFile as _InventoryZipFile

    ENSEMBLE_PREFIX = "HB-1119_ensemble/"
    BEST_MEMBER = ENSEMBLE_PREFIX + "best_structure_HB1119.pdb"
    MAP_MEMBER = ENSEMBLE_PREFIX + "genomicPositionMap_HB1119.txt"
    PSE_MEMBER = ENSEMBLE_PREFIX + "gold_standard_HB1119.pse"

    with _InventoryZipFile(archive_path) as archive:
        names = archive.namelist()
        numbered_members = sorted(
            name
            for name in names
            if _re.fullmatch(rf"{ENSEMBLE_PREFIX}structure_\d{{4}}\.pdb", name)
        )
        required = {BEST_MEMBER, MAP_MEMBER, PSE_MEMBER}
        if not required.issubset(names):
            raise ValueError(f"Archive is missing required members: {required - set(names)}")
        if len(numbered_members) != 501:
            raise ValueError(f"Expected 501 numbered PDBs, found {len(numbered_members)}")
        bad_member = archive.testzip()
        if bad_member is not None:
            raise ValueError(f"Corrupt ZIP member: {bad_member}")

    # Put the best/gold-standard model first so a small MAX_STRUCTURES trial is useful.
    pdb_members = [BEST_MEMBER, *numbered_members]
    inventory = {
        "zip_entries": len(names),
        "numbered_pdbs": len(numbered_members),
        "best_structure_pdbs": 1,
        "pdbs_to_convert": len(pdb_members),
    }
    inventory
    return BEST_MEMBER, MAP_MEMBER, PSE_MEMBER, pdb_members


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Map PDB atoms to genomic fragments

        Each PDB has 41 `ATOM` records. Atom serial numbers 1–41 are fragment indices into
        `genomicPositionMap_HB1119.txt`; the fixed-width PDB fields supply x, y and z.
        `chr` is **chr7**, identified in the paper, and `coord` is the supplied bp position,
        copied without adjustment. These are fragment positions, not full fragment ranges.

        The deposit does not name a genome assembly. Independent inspection established
        **hg18**: every mapped position is exactly three bases after the first base of an
        `AGATCT` (BglII) motif in the UCSC hg18 sequence, and all 41 motifs in the mapped
        interval are represented. This assembly is recorded as inferred, and the original
        positions—not motif starts or recalculated cut positions—go into the Arrow files.
        """
    )
    return


@app.cell
def _(MAP_MEMBER, archive_path):
    import math
    import re
    from zipfile import ZipFile as _MapZipFile

    import pyarrow as pa

    with _MapZipFile(archive_path) as map_archive:
        map_text = map_archive.read(MAP_MEMBER).decode("ascii")
    fragment_positions = {}
    for line in map_text.splitlines():
        fields = line.split()
        if len(fields) != 2:
            raise ValueError(f"Unexpected genomic-position row: {line!r}")
        fragment, position = map(int, fields)
        if fragment in fragment_positions:
            raise ValueError(f"Duplicate fragment index: {fragment}")
        fragment_positions[fragment] = position
    if sorted(fragment_positions) != list(range(1, 42)):
        raise ValueError("The position map does not contain exactly fragments 1–41")

    def pdb_to_table(pdb_text, member_name):
        atoms = {}
        for line in pdb_text.splitlines():
            if not line.startswith("ATOM  "):
                continue
            fragment = int(line[6:11])
            if fragment in atoms:
                raise ValueError(f"{member_name}: duplicate atom serial {fragment}")
            xyz = (float(line[30:38]), float(line[38:46]), float(line[46:54]))
            if not all(math.isfinite(value) for value in xyz):
                raise ValueError(f"{member_name}: non-finite coordinate")
            atoms[fragment] = xyz
        if set(atoms) != set(fragment_positions):
            raise ValueError(f"{member_name}: atom serials do not match the position map")

        fragments = sorted(atoms)
        index_match = re.search(r"\bINDEX=\s*([+-]?\d+)", pdb_text)
        score_match = re.search(r"\bLN\(PROBABILITY\)=\s*(\S+)", pdb_text)
        metadata = {
            b"paper_doi": b"10.1186/1471-2105-12-414",
            b"source_member": member_name.encode(),
            b"organism": b"Homo sapiens",
            b"cell_line": b"HB-1119 (MLL-ENL fusion)",
            b"genome_assembly": b"hg18 (inferred by exact BglII-site matching)",
            b"coord_semantics": b"positions copied unchanged from genomicPositionMap_HB1119.txt",
            b"coordinate_units": b"not documented; PDB values copied unchanged",
        }
        if index_match:
            metadata[b"pdb_index"] = index_match.group(1).encode()
        if score_match:
            metadata[b"ln_probability"] = score_match.group(1).encode()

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
        return pa.Table.from_arrays(
            [
                pa.array([atoms[i][axis] for i in fragments], type=pa.float64())
                for axis in range(3)
            ]
            + [
                pa.array(["chr7"] * len(fragments), type=pa.string()),
                pa.array([fragment_positions[i] for i in fragments], type=pa.int64()),
            ],
            schema=schema,
        )

    def write_arrow(table, destination):
        temporary = destination.with_suffix(".arrow.tmp")
        try:
            with pa.ipc.new_file(str(temporary), table.schema) as writer:
                writer.write_table(table)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)

    position_preview = [
        {"fragment": fragment, "chr": "chr7", "coord": fragment_positions[fragment]}
        for fragment in sorted(fragment_positions)
    ]
    return fragment_positions, pa, pdb_to_table, position_preview, write_arrow


@app.cell
def _(mo, position_preview):
    first = position_preview[0]
    last = position_preview[-1]
    mo.vstack(
        [
            mo.md(
                f"The map has **{len(position_preview)} fragments**, from "
                f"**{first['coord']:,} bp** to **{last['coord']:,} bp** "
                f"({last['coord'] - first['coord']:,} bp between endpoints)."
            ),
            mo.ui.table(position_preview),
        ]
    )
    return


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Convert the PDB structures

        The archive has 501 numbered PDBs (`structure_0000` through `structure_0500`) and
        a separately named best structure. All 502 are converted. The paper describes 500
        posterior samples; `structure_0000` is an additional archived model and is retained
        rather than silently discarded. Output names retain the PDB names. PDB `INDEX` and
        `LN(PROBABILITY)` values, when present, are retained as Arrow schema metadata.
        """
    )
    return


@app.cell
def _(
    MAX_STRUCTURES,
    OUT_DIR,
    archive_path,
    pdb_members,
    pdb_to_table,
    write_arrow,
):
    from pathlib import Path
    from zipfile import ZipFile

    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or MAX_STRUCTURES < 1
    ):
        raise ValueError("MAX_STRUCTURES must be None or a positive integer")
    selected_members = (
        pdb_members if MAX_STRUCTURES is None else pdb_members[:MAX_STRUCTURES]
    )
    output_names = [Path(member).stem for member in selected_members]
    if len(output_names) != len(set(output_names)):
        raise ValueError("Output names collide")

    conversions = []
    with ZipFile(archive_path) as conversion_archive:
        for member in selected_members:
            table = pdb_to_table(conversion_archive.read(member).decode("ascii"), member)
            output_path = OUT_DIR / f"{Path(member).stem}.arrow"
            write_arrow(table, output_path)
            conversions.append(
                {"member": member, "rows": table.num_rows, "path": output_path}
            )
    print(f"Converted {len(conversions)} of {len(pdb_members)} PDB structures")
    return conversions, selected_members


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Check the PyMOL session rather than treating it as another structure

        `gold_standard_HB1119.pse` contains a `gold_standard` object plus HoxA gene display
        annotations. The check below uses a restricted unpickler (only PyMOL's
        `Session_Storage` placeholder is accepted) and compares its coordinates to the best
        PDB. They agree at the PDB's three-decimal precision, so the session does **not**
        receive a duplicate Arrow file. PyMOL itself is not required.
        """
    )
    return


@app.cell
def _(BEST_MEMBER, PSE_MEMBER, archive_path, pdb_to_table):
    import io
    import pickle
    from zipfile import ZipFile as _SessionZipFile

    class SessionStorage:
        """Code-free stand-in for the only custom class needed by this old session."""

        def __setstate__(self, state):
            self.state = state

    class RestrictedSessionUnpickler(pickle.Unpickler):
        def find_class(self, module, name):
            if name == "Session_Storage" and module in {"pymol", "cpymol"}:
                return SessionStorage
            raise pickle.UnpicklingError(f"Refusing to load {module}.{name}")

    with _SessionZipFile(archive_path) as session_archive:
        session = RestrictedSessionUnpickler(
            io.BytesIO(session_archive.read(PSE_MEMBER))
        ).load()
        best_table = pdb_to_table(
            session_archive.read(BEST_MEMBER).decode("ascii"), BEST_MEMBER
        )

    object_names = [entry[0] for entry in session["names"] if entry is not None]
    gold_entry = next(entry for entry in session["names"] if entry and entry[0] == "gold_standard")
    # PyMOL 1.2 session layout: object -> model -> coordinate set -> flat xyz list.
    flat_xyz = gold_entry[5][4][0][2]
    gold_xyz = list(zip(*[iter(flat_xyz)] * 3))
    best_xyz = list(zip(*(best_table[name].to_pylist() for name in ("x", "y", "z"))))
    rounded_gold_xyz = [tuple(round(value, 3) for value in xyz) for xyz in gold_xyz]
    if rounded_gold_xyz != best_xyz:
        raise ValueError("The PSE gold standard is not a duplicate of the best PDB")
    max_storage_delta = max(
        abs(stored - published)
        for stored_xyz, published_xyz in zip(gold_xyz, best_xyz)
        for stored, published in zip(stored_xyz, published_xyz)
    )
    pse_check = {
        "objects": object_names,
        "gold_standard_beads": len(gold_xyz),
        "matches_best_pdb_at_3_decimals": True,
        "max_float32_storage_delta": max_storage_delta,
        "additional_arrow_files": 0,
    }
    pse_check
    return (pse_check,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Validate the Arrow output

        Read every result back, check the five required columns and types, and verify the
        chromosome and full position map. Ranges and a few example rows make the output easy
        to inspect in a notebook session.
        """
    )
    return


@app.cell
def _(conversions, fragment_positions, pa):
    import math as _math

    expected_positions = [fragment_positions[i] for i in sorted(fragment_positions)]
    validation = []
    for record in conversions:
        path = record["path"]
        with pa.ipc.open_file(str(path)) as reader:
            read_table = reader.read_all()
        if read_table.column_names != ["x", "y", "z", "chr", "coord"]:
            raise ValueError(f"{path.name}: unexpected columns {read_table.column_names}")
        expected_types = [pa.float64()] * 3 + [pa.string(), pa.int64()]
        if read_table.schema.types != expected_types:
            raise TypeError(f"{path.name}: unexpected types {read_table.schema.types}")
        if read_table.num_rows != 41:
            raise ValueError(f"{path.name}: expected 41 rows, found {read_table.num_rows}")
        if set(read_table["chr"].to_pylist()) != {"chr7"}:
            raise ValueError(f"{path.name}: unexpected chromosome")
        if read_table["coord"].to_pylist() != expected_positions:
            raise ValueError(f"{path.name}: coordinates do not match the position map")

        row = {"file": path.name, "rows": read_table.num_rows}
        for column in ("x", "y", "z"):
            values = read_table[column].to_pylist()
            if not all(_math.isfinite(value) for value in values):
                raise ValueError(f"{path.name}: non-finite {column}")
            row[f"{column}_range"] = (min(values), max(values))
        validation.append(row)

    overall = {
        "structures": len(validation),
        "rows_per_structure": sorted({row["rows"] for row in validation}),
        "total_rows": sum(row["rows"] for row in validation),
        "coord_range": (min(expected_positions), max(expected_positions)),
        **{
            f"{axis}_range": (
                min(row[f"{axis}_range"][0] for row in validation),
                max(row[f"{axis}_range"][1] for row in validation),
            )
            for axis in ("x", "y", "z")
        },
    }
    print(overall)
    return overall, validation


@app.cell
def _(mo, overall, validation):
    mo.vstack(
        [
            mo.md(
                f"Validated **{overall['structures']} Arrow files** and "
                f"**{overall['total_rows']:,} rows** in total. Every structure has 41 beads, "
                "with `chr` and `coord` filled."
            ),
            mo.ui.table([{"metric": key, "value": str(value)} for key, value in overall.items()]),
            mo.md("Per-file coordinate ranges (scroll to inspect all converted files):"),
            mo.ui.table(validation),
        ]
    )
    return


@app.cell
def _(conversions, pa):
    if conversions:
        with pa.ipc.open_file(str(conversions[0]["path"])) as example_reader:
            example_rows = example_reader.read_all().slice(0, 5).to_pylist()
    else:
        example_rows = []
    example_rows
    return (example_rows,)


if __name__ == "__main__":
    app.run()
