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
        # Attar et al. (2025): pulled chromatin snapshots to Arrow

        Convert chromatin from LAMMPS snapshots in [Zenodo record 15889204](https://zenodo.org/records/15889204),
        accompanying **“Peripheral heterochromatin tethering is required for chromatin-based
        nuclear mechanical response”** ([paper DOI](https://doi.org/10.1093/nar/gkaf763)).
        Each output is one simulation snapshot in Apache Arrow IPC format, readable by uchimata.

        The source is a 40.6 GB gzip-compressed tar archive. This notebook deliberately downloads
        only its first 64 MiB, which contains ten complete `data.pulled` snapshots from
        `Data/DoubleTether/DoubleCross`: replicates r1–r10. It does **not** inventory or
        convert the rest of the archive. Coordinates remain in the published LAMMPS units
        (`σ`, approximately 150 nm).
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

    # None converts all ten complete DoubleCross snapshots; use an integer for a trial.
    MAX_STRUCTURES = None
    return BASE_DIR, DATA_DIR, MAX_STRUCTURES, OUT_DIR


@app.cell
def _(DATA_DIR, mo):
    ARCHIVE_URL = (
        "https://zenodo.org/records/15889204/files/"
        "Attar_etal_2025.tar.gz?download=1"
    )
    ARCHIVE_SIZE = 40_602_029_594
    PREFIX_SIZE = 64 * 1024**2
    PREFIX_PATH = DATA_DIR / "Attar_etal_2025.first64MiB.tar.gz"

    mo.md(
        f"""
        ## Download a bounded archive prefix

        A gzip tar member can be read sequentially from the beginning, but cannot be randomly
        sought within the remote compressed file. An HTTP range request therefore retrieves only
        bytes `0–{PREFIX_SIZE - 1}` into `{PREFIX_PATH.name}`. The response and byte count are
        checked so a server ignoring `Range` cannot trigger a 40.6 GB download. A complete cached
        prefix is reused. The tar stream's expected truncated-tail warning is handled below.
        """
    )
    return ARCHIVE_SIZE, ARCHIVE_URL, PREFIX_PATH, PREFIX_SIZE


@app.cell
def _():
    import os
    from urllib.request import Request, urlopen

    def download_prefix(url, destination, prefix_size, archive_size):
        """Download exactly the requested leading range, or reuse its complete cache."""
        if destination.exists():
            actual_size = destination.stat().st_size
            if actual_size != prefix_size:
                raise ValueError(
                    f"Cached {destination} has {actual_size:,} bytes; expected "
                    f"{prefix_size:,}. Delete it and run this cell again."
                )
            return "cached"

        expected_range = f"bytes 0-{prefix_size - 1}/{archive_size}"
        request = Request(
            url,
            headers={
                "Range": f"bytes=0-{prefix_size - 1}",
                "User-Agent": "attar-2025-arrow-converter/1.0",
            },
        )
        temporary = destination.with_suffix(destination.suffix + ".part")
        try:
            with urlopen(request, timeout=90) as response:
                actual_range = response.headers.get("Content-Range")
                if response.status != 206 or actual_range != expected_range:
                    raise RuntimeError(
                        "Server did not honor the bounded range request: "
                        f"status={response.status}, Content-Range={actual_range!r}"
                    )
                with temporary.open("wb") as output:
                    remaining = prefix_size
                    while remaining:
                        chunk = response.read(min(1024**2, remaining))
                        if not chunk:
                            raise EOFError("Range response ended before the requested bytes")
                        output.write(chunk)
                        remaining -= len(chunk)
                    if response.read(1):
                        raise RuntimeError("Range response returned more bytes than requested")
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return "downloaded"

    return download_prefix, os


@app.cell
def _(
    ARCHIVE_SIZE,
    ARCHIVE_URL,
    PREFIX_PATH,
    PREFIX_SIZE,
    download_prefix,
):
    download_status = download_prefix(ARCHIVE_URL, PREFIX_PATH, PREFIX_SIZE, ARCHIVE_SIZE)
    {"file": PREFIX_PATH.name, "bytes": PREFIX_PATH.stat().st_size, "status": download_status}
    return (download_status,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Read complete LAMMPS members from the partial tar stream

        `data.pulled` is one LAMMPS snapshot at timestep 200,000. Its `Atoms # angle` rows are
        `atom_id molecule_id atom_type x y z ix iy iz`. The atom rows are shuffled, but atom IDs
        recover the model layout: IDs 1–15,000 are the lamina and IDs 15,001–63,016 are eight
        consecutive 6,002-bead chromatin chains. Only chromatin is retained here.

        The nearby `xyz_change1.csv` files are **not** converted. The authors' `DumpRead_FS.py`
        shows that their three columns are nucleus-wide radial averages/deformation summaries
        over time, not bead x/y/z coordinates or separate 3D structures.
        """
    )
    return


@app.cell
def _():
    import re
    import tarfile

    MEMBER_PATTERN = re.compile(
        r"Attar_etal_2025/Data/DoubleTether/DoubleCross/r(?P<replicate>\d+)/data\.pulled"
    )
    EXPECTED_REPLICATES = frozenset(range(1, 11))
    EXPECTED_MEMBER_SIZES = {
        1: 10_993_115,
        2: 11_164_260,
        3: 11_161_370,
        4: 11_162_959,
        5: 11_165_625,
        6: 11_167_137,
        7: 11_172_835,
        8: 11_166_957,
        9: 11_178_438,
        10: 11_162_180,
    }

    def read_snapshot_members(prefix_path):
        """Return complete selected tar members; tolerate only the known truncated tail."""
        snapshots = {}
        truncated_member = None
        stream_note = "The prefix ended cleanly at a tar boundary."
        try:
            with tarfile.open(prefix_path, mode="r|gz") as archive:
                while True:
                    try:
                        member = archive.next()
                    except (EOFError, tarfile.ReadError) as error:
                        stream_note = f"Stopped at the expected truncated tar tail: {error}"
                        break
                    if member is None:
                        break
                    match = MEMBER_PATTERN.fullmatch(member.name)
                    if match is None or not member.isfile():
                        continue
                    replicate = int(match.group("replicate"))
                    try:
                        extracted = archive.extractfile(member)
                        if extracted is None:
                            raise ValueError(f"Cannot extract {member.name}")
                        raw = extracted.read()
                    except (EOFError, tarfile.ReadError) as error:
                        truncated_member = member.name
                        stream_note = f"Skipped incomplete final member {member.name}: {error}"
                        break
                    if len(raw) != member.size:
                        truncated_member = member.name
                        stream_note = (
                            f"Skipped incomplete final member {member.name}: got {len(raw):,} "
                            f"of {member.size:,} bytes"
                        )
                        break
                    snapshots[replicate] = (member.name, member.size, raw)
        except (EOFError, tarfile.ReadError) as error:
            stream_note = f"Stopped at the expected truncated tar tail: {error}"

        missing = EXPECTED_REPLICATES - snapshots.keys()
        if missing:
            raise RuntimeError(
                f"The 64 MiB prefix lacks complete expected replicates {sorted(missing)}; "
                f"last incomplete member: {truncated_member}"
            )
        for replicate, (_, size, raw) in snapshots.items():
            expected = EXPECTED_MEMBER_SIZES.get(replicate)
            if expected is None or size != expected or len(raw) != expected:
                raise ValueError(f"Unexpected source size for replicate r{replicate}: {size}")
        return snapshots, stream_note

    return EXPECTED_REPLICATES, re, read_snapshot_members


@app.cell
def _(PREFIX_PATH, read_snapshot_members):
    snapshot_members, stream_note = read_snapshot_members(PREFIX_PATH)
    member_inventory = [
        {
            "replicate": f"r{replicate}",
            "bytes": size,
            "member": member,
        }
        for replicate, (member, size, _) in sorted(snapshot_members.items())
    ]
    print(stream_note)
    member_inventory
    return member_inventory, snapshot_members, stream_note


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Restore chromosome order and model genomic positions

        The paper and the authors' `Nucleus_Generator_F.py` define eight idealized 240 Mb mouse
        chromosomes and 40 kb per bead. Chains 1–4 use the chromosome 1 compartment profile and
        chains 5–8 use chromosome 2. Consequently, for zero-based within-chain bead index `i`:

        - `chr` is `chr1` for the first four chains and `chr2` for the last four;
        - `coord = i × 40,000` bp;
        - `chain_id` distinguishes the four copies (`chr1_copy1` … `chr2_copy4`).

        These are **model coordinates**, not alignments to mm9/mm10 reference coordinates. In
        particular, the idealized 240 Mb chains do not reproduce real chromosome lengths. The
        two end/telomere beads are retained and assigned positions by the same regular spacing.

        Rows are sorted by atom ID, restoring chain/genomic order without changing any x/y/z value
        or applying periodic-image unwrapping. Original atom, molecule, and type IDs are retained.
        """
    )
    return


@app.cell
def _(re):
    import numpy as np
    import pyarrow as pa

    N_TOTAL_ATOMS = 63_016
    N_LAMINA = 15_000
    N_CHAINS = 8
    BEADS_PER_CHAIN = 6_002
    BP_PER_BEAD = 40_000
    N_CHROMATIN = N_CHAINS * BEADS_PER_CHAIN

    def parse_chromatin(member_name, raw):
        """Read one LAMMPS data file and produce a chain-ordered Arrow table."""
        text = raw.decode("utf-8")
        lines = text.splitlines()
        timestep_match = re.search(r"timestep\s*=\s*(\d+)", lines[0])
        if timestep_match is None:
            raise ValueError(f"No timestep in {member_name}")
        timestep = int(timestep_match.group(1))

        atom_count = next(
            (int(line.split()[0]) for line in lines if line.endswith(" atoms")),
            None,
        )
        if atom_count != N_TOTAL_ATOMS:
            raise ValueError(f"Expected {N_TOTAL_ATOMS} atoms in {member_name}, got {atom_count}")
        try:
            atoms_header = lines.index("Atoms # angle")
        except ValueError as error:
            raise ValueError(f"No Atoms # angle section in {member_name}") from error
        atoms_start = atoms_header + 1
        while atoms_start < len(lines) and not lines[atoms_start].strip():
            atoms_start += 1
        atom_lines = lines[atoms_start : atoms_start + atom_count]
        if len(atom_lines) != atom_count:
            raise ValueError(f"Incomplete Atoms section in {member_name}")

        xyz = np.full((N_CHROMATIN, 3), np.nan, dtype=np.float64)
        molecule_ids = np.zeros(N_CHROMATIN, dtype=np.int64)
        atom_types = np.zeros(N_CHROMATIN, dtype=np.int64)
        chromatin_seen = np.zeros(N_CHROMATIN, dtype=bool)
        all_atom_ids = set()

        for line in atom_lines:
            fields = line.split()
            if len(fields) != 9:
                raise ValueError(f"Unexpected atom row in {member_name}: {line!r}")
            atom_id, molecule_id, atom_type = map(int, fields[:3])
            if atom_id in all_atom_ids:
                raise ValueError(f"Duplicate atom ID {atom_id} in {member_name}")
            all_atom_ids.add(atom_id)
            if atom_id <= N_LAMINA:
                continue
            index = atom_id - N_LAMINA - 1
            if not 0 <= index < N_CHROMATIN:
                raise ValueError(f"Unexpected chromatin atom ID {atom_id}")
            xyz[index] = tuple(map(float, fields[3:6]))
            molecule_ids[index] = molecule_id
            atom_types[index] = atom_type
            chromatin_seen[index] = True

        if all_atom_ids != set(range(1, N_TOTAL_ATOMS + 1)):
            raise ValueError(f"Atom IDs are incomplete or out of range in {member_name}")
        if not chromatin_seen.all() or not np.isfinite(xyz).all():
            raise ValueError(f"Missing chromatin beads or non-finite coordinates in {member_name}")

        bead_index = np.arange(N_CHROMATIN, dtype=np.int64) % BEADS_PER_CHAIN
        chain_number = np.arange(N_CHROMATIN, dtype=np.int64) // BEADS_PER_CHAIN
        chromosome = np.where(chain_number < 4, "chr1", "chr2")
        copy_number = chain_number % 4 + 1
        chain_ids = np.char.add(
            np.char.add(chromosome.astype(str), "_copy"), copy_number.astype(str)
        )

        metadata = {
            "source": f"Zenodo 15889204:{member_name}",
            "paper_doi": "10.1093/nar/gkaf763",
            "timestep": str(timestep),
            "coordinate_units": "LAMMPS sigma (approximately 150 nm); values unchanged",
            "coordinates": "Published x, y, z; image flags not applied",
            "genomic_coordinates": (
                "Idealized model positions: 40000 bp per bead; chr1/chr2 compartment profiles; "
                "not reference-genome alignments"
            ),
            "contents": "Chromatin only; 15000 lamina beads omitted",
        }
        table = pa.Table.from_arrays(
            [
                pa.array(xyz[:, 0], type=pa.float64()),
                pa.array(xyz[:, 1], type=pa.float64()),
                pa.array(xyz[:, 2], type=pa.float64()),
                pa.array(chromosome, type=pa.string()),
                pa.array(bead_index * BP_PER_BEAD, type=pa.int64()),
                pa.array(chain_ids, type=pa.string()),
                pa.array(np.arange(N_LAMINA + 1, N_TOTAL_ATOMS + 1), type=pa.int64()),
                pa.array(bead_index, type=pa.int64()),
                pa.array(molecule_ids, type=pa.int64()),
                pa.array(atom_types, type=pa.int64()),
            ],
            names=[
                "x",
                "y",
                "z",
                "chr",
                "coord",
                "chain_id",
                "atom_id",
                "bead_index",
                "molecule_id",
                "atom_type",
            ],
        )
        return table.replace_schema_metadata(
            {key.encode(): value.encode() for key, value in metadata.items()}
        )

    return BP_PER_BEAD, N_CHROMATIN, np, pa, parse_chromatin


@app.cell
def _(MAX_STRUCTURES, parse_chromatin, snapshot_members):
    if MAX_STRUCTURES is not None and (
        isinstance(MAX_STRUCTURES, bool)
        or not isinstance(MAX_STRUCTURES, int)
        or MAX_STRUCTURES < 1
    ):
        raise ValueError("MAX_STRUCTURES must be None or a positive integer")
    replicates = sorted(snapshot_members)
    selected_replicates = replicates if MAX_STRUCTURES is None else replicates[:MAX_STRUCTURES]
    first_replicate = selected_replicates[0]
    tables = {}
    for _replicate in selected_replicates:
        member_name, _, raw = snapshot_members[_replicate]
        tables[_replicate] = parse_chromatin(member_name, raw)
    return first_replicate, selected_replicates, tables


@app.cell
def _(OUT_DIR, os, pa, tables):
    def write_arrow(table, destination):
        temporary = destination.with_suffix(".arrow.tmp")
        try:
            with pa.OSFile(str(temporary), "wb") as sink:
                with pa.ipc.new_file(sink, table.schema) as writer:
                    writer.write_table(table)
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)

    for old_output in OUT_DIR.glob("DoubleTether_DoubleCross_r*.arrow"):
        old_output.unlink()
    output_paths = {}
    for _replicate, _table in tables.items():
        destination = OUT_DIR / f"DoubleTether_DoubleCross_r{_replicate}.arrow"
        write_arrow(_table, destination)
        output_paths[_replicate] = destination
    return output_paths, write_arrow


@app.cell
def _(BP_PER_BEAD, N_CHROMATIN, mo, np, output_paths, pa, tables):
    validation = []
    for _replicate, path in sorted(output_paths.items()):
        with pa.memory_map(str(path)) as source:
            written = pa.ipc.open_file(source).read_all()
        assert written.schema.equals(tables[_replicate].schema, check_metadata=True)
        assert written.num_rows == N_CHROMATIN
        assert written.column("atom_id").to_pylist() == list(range(15_001, 63_017))
        assert set(written.column("chr").to_pylist()) == {"chr1", "chr2"}
        expected_coord = np.tile(np.arange(6_002) * BP_PER_BEAD, 8)
        assert np.array_equal(written.column("coord").to_numpy(), expected_coord)
        xyz = np.column_stack(
            [written.column(axis).to_numpy() for axis in ("x", "y", "z")]
        )
        assert np.isfinite(xyz).all()
        validation.append(
            {
                "file": path.name,
                "rows": written.num_rows,
                "x_range": f"{xyz[:, 0].min():.3f} … {xyz[:, 0].max():.3f}",
                "y_range": f"{xyz[:, 1].min():.3f} … {xyz[:, 1].max():.3f}",
                "z_range": f"{xyz[:, 2].min():.3f} … {xyz[:, 2].max():.3f}",
                "bytes": path.stat().st_size,
            }
        )

    mo.md(
        """
        ## Outputs and validation

        Each snapshot is written with `pyarrow.ipc.new_file`, read back, and checked for schema,
        all 48,016 chromatin beads, atom ordering, model positions, and finite coordinates.
        The 15,000 lamina beads are omitted. Schema metadata records source, timestep, units,
        and the distinction between model positions and reference-genome alignments.
        """
    )
    validation
    return (validation,)


@app.cell
def _(first_replicate, mo, tables):
    if first_replicate is not None:
        preview = tables[first_replicate].slice(0, 5)
    else:
        preview = None
    mo.md("### First five rows of the first converted snapshot")
    preview
    return (preview,)


if __name__ == "__main__":
    app.run()
