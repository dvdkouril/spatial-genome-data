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
        # Chiang et al. (2024): a HiP-HoP chromosome model to Arrow

        Convert the LAMMPS configuration in [Edinburgh DataShare ds/7821](https://doi.org/10.7488/ds/7821),
        accompanying **“Genome-wide chromosome architecture prediction reveals
        biophysical principles underlying gene structure”**
        ([paper DOI](https://doi.org/10.1016/j.xgen.2024.100698)), to an Apache Arrow
        IPC file readable by uchimata.

        The example models human GM12878 chromosome 19 (hg19) at 1 kb resolution.
        Its 59,129 chromatin beads are retained; 10,000 transcription-factor particles
        are excluded. The published, periodically wrapped reduced-unit coordinates are
        copied unchanged.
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

    # None converts every LAMMPS .in configuration found in code.tar.gz (currently one).
    MAX_STRUCTURES = None
    BEAD_RESOLUTION_BP = 1000
    return BASE_DIR, BEAD_RESOLUTION_BP, DATA_DIR, MAX_STRUCTURES, OUT_DIR


@app.cell
def _(DATA_DIR, mo):
    # Immutable DataShare bitstream URLs and byte sizes make cached-download checks safe.
    DOWNLOADS = {
        "code.tar.gz": (
            "https://datashare.ed.ac.uk/bitstreams/9ffee19d-cd95-415b-a789-2811c282f1bf/download",
            152_879_305,
        ),
        "deposit_README.txt": (
            "https://datashare.ed.ac.uk/bitstreams/3f1fab02-031a-4003-9391-456be26d4c4d/download",
            1_706,
        ),
    }

    mo.md(
        f"""
        ## Download the deposit

        Download `code.tar.gz` (152,879,305 bytes, about 145.8 MiB) and the deposit README
        into `{DATA_DIR.name}/`. Existing files with the expected byte sizes are reused.
        The other figure archives contain contact maps, images, and tabular analysis data,
        not additional 3D coordinate configurations, so they are not downloaded.
        """
    )
    return (DOWNLOADS,)


@app.cell
def _():
    import os
    import shutil
    from urllib.request import Request, urlopen

    def download_file(url, destination, expected_size):
        """Download atomically, or reuse a complete file already in data/."""
        if destination.exists():
            actual_size = destination.stat().st_size
            if actual_size != expected_size:
                raise ValueError(
                    f"Cached {destination} has {actual_size} bytes; expected {expected_size}. "
                    "Delete it and run this cell again."
                )
            return "cached"

        request = Request(url, headers={"User-Agent": "chiang-2024-arrow-converter/1.0"})
        temporary = destination.with_suffix(destination.suffix + ".part")
        try:
            with urlopen(request, timeout=120) as response, temporary.open("wb") as output:
                shutil.copyfileobj(response, output)
            actual_size = temporary.stat().st_size
            if actual_size != expected_size:
                raise ValueError(
                    f"Downloaded {destination.name} has {actual_size} bytes; "
                    f"expected {expected_size}."
                )
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return "downloaded"

    return (download_file,)


@app.cell
def _(DATA_DIR, DOWNLOADS, download_file, mo):
    download_status = []
    for filename, (url, expected_size) in DOWNLOADS.items():
        status = download_file(url, DATA_DIR / filename, expected_size)
        download_status.append({"file": filename, "bytes": expected_size, "status": status})
    mo.ui.table(download_status)
    return (download_status,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Read the LAMMPS configuration and bead map

        For each `code/hip_hop/example/*.in` member, the matching `bead-list_*.dat`
        member maps atom IDs to chromosome 19 positions. The LAMMPS `Atoms` rows have
        `atom_id molecule_id atom_type x y z ix iy iz` (`atom_style angle`). Atoms absent
        from the bead map are protein particles and are not converted.

        The bead map labels its positions **midpoints**. Arrow's `coord` is instead the
        genomic start, obtained as `midpoint - 500 bp`; this gives 0, 1,000, …,
        59,128,000 bp. The last bead is shorter than 1 kb and ends at 59,128,983 bp,
        as specified by the source filename. The coordinates remain in reduced
        Lennard-Jones units. They are wrapped in a 104-unit periodic box: image flags
        `ix`, `iy`, `iz` are checked and described, but not applied. To unwrap later,
        use `x + 104*ix`, `y + 104*iy`, and `z + 104*iz`.
        """
    )
    return


@app.cell
def _(BEAD_RESOLUTION_BP):
    import io
    import math
    import re
    import tarfile

    EXAMPLE_PREFIX = "code/hip_hop/example/"

    def discover_structures(archive_path):
        with tarfile.open(archive_path, mode="r:gz") as archive:
            return sorted(
                member.name
                for member in archive.getmembers()
                if member.isfile()
                and member.name.startswith(EXAMPLE_PREFIX)
                and member.name.endswith(".in")
            )

    def bead_map_member(structure_member):
        path = structure_member.rsplit("/", 1)
        return f"{path[0]}/bead-list_{path[1][:-3]}.dat"

    def read_bead_map(archive_path, structure_member):
        mapping_member = bead_map_member(structure_member)
        beads = []
        chromosome = None
        with tarfile.open(archive_path, mode="r:gz") as archive:
            extracted = archive.extractfile(mapping_member)
            if extracted is None:
                raise ValueError(f"Missing {mapping_member} in {archive_path}")
            with io.TextIOWrapper(extracted, encoding="utf-8") as stream:
                for line in stream:
                    stripped = line.strip()
                    if not stripped:
                        continue
                    if stripped.startswith("#"):
                        match = re.search(r"region (chr[^:\s]+):(\d+)-(\d+)", stripped)
                        if match:
                            chromosome = match.group(1)
                        continue
                    fields = stripped.split()
                    if len(fields) < 2:
                        raise ValueError(f"Bad bead-map row in {mapping_member}: {stripped!r}")
                    beads.append((int(fields[0]), int(fields[1])))

        if chromosome != "chr19":
            raise ValueError(f"Expected chr19 in {mapping_member}, found {chromosome!r}")
        if not beads:
            raise ValueError(f"No beads in {mapping_member}")
        bead_ids = [bead_id for bead_id, _ in beads]
        if bead_ids != list(range(1, len(beads) + 1)):
            raise ValueError(f"Bead IDs are not contiguous and ordered in {mapping_member}")
        midpoints = [midpoint for _, midpoint in beads]
        expected_midpoints = [
            (bead_id - 1) * BEAD_RESOLUTION_BP + BEAD_RESOLUTION_BP // 2
            for bead_id, _ in beads
        ]
        if midpoints != expected_midpoints:
            raise ValueError(f"Bead midpoints do not follow the expected 1 kb mapping")
        return mapping_member, chromosome, beads

    def read_structure(archive_path, structure_member):
        mapping_member, chromosome, beads = read_bead_map(archive_path, structure_member)
        genomic_ids = {bead_id for bead_id, _ in beads}

        with tarfile.open(archive_path, mode="r:gz") as archive:
            extracted = archive.extractfile(structure_member)
            if extracted is None:
                raise ValueError(f"Missing {structure_member} in {archive_path}")
            with io.TextIOWrapper(extracted, encoding="utf-8") as stream:
                first_line = stream.readline().strip()
                timestep_match = re.search(r"timestep\s*=\s*(\d+)", first_line)
                if timestep_match is None:
                    raise ValueError(f"No timestep in {structure_member}: {first_line!r}")
                timestep = int(timestep_match.group(1))

                declared_atoms = None
                box = {}
                while True:
                    line = stream.readline()
                    if not line:
                        raise ValueError(f"No Atoms section in {structure_member}")
                    stripped = line.strip()
                    if stripped == "Atoms":
                        break
                    fields = stripped.split()
                    if len(fields) == 2 and fields[1] == "atoms":
                        declared_atoms = int(fields[0])
                    if len(fields) == 4 and fields[2:] in (
                        ["xlo", "xhi"],
                        ["ylo", "yhi"],
                        ["zlo", "zhi"],
                    ):
                        box[fields[2][0]] = (float(fields[0]), float(fields[1]))

                if declared_atoms is None or set(box) != {"x", "y", "z"}:
                    raise ValueError(f"Incomplete LAMMPS header in {structure_member}")
                if any(high <= low for low, high in box.values()):
                    raise ValueError(f"Invalid periodic box in {structure_member}: {box}")

                genomic_atoms = {}
                seen_atom_ids = set()
                for atom_row in range(declared_atoms):
                    line = stream.readline()
                    while line and not line.strip():
                        line = stream.readline()
                    if not line:
                        raise ValueError(
                            f"Only {atom_row} atom rows in {structure_member}; "
                            f"expected {declared_atoms}"
                        )
                    fields = line.split()
                    if len(fields) != 9:
                        raise ValueError(
                            f"Unexpected atom row {atom_row + 1} in {structure_member}: "
                            f"{line.strip()!r}"
                        )
                    atom_id = int(fields[0])
                    if atom_id in seen_atom_ids:
                        raise ValueError(f"Duplicate atom ID {atom_id} in {structure_member}")
                    seen_atom_ids.add(atom_id)
                    int(fields[1]), int(fields[2])  # Check molecule and atom type are integers.
                    xyz = tuple(float(value) for value in fields[3:6])
                    image = tuple(int(value) for value in fields[6:9])
                    if not all(math.isfinite(value) for value in xyz):
                        raise ValueError(f"Non-finite coordinates for atom {atom_id}")
                    if atom_id in genomic_ids:
                        genomic_atoms[atom_id] = (*xyz, *image)

        missing = genomic_ids - genomic_atoms.keys()
        if missing:
            raise ValueError(f"{len(missing)} mapped beads are missing from {structure_member}")
        if declared_atoms - len(genomic_atoms) != 10_000:
            raise ValueError("Unexpected number of non-genomic particles")

        # Source order is genomic bead order; image flags are retained only for validation.
        ordered_atoms = [genomic_atoms[bead_id] for bead_id, _ in beads]
        return {
            "mapping_member": mapping_member,
            "chromosome": chromosome,
            "beads": beads,
            "atoms": ordered_atoms,
            "timestep": timestep,
            "declared_atoms": declared_atoms,
            "excluded_particles": declared_atoms - len(ordered_atoms),
            "box": box,
        }

    return discover_structures, read_structure


@app.cell
def _(DATA_DIR, MAX_STRUCTURES, discover_structures, mo):
    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")
    structure_members = discover_structures(DATA_DIR / "code.tar.gz")
    selected_members = (
        structure_members if MAX_STRUCTURES is None else structure_members[:MAX_STRUCTURES]
    )
    if not structure_members:
        raise ValueError("No LAMMPS .in configurations found in code.tar.gz")
    mo.md(
        f"Found **{len(structure_members)}** LAMMPS configuration; selected "
        f"**{len(selected_members)}** (MAX_STRUCTURES={MAX_STRUCTURES!r})."
    )
    return selected_members, structure_members


@app.cell
def _(BEAD_RESOLUTION_BP, DATA_DIR, OUT_DIR, read_structure):
    import pyarrow as pa
    from pathlib import Path as _Path

    def convert_structure(structure_member):
        source = read_structure(DATA_DIR / "code.tar.gz", structure_member)
        name = _Path(structure_member).stem
        beads = source["beads"]
        atoms = source["atoms"]
        chromatin_starts = [
            midpoint - BEAD_RESOLUTION_BP // 2 for _, midpoint in beads
        ]

        box_text = "; ".join(
            f"{axis}={source['box'][axis][0]}..{source['box'][axis][1]}"
            for axis in "xyz"
        )
        metadata = {
            b"paper_doi": b"10.1016/j.xgen.2024.100698",
            b"dataset_doi": b"10.7488/ds/7821",
            b"source_archive": b"code.tar.gz",
            b"source_member": structure_member.encode(),
            b"bead_map_member": source["mapping_member"].encode(),
            b"organism": b"Homo sapiens",
            b"cell_line": b"GM12878",
            b"genome_assembly": b"hg19",
            b"source_region": b"chr19:0-59128983",
            b"bead_resolution_bp": str(BEAD_RESOLUTION_BP).encode(),
            b"coord_semantics": b"genomic start: source bead midpoint minus 500 bp",
            b"timestep": str(source["timestep"]).encode(),
            b"source_particle_count": str(source["declared_atoms"]).encode(),
            b"chromatin_bead_count": str(len(beads)).encode(),
            b"excluded_protein_particle_count": str(source["excluded_particles"]).encode(),
            b"coordinate_units": b"reduced Lennard-Jones units",
            b"coordinate_convention": b"published periodic-box-wrapped coordinates; image flags not applied",
            b"periodic_box": box_text.encode(),
            b"unwrapping": b"unwrapped = coordinate + (box_high-box_low)*image_flag",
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
            [
                pa.array([atom[axis] for atom in atoms], type=pa.float64())
                for axis in range(3)
            ]
            + [
                pa.array([source["chromosome"]] * len(beads), type=pa.string()),
                pa.array(chromatin_starts, type=pa.int64()),
            ],
            schema=schema,
        )

        destination = OUT_DIR / f"{name}.arrow"
        temporary = destination.with_suffix(".arrow.tmp")
        try:
            with pa.ipc.new_file(temporary, table.schema) as writer:
                writer.write_table(table)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
        return {
            "structure": name,
            "arrow_file": destination,
            "rows": table.num_rows,
            "excluded_protein_particles": source["excluded_particles"],
            "timestep": source["timestep"],
            "coord_first": chromatin_starts[0],
            "coord_last": chromatin_starts[-1],
        }

    return convert_structure, pa


@app.cell
def _(convert_structure, mo, selected_members):
    conversions = [convert_structure(member) for member in selected_members]
    mo.ui.table(
        [
            {key: str(value) for key, value in record.items()}
            for record in conversions
        ]
    )
    return (conversions,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Validate the Arrow output

        Read each file back with Arrow IPC. Check the exact column types, the expected
        genomic interval and chromosome, finite coordinates, and source metadata; report
        coordinate ranges and example rows. The source archive is only read, never modified.
        """
    )
    return


@app.cell
def _(conversions, pa):
    import numpy as np

    validation = []
    previews = []
    for record in conversions:
        path = record["arrow_file"]
        with pa.ipc.open_file(path) as reader:
            table = reader.read_all()
        expected_columns = ["x", "y", "z", "chr", "coord"]
        if table.column_names != expected_columns:
            raise ValueError(f"{path.name}: columns are {table.column_names}")
        expected_types = [pa.float64(), pa.float64(), pa.float64(), pa.string(), pa.int64()]
        if [table.schema.field(name).type for name in expected_columns] != expected_types:
            raise TypeError(f"{path.name}: unexpected Arrow schema")
        if table.num_rows != record["rows"] or table.num_rows != 59_129:
            raise ValueError(f"{path.name}: unexpected row count")
        if table["chr"].unique().to_pylist() != ["chr19"]:
            raise ValueError(f"{path.name}: unexpected chromosome values")

        coordinates = table["coord"].to_numpy(zero_copy_only=False)
        if not np.array_equal(coordinates, np.arange(59_129, dtype=np.int64) * 1000):
            raise ValueError(f"{path.name}: coord is not the expected 1 kb start mapping")
        if coordinates[-1] != 59_128_000:
            raise ValueError(f"{path.name}: wrong final genomic start")

        ranges = {}
        for column in ("x", "y", "z"):
            values = table[column].to_numpy(zero_copy_only=False)
            if not np.isfinite(values).all():
                raise ValueError(f"{path.name}: non-finite {column} coordinates")
            if values.min() < -52 or values.max() > 52:
                raise ValueError(f"{path.name}: {column} falls outside the published box")
            ranges[column] = (float(values.min()), float(values.max()))
        if table.schema.metadata[b"timestep"] != str(record["timestep"]).encode():
            raise ValueError(f"{path.name}: timestep metadata does not match source")

        validation.append(
            {
                "file": path.name,
                "rows": table.num_rows,
                "excluded_proteins": record["excluded_protein_particles"],
                "x_range": ranges["x"],
                "y_range": ranges["y"],
                "z_range": ranges["z"],
                "coord_range": (int(coordinates[0]), int(coordinates[-1])),
                "timestep": record["timestep"],
            }
        )
        previews.append(table.slice(0, 3))
    return np, previews, validation


@app.cell
def _(mo, previews, validation):
    mo.vstack(
        [
            mo.md(
                f"Validated **{len(validation)}** Arrow file(s), containing "
                f"**{sum(row['rows'] for row in validation):,}** chromatin beads."
            ),
            mo.ui.table(validation),
            mo.md("First three rows of each converted structure:"),
            mo.ui.table([row for table in previews for row in table.to_pylist()]),
        ]
    )
    return


if __name__ == "__main__":
    app.run()
