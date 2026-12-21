# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["marimo", "pyarrow", "numpy", "MDAnalysis>=2.8"]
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
        # Li et al. (2026): tri-nucleosome MD structures → Arrow

        Convert [figshare 32145079](https://doi.org/10.6084/m9.figshare.32145079),
        accompanying **“Molecular dynamics guided all-atom reconstruction of cryo-ET
        maps reveals mechanisms of histone tail mediated chromatin compaction”**
        ([10.1038/s41467-026-77871-9](https://doi.org/10.1038/s41467-026-77871-9)).
        Each DNA base-pair trace becomes one Arrow IPC file readable by uchimata.

        The deposit contains three replicates of all-atom tri-nucleosome simulations,
        with and without histone tails. Both systems have 485 bp DNA (three 147 bp
        nucleosome cores and two 22 bp linkers). The 12 unique PDB snapshots and every
        frame of the six XTC trajectories are converted. Proteins are not genomic loci,
        so the all-atom models are reduced to one approximate center per base pair.
        Coordinates are in ångströms (Å); no alignment, periodic-image unwrapping, or
        centering is applied.
        """
    )
    return


@app.cell
def _():
    from pathlib import Path

    BASE_DIR = Path(__file__).resolve().parent
    DATA_DIR = BASE_DIR / "data"
    OUT_DIR = BASE_DIR / "out"
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(exist_ok=True)

    # None converts all 12 PDB snapshots and all 24,006 trajectory frames.
    # A non-negative integer caps the TOTAL number of output structures. Snapshots
    # come first, then frames. For example, 14 converts 12 PDBs and two XTC frames;
    # 2 converts only two PDBs and avoids the large XTC downloads altogether.
    # Lowering the cap does not delete outputs from earlier runs.
    MAX_STRUCTURES = None
    MAX_DOWNLOAD_BYTES = 5 * 1024**3

    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")

    return BASE_DIR, DATA_DIR, MAX_DOWNLOAD_BYTES, MAX_STRUCTURES, OUT_DIR, Path


@app.cell
def _(DATA_DIR, MAX_DOWNLOAD_BYTES, mo):
    # Unique files verified from https://api.figshare.com/v2/articles/32145079.
    # The listing contains a second entry for every PDB with the same name and MD5;
    # those duplicates are deliberately omitted. Tuple: name, file ID, bytes, MD5.
    SNAPSHOTS = (
        ("initial_notail_trj1.pdb", 64165720, 5_252_789, "1508c45eb5549f6212bb4f2440211c75"),
        ("initial_notail_trj2.pdb", 64165723, 5_252_789, "0605d43cfeae49858e03d1c286a141c9"),
        ("initial_notail_trj3.pdb", 64165681, 5_252_789, "3cdd76216c8282cb46f6b0120c55c61c"),
        ("initial_withtail_22bp_trj1.pdb", 64165684, 6_161_447, "1c4e8efa86a3d640a91d920537875ff4"),
        ("initial_withtail_22bp_trj2.pdb", 64165687, 6_161_447, "ed1fe970b0642b5ada9b83739d39ad56"),
        ("initial_withtail_22bp_trj3.pdb", 64165690, 6_161_447, "bf049328d269f929804ff788345e9d87"),
        ("final_notail_trj1.pdb", 64165657, 5_252_789, "7f1767e369fa0d9a47bdca5746f4d306"),
        ("final_notail_trj2.pdb", 64165660, 5_252_789, "824a88c0864458793e67c688e2361246"),
        ("final_notail_trj3.pdb", 64165663, 5_252_789, "1b13b61dc5fd35cec4501d07fc397069"),
        ("final_withtail_22bp_trj1.pdb", 64165702, 6_161_447, "201e21ce1e0c08198137cb16b7a91cde"),
        ("final_withtail_22bp_trj2.pdb", 64165705, 6_161_447, "4c388334b27b9904154c0d8c7fd23b08"),
        ("final_withtail_22bp_trj3.pdb", 64165708, 6_161_447, "b2a7d86fb493b1ae95c8c4aaedc4afaf"),
    )
    # The fifth item names the matching topology. Every XTC is below 1.2 GB.
    TRAJECTORIES = (
        ("notail_trj1.xtc", 64165747, 1_022_400_684, "e25643b1faebb6ab9755da7269689203", "initial_notail_trj1.pdb"),
        ("notail_trj2.xtc", 64165750, 1_023_770_008, "e48b6e943c30a564e11a6d326b0ee700", "initial_notail_trj2.pdb"),
        ("notail_trj3.xtc", 64165753, 1_021_715_972, "0012ae4729e8af80f89b9dad07178d25", "initial_notail_trj3.pdb"),
        ("withtail_22bp_trj1.xtc", 64165756, 1_192_360_652, "94b8f7fceb3b82ae6d13d22ecec5b6fb", "initial_withtail_22bp_trj1.pdb"),
        ("withtail_22bp_trj2.xtc", 64165759, 1_191_515_764, "caba76c8df7ee227c821ccb5b06c00b5", "initial_withtail_22bp_trj2.pdb"),
        ("withtail_22bp_trj3.xtc", 64165762, 1_191_016_420, "e837522ab7e90b16d7eeae0fc17b9ef6", "initial_withtail_22bp_trj3.pdb"),
    )
    SOURCE_BY_NAME = {item[0]: item for item in SNAPSHOTS + TRAJECTORIES}
    assert len(SOURCE_BY_NAME) == 18
    assert all(item[2] <= MAX_DOWNLOAD_BYTES for item in SOURCE_BY_NAME.values())

    snapshot_bytes = sum(item[2] for item in SNAPSHOTS)
    trajectory_bytes = sum(item[2] for item in TRAJECTORIES)
    mo.md(
        f"""
        ## Download the unique source files

        The 12 PDBs total **{snapshot_bytes / 1e6:.1f} MB** and the six XTCs total
        **{trajectory_bytes / 1e9:.2f} GB** ({(snapshot_bytes + trajectory_bytes) / 2**30:.2f} GiB
        combined). Downloads go to `{DATA_DIR.name}/`, use temporary `.part` files, and
        are checked against the figshare size and MD5. Valid cached files are reused.
        With a structure cap, XTCs beyond the cap are not downloaded.
        """
    )
    return SNAPSHOTS, SOURCE_BY_NAME, TRAJECTORIES


@app.cell
def _(DATA_DIR):
    import hashlib
    import os
    from urllib.request import Request, urlopen

    def file_md5(path):
        digest = hashlib.md5()
        with path.open("rb") as source:
            while block := source.read(4 * 1024 * 1024):
                digest.update(block)
        return digest.hexdigest()

    def download_source(record):
        """Download one manifest record atomically, or validate its cached copy."""
        name, file_id, expected_size, expected_md5 = record[:4]
        destination = DATA_DIR / name
        if destination.exists():
            if destination.stat().st_size != expected_size:
                raise ValueError(f"Wrong size for cached {destination}; delete it and rerun")
            if file_md5(destination) != expected_md5:
                raise ValueError(f"MD5 mismatch for cached {destination}; delete it and rerun")
            return destination

        url = f"https://ndownloader.figshare.com/files/{file_id}"
        temporary = destination.with_name(destination.name + ".part")
        temporary.unlink(missing_ok=True)
        try:
            request = Request(
                url, headers={"User-Agent": "li-2026-6ff32-arrow-converter/1.0"}
            )
            with urlopen(request, timeout=120) as response, temporary.open("wb") as out:
                downloaded = 0
                while block := response.read(4 * 1024 * 1024):
                    downloaded += len(block)
                    if downloaded > expected_size:
                        raise ValueError(f"Download exceeds expected size for {name}")
                    out.write(block)
            if downloaded != expected_size:
                raise ValueError(f"Incomplete download for {name}: {downloaded} bytes")
            if file_md5(temporary) != expected_md5:
                raise ValueError(f"MD5 mismatch after downloading {name}")
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return destination

    return download_source, os


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Recover base pairs and accession-local genomic positions

        The PDBs have blank chain IDs. Each DNA strand is nevertheless a contiguous run
        of 485 C1′ records numbered −242…242. The parser finds the reset in that local
        numbering, requires exactly two runs, and identifies the reference strand by
        sequence. The paper's Methods state that the DNA is *Homo sapiens* TP53-sequence
        **GenBank EU877045.1:2486–2970**. The embedded reference below was retrieved
        from NCBI and exactly matches PDB strand 2; reversing strand 1 gives its
        Watson–Crick complement. Assertions prevent silent conversion if this changes.

        Rows are ordered by the reference sequence. `chr` stores the accession
        `EU877045.1` as a sequence namespace (not `chr17`), and `coord` stores 2486…2970.
        These are accession-local positions, **not GRCh37/GRCh38 chromosome coordinates**.
        Each bead is the midpoint of the paired C1′ atoms, a robust approximation to a
        base-pair center that is unaffected by different nucleotide atom counts.
        """
    )
    return


@app.cell
def _():
    import numpy as np

    DNA_RESNAMES = {"DA", "DT", "DG", "DC"}
    BASE_TO_RESNAME = {"A": "DA", "C": "DC", "G": "DG", "T": "DT"}
    COMPLEMENT = {"DA": "DT", "DT": "DA", "DG": "DC", "DC": "DG"}
    REFERENCE_ACCESSION = "EU877045.1"
    REFERENCE_START = 2486
    REFERENCE_SEQUENCE = (
        "TGACACAATGCAGGATTCCTCCAAAATGATTTCCACCAATTCTGCCCTCACAGCTCTGGCTTGCAGAATTTTCCACCCCA"
        "AAATGTTAGTATCTACGGCACCAGGTCGGCGAGAATCCTGACTCTGCACCCTCCTCCCCAACTCCATTTCCTTTGCTTCC"
        "TCCGGCAGGCGGATTACTTGCCCTTACTTGTCATGGCGACTGTCCAGCTTTGTGCCAGGAGCCTCGCAGGGGTTGATGGG"
        "ATTGGGGTTTTCCCCTCCCATGTGCTCAAGACTGGCGCTAAAAGTTTTGAGCTTCTCAAAAGTCTAGAGCCACCGTCCAG"
        "GGAGCAGGTAGCTGCTGGGCTCCGGGGACACTTTGCGTTCGGGCTGGGAGCGTGCTTTCCACGACGGTGACACGCTTCCC"
        "TGGATTGGGTAAGCTCCTGACTGAACTTGATGAGTCCTCTCTGAGTCACGGGCTCTCGGCTCCGTGTATTTTCAGCTCGG"
        "GAAAA"
    )
    REFERENCE_RESNAMES = tuple(BASE_TO_RESNAME[base] for base in REFERENCE_SEQUENCE)
    GENOMIC_COORDS = np.arange(2486, 2971, dtype=np.int64)
    assert len(REFERENCE_SEQUENCE) == len(GENOMIC_COORDS) == 485

    def read_pdb_dna(path):
        """Return C1' atom pairing/topology and the PDB's 485 base-pair centers."""
        strands = [[]]
        atom_count = 0
        with path.open() as source:
            for line in source:
                if not line.startswith(("ATOM  ", "HETATM")):
                    continue
                atom_index = atom_count
                atom_count += 1
                resname = line[17:20].strip()
                if resname not in DNA_RESNAMES or line[12:16].strip() != "C1'":
                    continue
                residue_number = int(line[22:26])
                if strands[-1] and residue_number <= strands[-1][-1]["residue_number"]:
                    strands.append([])
                strands[-1].append(
                    {
                        "resname": resname,
                        "residue_number": residue_number,
                        "atom_index": atom_index,
                        "xyz": (
                            float(line[30:38]),
                            float(line[38:46]),
                            float(line[46:54]),
                        ),
                    }
                )

        if len(strands) != 2 or any(len(strand) != 485 for strand in strands):
            raise ValueError(f"Expected two 485-nucleotide DNA strands in {path}")
        for strand in strands:
            numbers = [record["residue_number"] for record in strand]
            if numbers != list(range(-242, 243)):
                raise ValueError(f"Unexpected local DNA residue numbering in {path}")

        sequences = [tuple(record["resname"] for record in strand) for strand in strands]
        reference_matches = [
            index for index, sequence in enumerate(sequences) if sequence == REFERENCE_RESNAMES
        ]
        if len(reference_matches) != 1:
            raise ValueError(f"Could not uniquely identify the GenBank reference strand in {path}")
        reference_index = reference_matches[0]
        other_index = 1 - reference_index
        reference = strands[reference_index]
        other_reversed = list(reversed(strands[other_index]))
        for other_record, reference_record in zip(other_reversed, reference, strict=True):
            if other_record["resname"] != COMPLEMENT[reference_record["resname"]]:
                raise ValueError(f"Non-complementary DNA pairing in {path}")

        # Axis 0 selects the two C1' atoms; axis 1 follows GenBank 2486…2970.
        pair_atom_indices = np.array(
            [
                [record["atom_index"] for record in other_reversed],
                [record["atom_index"] for record in reference],
            ],
            dtype=np.int64,
        )
        c1_xyz = np.array(
            [
                [record["xyz"] for record in other_reversed],
                [record["xyz"] for record in reference],
            ],
            dtype=np.float64,
        )
        centers = c1_xyz.mean(axis=0)
        topology = {
            "atom_count": atom_count,
            "pair_atom_indices": pair_atom_indices,
            "reference_strand": reference_index + 1,
        }
        return topology, centers

    return (
        GENOMIC_COORDS,
        REFERENCE_ACCESSION,
        REFERENCE_START,
        np,
        read_pdb_dna,
    )


@app.cell
def _(GENOMIC_COORDS, REFERENCE_ACCESSION, REFERENCE_START, np, os):
    import pyarrow as pa

    BASE_METADATA = {
        "source_doi": "10.6084/m9.figshare.32145079",
        "paper_doi": "10.1038/s41467-026-77871-9",
        "coordinate_units": "angstrom",
        "coordinate_reduction": "midpoint of the two C1' atoms in each Watson-Crick base pair",
        "sequence_reference": "GenBank EU877045.1:2486-2970 (accession-local, not assembly coordinates)",
        "conversion_version": "li-2026-6ff32-v1",
    }
    CHR_ARRAY = pa.array([REFERENCE_ACCESSION] * 485, type=pa.string())
    COORD_ARRAY = pa.array(GENOMIC_COORDS, type=pa.int64())

    def write_base_pairs(path, centers, source_name, frame=None, time_ps=None):
        """Write one 485-row Arrow IPC file atomically, preserving float64 XYZ."""
        centers = np.asarray(centers, dtype=np.float64)
        if centers.shape != (485, 3) or not np.isfinite(centers).all():
            raise ValueError(f"Invalid base-pair coordinates for {source_name}, frame={frame}")
        metadata = dict(BASE_METADATA, source_file=source_name)
        if frame is not None:
            metadata["frame"] = str(frame)
            metadata["time_ps"] = str(float(time_ps))
        schema = pa.schema(
            [
                pa.field("x", pa.float64(), nullable=False),
                pa.field("y", pa.float64(), nullable=False),
                pa.field("z", pa.float64(), nullable=False),
                pa.field("chr", pa.string(), nullable=False),
                pa.field("coord", pa.int64(), nullable=False),
            ],
            metadata={key.encode(): value.encode() for key, value in metadata.items()},
        )
        table = pa.Table.from_arrays(
            [
                pa.array(centers[:, 0], type=pa.float64()),
                pa.array(centers[:, 1], type=pa.float64()),
                pa.array(centers[:, 2], type=pa.float64()),
                CHR_ARRAY,
                COORD_ARRAY,
            ],
            schema=schema,
        )
        temporary = path.with_name(path.name + ".part")
        temporary.unlink(missing_ok=True)
        try:
            with pa.ipc.new_file(temporary, schema) as writer:
                writer.write_table(table)
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)

    return pa, write_base_pairs


@app.cell
def _(
    MAX_STRUCTURES,
    OUT_DIR,
    Path,
    SNAPSHOTS,
    download_source,
    read_pdb_dna,
    write_base_pairs,
):
    snapshot_log = []
    snapshot_limit = len(SNAPSHOTS) if MAX_STRUCTURES is None else min(
        MAX_STRUCTURES, len(SNAPSHOTS)
    )
    for record in SNAPSHOTS[:snapshot_limit]:
        source_path = download_source(record)
        topology, centers = read_pdb_dna(source_path)
        output_path = OUT_DIR / f"{Path(record[0]).stem}.arrow"
        write_base_pairs(output_path, centers, record[0])
        snapshot_log.append(
            {
                "source": record[0],
                "kind": "PDB snapshot",
                "structures": 1,
                "rows_per_structure": 485,
                "reference_strand": topology["reference_strand"],
                "first_output": output_path.name,
                "last_output": output_path.name,
                "minimum_xyz_angstrom": centers.min(axis=0).round(3).tolist(),
                "maximum_xyz_angstrom": centers.max(axis=0).round(3).tolist(),
            }
        )
    snapshot_count = len(snapshot_log)
    return snapshot_count, snapshot_log


@app.cell
def _(mo):
    mo.md(
        """
        ## Convert the deposited XTC frames

        MDAnalysis pairs each XTC with its matching initial PDB topology and exposes the
        native nanometre XTC coordinates as Å, matching the PDB parser. The same
        sequence-checked C1′ atom indices are used at every frame. Each frame becomes
        `out/<trajectory>__frame_<number>.arrow`; source frame and time in ps are stored
        in Arrow schema metadata. A full run converts all frames, including endpoints.
        The separately deposited initial/final PDBs are also retained as snapshots,
        although they reproduce those endpoints at PDB precision.
        """
    )
    return


@app.cell
def _(
    DATA_DIR,
    MAX_STRUCTURES,
    OUT_DIR,
    Path,
    SOURCE_BY_NAME,
    TRAJECTORIES,
    download_source,
    np,
    read_pdb_dna,
    snapshot_count,
    write_base_pairs,
):
    import MDAnalysis as mda

    def convert_trajectories():
        log = []
        remaining = None if MAX_STRUCTURES is None else MAX_STRUCTURES - snapshot_count
        if remaining is not None and remaining <= 0:
            return log

        for record in TRAJECTORIES:
            if remaining is not None and remaining <= 0:
                break
            topology_record = SOURCE_BY_NAME[record[4]]
            topology_path = download_source(topology_record)
            trajectory_path = download_source(record)
            topology, _ = read_pdb_dna(topology_path)

            universe = mda.Universe(str(topology_path), str(trajectory_path))
            try:
                if universe.atoms.n_atoms != topology["atom_count"]:
                    raise ValueError(f"Topology/XTC atom-count mismatch for {record[0]}")
                pair_indices = topology["pair_atom_indices"]
                selected = universe.atoms[pair_indices.reshape(-1)]
                if len(selected) != 970 or set(selected.names) != {"C1'"}:
                    raise ValueError(f"Could not select the expected DNA C1' atoms for {record[0]}")

                frame_count = len(universe.trajectory)
                convert_count = frame_count if remaining is None else min(
                    frame_count, remaining
                )
                minimum = np.full(3, np.inf)
                maximum = np.full(3, -np.inf)
                first_output = last_output = None
                for timestep in universe.trajectory[:convert_count]:
                    c1_xyz = selected.positions.reshape(2, 485, 3)
                    centers = c1_xyz.mean(axis=0, dtype=np.float64)
                    output_name = (
                        f"{Path(record[0]).stem}__frame_{timestep.frame:05d}.arrow"
                    )
                    write_base_pairs(
                        OUT_DIR / output_name,
                        centers,
                        record[0],
                        frame=timestep.frame,
                        time_ps=timestep.time,
                    )
                    minimum = np.minimum(minimum, centers.min(axis=0))
                    maximum = np.maximum(maximum, centers.max(axis=0))
                    first_output = first_output or output_name
                    last_output = output_name

                if convert_count:
                    log.append(
                        {
                            "source": record[0],
                            "kind": "XTC trajectory",
                            "frames_in_source": frame_count,
                            "structures": convert_count,
                            "rows_per_structure": 485,
                            "reference_strand": topology["reference_strand"],
                            "first_output": first_output,
                            "last_output": last_output,
                            "minimum_xyz_angstrom": minimum.round(3).tolist(),
                            "maximum_xyz_angstrom": maximum.round(3).tolist(),
                        }
                    )
                if remaining is not None:
                    remaining -= convert_count
            finally:
                universe.trajectory.close()
        return log

    trajectory_log = convert_trajectories()
    trajectory_count = sum(item["structures"] for item in trajectory_log)
    return trajectory_count, trajectory_log


@app.cell
def _(OUT_DIR, mo, np, pa, snapshot_count, snapshot_log, trajectory_count, trajectory_log):
    conversion_log = snapshot_log + trajectory_log
    total_structures = snapshot_count + trajectory_count
    all_minima = [item["minimum_xyz_angstrom"] for item in conversion_log]
    all_maxima = [item["maximum_xyz_angstrom"] for item in conversion_log]
    summary = {
        "structures_converted": total_structures,
        "rows_per_structure": 485,
        "total_rows": total_structures * 485,
        "coordinate_units": "angstrom",
        "minimum_xyz": np.min(all_minima, axis=0).tolist() if all_minima else None,
        "maximum_xyz": np.max(all_maxima, axis=0).tolist() if all_maxima else None,
        "chr": "EU877045.1 (sequence accession, not a chromosome name)",
        "coord": "2486…2970 (accession-local bp)",
    }

    # Inspect a small, diverse sample rather than displaying thousands of output paths.
    sample_names = []
    if conversion_log:
        candidates = [
            conversion_log[0]["first_output"],
            conversion_log[min(snapshot_count, len(conversion_log)) - 1]["last_output"],
            conversion_log[-1]["last_output"],
        ]
        sample_names = list(dict.fromkeys(candidates))
    validation = []
    for name in sample_names:
        table = pa.ipc.open_file(OUT_DIR / name).read_all()
        xyz = np.column_stack([table[column].to_numpy() for column in ("x", "y", "z")])
        assert table.num_rows == 485
        assert table.column_names == ["x", "y", "z", "chr", "coord"]
        assert table["coord"].to_pylist() == list(range(2486, 2971))
        assert set(table["chr"].to_pylist()) == {"EU877045.1"}
        validation.append(
            {
                "file": name,
                "rows": table.num_rows,
                "first_row": table.slice(0, 1).to_pylist()[0],
                "last_row": table.slice(484, 1).to_pylist()[0],
                "minimum_xyz": xyz.min(axis=0).round(3).tolist(),
                "maximum_xyz": xyz.max(axis=0).round(3).tolist(),
            }
        )

    mo.vstack(
        [
            mo.md("## Run summary and output checks"),
            mo.ui.table([summary]),
            mo.ui.table(conversion_log),
            mo.md("Sample outputs (first/last rows and coordinate ranges):"),
            mo.ui.table(validation),
        ]
    )
    return conversion_log, summary, total_structures, validation


if __name__ == "__main__":
    app.run()
