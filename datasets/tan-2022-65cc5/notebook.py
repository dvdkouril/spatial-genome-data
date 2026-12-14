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
        # Artificial Hilbert chromatin → Arrow

        Convert the chromatin snapshot in
        [RikenSugitaLab/cg-development-GENESIS-1.7.0](https://github.com/RikenSugitaLab/cg-development-GENESIS-1.7.0),
        accompanying Tan et al., **“Implementation of residue-level coarse-grained models
        in GENESIS for large-scale molecular dynamics simulations”**
        ([10.1371/journal.pcbi.1009578](https://doi.org/10.1371/journal.pcbi.1009578)).

        The model is an artificial poly-CG chromosome with 1,024 nucleosomes on one
        219,213-bp dsDNA molecule. The deposit contains one coordinate snapshot, not a
        trajectory. This notebook writes a single-base-pair DNA trace for uchimata.
        Other archives in the repository are non-genomic protein/RNA/capsid examples or
        independent-nucleosome benchmarks and are outside this conversion's scope.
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

    ARCHIVE_URL = (
        "https://raw.githubusercontent.com/RikenSugitaLab/"
        "cg-development-GENESIS-1.7.0/main/simulation_files/"
        "application_examples/chromatin.tar.gz"
    )
    ARCHIVE_SIZE = 39_831_866
    ARCHIVE_SHA256 = "f24f144fbedc12e921b7a75d11c0141e4b383006f9a68ac4cc312df3853ed034"
    GRO_MEMBER = "chromatin/crd/chromatin.gro"
    FASTA_MEMBER = "chromatin/dna_seq.fasta"
    STRUCTURE_NAMES = ("hilbert_chromatin",)

    # None converts every available structure (one); use 1 for a quick trial.
    MAX_STRUCTURES = None
    return (
        ARCHIVE_SHA256,
        ARCHIVE_SIZE,
        ARCHIVE_URL,
        DATA_DIR,
        FASTA_MEMBER,
        GRO_MEMBER,
        MAX_STRUCTURES,
        OUT_DIR,
        STRUCTURE_NAMES,
    )


@app.cell
def _(mo):
    mo.md(
        """
        ## Download and inspect

        Download the 39.8 MB archive into `data/`, reusing a checksum-validated local
        copy. The 177.9 MB GRO file is streamed directly from the archive rather than
        unpacked. The FASTA supplies the sequence length used to identify one full DNA
        strand and validate its residue order.
        """
    )
    return


@app.cell
def _(ARCHIVE_SHA256, ARCHIVE_SIZE, ARCHIVE_URL, DATA_DIR):
    import hashlib
    import shutil
    from urllib.request import Request, urlopen

    archive_path = DATA_DIR / "chromatin.tar.gz"

    def sha256(path):
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for block in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(block)
        return digest.hexdigest()

    if archive_path.exists():
        if archive_path.stat().st_size != ARCHIVE_SIZE or sha256(archive_path) != ARCHIVE_SHA256:
            raise ValueError(f"Cached file is incomplete or changed; remove {archive_path} and rerun")
        print(f"Reusing {archive_path}")
    else:
        download_temporary_path = archive_path.with_suffix(".tar.gz.part")
        request = Request(ARCHIVE_URL, headers={"User-Agent": "spatial-genome-data-converter"})
        with urlopen(request, timeout=60) as response, download_temporary_path.open("wb") as output:
            shutil.copyfileobj(response, output, length=1024 * 1024)
        if download_temporary_path.stat().st_size != ARCHIVE_SIZE:
            raise ValueError(f"Unexpected download size for {ARCHIVE_URL}")
        if sha256(download_temporary_path) != ARCHIVE_SHA256:
            raise ValueError(f"SHA-256 mismatch for {ARCHIVE_URL}")
        download_temporary_path.replace(archive_path)
        print(f"Downloaded {archive_path} ({ARCHIVE_SIZE:,} bytes)")

    return (archive_path,)


@app.cell
def _(FASTA_MEMBER, GRO_MEMBER, archive_path, mo):
    import tarfile

    with tarfile.open(archive_path, "r:gz") as archive:
        fasta = archive.extractfile(FASTA_MEMBER).read().decode("ascii")
        fasta_lines = fasta.splitlines()
        if not fasta_lines or fasta_lines[0] != "> poly CG sequence":
            raise ValueError("Unexpected DNA FASTA header")
        dna_sequence = "".join(line.strip() for line in fasta_lines[1:]).upper()
        if not dna_sequence or set(dna_sequence) - {"A", "C", "G", "T"}:
            raise ValueError("Unexpected DNA sequence")

        gro = archive.extractfile(GRO_MEMBER)
        gro_title = gro.readline().decode("ascii").strip()
        declared_particles = int(gro.readline().strip())

    BASE_PAIRS = len(dna_sequence)
    mo.md(
        f"""
        **Source inventory**

        - GRO title: `{gro_title}`
        - Declared particles: **{declared_particles:,}**
        - FASTA: **{BASE_PAIRS:,} bp**, headed `poly CG sequence`
        - Structures selected: **1** (`t = 0` coordinate input; no trajectory is deposited)
        """
    )
    return BASE_PAIRS, declared_particles, dna_sequence, gro_title, tarfile


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Select DNA beads and map sequence positions

        A nucleotide has phosphate (`DP`), sugar (`DS`), and base (`DB`) beads, except
        for terminal phosphates. Keep the **first strand's `DS` bead at every nucleotide**,
        yielding one coordinate per base pair in FASTA order. The second, complementary
        strand would duplicate every locus; histone `CA` beads are not genomic positions.
        No coordinates are averaged or otherwise altered.

        `chr = "poly_CG"` is a synthetic sequence label, and `coord = 0 … 219212` gives
        zero-based base-pair starts in this artificial sequence. These are **not** mappings
        to a natural reference genome.

        The values are copied in **nm**. This is verified by the authors'
        [GENESIS-CG-tool GRO writer/reader](https://github.com/noinil/genesis_cg_tool/blob/master/src/lib/parser_crd.jl):
        writing multiplies internal ångström coordinates by 0.1, and reading multiplies
        GRO values by 10. The parser below splits coordinate fields on whitespace because
        this file's large negative values can exceed the nominal eight-character GRO fields.
        """
    )
    return


@app.cell
def _(
    BASE_PAIRS,
    FASTA_MEMBER,
    GRO_MEMBER,
    MAX_STRUCTURES,
    OUT_DIR,
    STRUCTURE_NAMES,
    archive_path,
    declared_particles,
    dna_sequence,
    gro_title,
    tarfile,
):
    import io
    from collections import Counter

    import numpy as np
    import pyarrow as pa

    def read_first_strand_sugar():
        xyz = []
        bead_counts = Counter()
        with tarfile.open(archive_path, "r:gz") as archive:
            member = archive.extractfile(GRO_MEMBER)
            with io.TextIOWrapper(member, encoding="ascii", newline="") as lines:
                if lines.readline().strip() != gro_title:
                    raise ValueError("GRO title changed during conversion")
                particle_count = int(lines.readline().strip())
                if particle_count != declared_particles:
                    raise ValueError("GRO particle count changed during conversion")

                for particle_index in range(particle_count):
                    line = lines.readline()
                    if not line:
                        raise ValueError(f"GRO ended at particle {particle_index:,}")
                    residue_name = line[5:10].strip()
                    bead_name = line[10:15].strip()
                    bead_counts[bead_name] += 1
                    if bead_name != "DS":
                        continue

                    # DNA residues run consecutively through both strands, modulo 100000.
                    ds_index = bead_counts["DS"] - 1
                    expected_residue = (ds_index + 1) % 100_000
                    if int(line[0:5]) != expected_residue:
                        raise ValueError(f"Unexpected DNA residue order at DS bead {ds_index:,}")
                    if ds_index < BASE_PAIRS:
                        if residue_name != "D" + dna_sequence[ds_index]:
                            raise ValueError(f"FASTA/GRO sequence mismatch at base pair {ds_index:,}")
                        fields = line[20:].split()
                        if len(fields) < 3:
                            raise ValueError(f"Missing coordinates at DS bead {ds_index:,}")
                        xyz.append(tuple(float(value) for value in fields[:3]))

                box_line = lines.readline()
                box_dimensions = tuple(float(value) for value in box_line.split()[:3])
                if len(box_dimensions) != 3 or lines.read().strip():
                    raise ValueError("Unexpected content after GRO particles")

        if bead_counts["DS"] != 2 * BASE_PAIRS:
            raise ValueError("Expected exactly one DS bead per nucleotide on each DNA strand")
        if len(xyz) != BASE_PAIRS:
            raise ValueError("The first DNA strand does not match the FASTA length")
        coordinates = np.asarray(xyz, dtype=np.float64)
        if not np.isfinite(coordinates).all():
            raise ValueError("Non-finite DNA coordinates")
        return coordinates, bead_counts, box_dimensions

    selected_names = STRUCTURE_NAMES if MAX_STRUCTURES is None else STRUCTURE_NAMES[:MAX_STRUCTURES]
    output_records = []
    if selected_names:
        coordinates, bead_counts, box_dimensions = read_first_strand_sugar()
        name = selected_names[0]
        output_path = OUT_DIR / f"{name}.arrow"
        row_count = coordinates.shape[0]
        schema = pa.schema(
            [
                pa.field("x", pa.float64(), nullable=False),
                pa.field("y", pa.float64(), nullable=False),
                pa.field("z", pa.float64(), nullable=False),
                pa.field("chr", pa.string(), nullable=False),
                pa.field("coord", pa.int64(), nullable=False),
            ],
            metadata={
                b"source": b"chromatin/crd/chromatin.gro in chromatin.tar.gz",
                b"paper_doi": b"10.1371/journal.pcbi.1009578",
                b"coordinate_units": b"nanometres; published values unchanged",
                b"selection": b"first DNA strand DS (sugar) bead; one bead per base pair",
                b"genomic_mapping": b"synthetic poly_CG; zero-based FASTA base-pair starts",
            },
        )
        table = pa.Table.from_arrays(
            [
                pa.array(coordinates[:, 0], type=pa.float64()),
                pa.array(coordinates[:, 1], type=pa.float64()),
                pa.array(coordinates[:, 2], type=pa.float64()),
                pa.array(["poly_CG"] * row_count, type=pa.string()),
                pa.array(np.arange(row_count, dtype=np.int64), type=pa.int64()),
            ],
            schema=schema,
        )
        temporary_path = output_path.with_suffix(".arrow.tmp")
        with pa.ipc.new_file(temporary_path, table.schema) as writer:
            writer.write_table(table)
        temporary_path.replace(output_path)
        output_records.append({"name": name, "path": output_path, "rows": row_count})
        print(
            f"Wrote {output_path}: {row_count:,} rows; source had "
            f"{bead_counts['DS']:,} DS and {bead_counts['CA']:,} histone CA beads; "
            f"GRO box = {box_dimensions} nm"
        )
    else:
        print("MAX_STRUCTURES=0: no structures selected")

    return np, output_records, pa


@app.cell
def _(BASE_PAIRS, np, output_records, pa):
    validation_records = []
    for record in output_records:
        with pa.ipc.open_file(record["path"]) as reader:
            written_table = reader.read_all()
        assert written_table.column_names == ["x", "y", "z", "chr", "coord"]
        assert written_table.schema.types == [pa.float64(), pa.float64(), pa.float64(), pa.string(), pa.int64()]
        assert written_table.num_rows == BASE_PAIRS
        assert set(written_table.column("chr").to_pylist()) == {"poly_CG"}
        genomic_starts = written_table.column("coord").to_numpy()
        assert np.array_equal(genomic_starts, np.arange(BASE_PAIRS, dtype=np.int64))
        written_xyz = np.column_stack([written_table.column(axis).to_numpy() for axis in ("x", "y", "z")])
        assert np.isfinite(written_xyz).all()
        summary = {
            "file": record["path"].name,
            "rows": written_table.num_rows,
            "x_range": (float(written_xyz[:, 0].min()), float(written_xyz[:, 0].max())),
            "y_range": (float(written_xyz[:, 1].min()), float(written_xyz[:, 1].max())),
            "z_range": (float(written_xyz[:, 2].min()), float(written_xyz[:, 2].max())),
            "coord_range": (int(genomic_starts[0]), int(genomic_starts[-1])),
        }
        validation_records.append(summary)
        print(summary)
        print("First three rows:", written_table.slice(0, 3).to_pylist())

    validation_records
    return


if __name__ == "__main__":
    app.run()
