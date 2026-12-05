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
        # NICG chromatin configurations → Arrow

        Convert initial configurations for Gu, Takada & Brandani,
        **“Physics-based nucleosome-resolution modeling of epigenetic-driven
        chromatin domain dynamics”** (*Nucleic Acids Research*, 2026,
        [10.1093/nar/gkag535](https://doi.org/10.1093/nar/gkag535)) from
        [BSMA entry 92](https://doi.org/10.51093/bsm-00092).

        The deposit links the study's 2025 preprint, but the requested NAR DOI is
        the published version of the same study. Coordinates stay in their published
        LAMMPS `real` units (ångströms).
        """
    )
    return


@app.cell
def _():
    from pathlib import Path

    BASE_DIR = Path(__file__).resolve().parent
    DATA_DIR = BASE_DIR / "data" / "NICG_simulations"
    OUT_DIR = BASE_DIR / "out"
    SOURCE_ROOT = "https://data.pdbj.org/bsma/92/NICG_simulations"
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(exist_ok=True)

    # None converts all 45 full-precision LAMMPS initial configurations.
    # Use a small non-negative integer for a quick trial.
    MAX_STRUCTURES = None

    # Also demonstrate DCD decoding on the small acetylated-unwrapping run.
    # The file contains 1,001 frames. Use None for every frame, or 0 to skip it.
    CONVERT_DCD_EXAMPLE = True
    MAX_DCD_FRAMES = 1
    MAX_DOWNLOAD_BYTES = 5 * 1024**3

    return (
        CONVERT_DCD_EXAMPLE,
        DATA_DIR,
        MAX_DCD_FRAMES,
        MAX_DOWNLOAD_BYTES,
        MAX_STRUCTURES,
        OUT_DIR,
        SOURCE_ROOT,
    )


@app.cell
def _():
    # Paths are relative to SOURCE_ROOT; sizes are from BSMA's release inventory.
    # LAMMPS data has three-decimal coordinates and includes Sox2 structures for
    # which no PDB was deposited. These 45 files total 49,384,663 bytes.
    SOURCE_FILES = (
        ("DNA_persistence/data.dna_q-0.35", 6_720),
        ("LLPS/data.chromatin_n12x45_box100x100x1000", 1_769_106),
        ("LLPS/data.chromatin_n4x90_box100x100x1000", 1_113_650),
        ("nucleosome_96mer/data/data.chromatin_n96.1", 303_902),
        ("nucleosome_96mer/data/data.chromatin_n96.2", 304_514),
        ("nucleosome_96mer/data/data.chromatin_n96.3", 304_552),
        ("nucleosome_96mer/data/data.chromatin_n96.4", 303_220),
        ("nucleosome_96mer/data/data.chromatin_n96.5", 304_626),
        ("nucleosome_96mer/data/data.chromatin_n96.6", 303_680),
        ("nucleosome_96mer/data/data.chromatin_n96.7", 303_018),
        ("nucleosome_96mer/data/data.chromatin_n96.8", 303_703),
        ("nucleosome_96mer/data/data.chromatin_n96.9", 303_308),
        ("nucleosome_96mer/data/data.chromatin_n96.10", 304_409),
        ("nucleosome_96mer/data/data.chromatin_n96.11", 303_617),
        ("nucleosome_96mer/data/data.chromatin_n96.12", 304_775),
        ("nucleosome_96mer/data/data.chromatin_n96.13", 303_856),
        ("nucleosome_96mer/data/data.chromatin_n96.14", 303_642),
        ("nucleosome_96mer/data/data.chromatin_n96.15", 304_432),
        ("nucleosome_96mer/data/data.chromatin_n96.16", 303_597),
        ("nucleosome_96mer/data/data.chromatin_n96.17", 304_425),
        ("nucleosome_96mer/data/data.chromatin_n96.18", 304_040),
        ("nucleosome_96mer/data/data.chromatin_n96.19", 304_497),
        ("nucleosome_96mer/data/data.chromatin_n96.20", 304_227),
        ("pou5f1/data/data.chromatin_pou5f1.1", 1_802_030),
        ("pou5f1/data/data.chromatin_pou5f1.2", 1_803_102),
        ("pou5f1/data/data.chromatin_pou5f1.3", 1_803_472),
        ("pou5f1/data/data.chromatin_pou5f1.4", 1_802_388),
        ("pou5f1/data/data.chromatin_pou5f1.5", 1_802_324),
        ("pou5f1/data/data.chromatin_pou5f1.6", 1_801_994),
        ("pou5f1/data/data.chromatin_pou5f1.7", 1_803_950),
        ("pou5f1/data/data.chromatin_pou5f1.8", 1_800_964),
        ("pou5f1/data/data.chromatin_pou5f1.9", 1_803_556),
        ("pou5f1_modified/data/data.chromatin_pou5f1.BRD4ko", 1_802_030),
        ("pou5f1_modified/data/data.chromatin_pou5f1.H14ko", 1_787_994),
        ("pou5f1_modified/data/data.chromatin_pou5f1.hyper", 1_802_030),
        ("sedimentation/H1/data.chromatin_H1q10", 34_694),
        ("sedimentation/ac/data.chromatin_n12", 32_725),
        ("sedimentation/wt/data.chromatin_n12", 32_725),
        ("sox2/data/data.chromatin_sox2.1", 3_738_437),
        ("sox2/data/data.chromatin_sox2.2", 3_738_437),
        ("sox2/data/data.chromatin_sox2.3", 3_736_108),
        ("sox2/data/data.chromatin_sox2.4", 3_738_026),
        ("sox2/data/data.chromatin_sox2.5", 3_738_167),
        ("unwrapping/ac/data.chromatin_gd0.35gn0.0", 5_003),
        ("unwrapping/canonical/data.chromatin_gd0.35gn0.00", 4_991),
    )
    AUXILIARY_FILES = (
        ("README.txt", 1_969),
        ("initial_structure/backmapping/chromatin_builder.py", 53_058),
    )
    DCD_EXAMPLE = ("unwrapping/ac/run.dcd", 680_956)
    DCD_TOPOLOGY = "unwrapping/ac/data.chromatin_gd0.35gn0.0"
    return AUXILIARY_FILES, DCD_EXAMPLE, DCD_TOPOLOGY, SOURCE_FILES


@app.cell
def _(mo):
    mo.md(
        """
        ## Download selected sources

        Files are cached under `data/NICG_simulations/`; exact-size matches are
        reused and interrupted downloads use `.part` files. The initial structures
        total **47.1 MiB**. The optional DCD example adds 665 KiB. No file over
        5 GiB is permitted. Deposited PDBs duplicate several LAMMPS configurations
        at lower precision, so they are not converted a second time.
        """
    )
    return


@app.cell
def _():
    import os
    import shutil
    import time
    from urllib.request import Request, urlopen

    def download_file(url, destination, expected_size, maximum_size):
        if expected_size > maximum_size:
            raise ValueError(f"Refusing {destination.name}: larger than 5 GiB")
        if destination.exists() and destination.stat().st_size == expected_size:
            return "cached"
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_name(destination.name + ".part")
        temporary.unlink(missing_ok=True)
        try:
            for attempt in range(1, 4):
                try:
                    request = Request(url, headers={"User-Agent": "nicg-arrow/1.0"})
                    with urlopen(request, timeout=180) as response:
                        length = response.headers.get("Content-Length")
                        if length is not None and int(length) != expected_size:
                            raise IOError(
                                f"Remote size changed: {length} vs {expected_size} bytes"
                            )
                        with temporary.open("wb") as output:
                            shutil.copyfileobj(response, output, length=1024**2)
                    actual_size = temporary.stat().st_size
                    if actual_size != expected_size:
                        raise IOError(
                            f"Short download: {actual_size:,} of {expected_size:,} bytes"
                        )
                    os.replace(temporary, destination)
                    return "downloaded"
                except Exception:
                    temporary.unlink(missing_ok=True)
                    if attempt == 3:
                        raise
                    time.sleep(attempt)
        finally:
            temporary.unlink(missing_ok=True)
        raise AssertionError("unreachable")

    return (download_file,)


@app.cell
def _(
    AUXILIARY_FILES,
    CONVERT_DCD_EXAMPLE,
    DATA_DIR,
    DCD_EXAMPLE,
    DCD_TOPOLOGY,
    MAX_DCD_FRAMES,
    MAX_DOWNLOAD_BYTES,
    MAX_STRUCTURES,
    SOURCE_FILES,
    SOURCE_ROOT,
    download_file,
):
    import re as _re

    for _value, _label in (
        (MAX_STRUCTURES, "MAX_STRUCTURES"),
        (MAX_DCD_FRAMES, "MAX_DCD_FRAMES"),
    ):
        if _value is not None and (
            isinstance(_value, bool) or not isinstance(_value, int) or _value < 0
        ):
            raise ValueError(f"{_label} must be None or a non-negative integer")

    def natural_key(source):
        return [
            int(token) if token.isdigit() else token.lower()
            for token in _re.split(r"(\d+)", source[0])
        ]

    ordered_sources = sorted(SOURCE_FILES, key=natural_key)
    selected_sources = ordered_sources[:MAX_STRUCTURES]
    requested = dict(selected_sources)
    requested.update(AUXILIARY_FILES)
    if CONVERT_DCD_EXAMPLE and MAX_DCD_FRAMES != 0:
        requested[DCD_EXAMPLE[0]] = DCD_EXAMPLE[1]
        requested[DCD_TOPOLOGY] = dict(SOURCE_FILES)[DCD_TOPOLOGY]

    downloaded = {}
    download_status = []
    for _relative, _expected_size in requested.items():
        _destination = DATA_DIR / _relative
        _status = download_file(
            f"{SOURCE_ROOT}/{_relative}",
            _destination,
            _expected_size,
            MAX_DOWNLOAD_BYTES,
        )
        downloaded[_relative] = _destination
        download_status.append(
            {"source": _relative, "bytes": _expected_size, "status": _status}
        )
        print(f"{_status:10s} {_expected_size:>10,} bytes  {_relative}")
    print(
        f"Selected {len(selected_sources)} of {len(SOURCE_FILES)} initial structures; "
        f"{len(requested)} files, {sum(requested.values()) / 1024**2:.1f} MiB."
    )
    return downloaded, download_status, selected_sources


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Read NICG topology and coordinates

        In a LAMMPS `Atoms` record, the first seven fields are serial, molecule,
        numeric atom type, charge, x, y, z. Some files append image flags, which
        are not spatial coordinates and are ignored. The 20 types come from the
        deposited `chromatin_builder.py`: linker DNA; canonical, acetylated, and
        BRD4-associated nucleosome beads; and H1. Each ordinary nucleosome has
        22 core beads (8 histone + 14 DNA), optionally followed by two H1 beads.
        The H1q10 sedimentation input identifies those H1 pairs by reuse of type 8
        with +5 charge; `bead_type` labels them H1 while `atom_type_id` stays 8.

        We also derive zero-based chain-local `bead_index`, one-based
        `nucleosome_index` for core/H1 beads, and one-based chain-local
        `linker_index` for linker beads. These are sequence labels, not genomic
        coordinates. Source atom order and serial numbers are retained.
        """
    )
    return


@app.cell
def _(OUT_DIR, SOURCE_ROOT):
    import math
    import re
    from pathlib import PurePosixPath

    import numpy as np
    import pyarrow as pa

    TYPE_NAMES = {
        1: "DLN", 2: "DNC", 3: "DEX", 4: "H2A", 5: "H2B",
        6: "H3", 7: "H4", 8: "DAN", 9: "DAE", 10: "A2A",
        11: "A2B", 12: "A3", 13: "A4", 14: "DBN", 15: "DBE",
        16: "B2A", 17: "B2B", 18: "B3", 19: "B4", 20: "H1",
    }
    CORE_TYPES = (
        [4, 5, 6, 7, 7, 6, 5, 4, 3] + [2] * 12 + [3],
        [10, 11, 12, 13, 13, 12, 11, 10, 9] + [8] * 12 + [9],
        [16, 17, 18, 19, 19, 18, 17, 16, 15] + [14] * 12 + [15],
    )

    def read_lammps_atoms(path):
        atoms = []
        with path.open(encoding="utf-8") as stream:
            declared_count = None
            for line in stream:
                match = re.fullmatch(r"\s*(\d+) atoms\s*", line)
                if match:
                    declared_count = int(match.group(1))
                if line.strip().startswith("Atoms"):
                    break
            else:
                raise ValueError(f"No Atoms section in {path}")
            if declared_count is None:
                raise ValueError(f"No atom count in {path}")

            for line in stream:
                fields = line.split()
                if not fields or line.lstrip().startswith("#"):
                    continue
                if fields[0] in {"Bonds", "Angles", "Velocities"}:
                    break
                if len(fields) < 7:
                    if len(atoms) == declared_count:
                        break
                    raise ValueError(f"Malformed atom row in {path}: {line!r}")
                try:
                    atom = (
                        int(fields[0]), int(fields[1]), int(fields[2]),
                        float(fields[3]), float(fields[4]), float(fields[5]),
                        float(fields[6]),
                    )
                except ValueError:
                    if len(atoms) == declared_count:
                        break
                    raise
                if atom[2] not in TYPE_NAMES or not all(map(math.isfinite, atom[3:])):
                    raise ValueError(f"Invalid atom in {path}: {atom}")
                atoms.append(atom)
                if len(atoms) == declared_count:
                    break

        if len(atoms) != declared_count or declared_count == 0:
            raise ValueError(
                f"{path}: read {len(atoms)} of {declared_count} declared atoms"
            )
        if [atom[0] for atom in atoms] != list(range(1, declared_count + 1)):
            raise ValueError(f"{path}: atom serials are not ordered 1..N")

        nucleosome_indices = [None] * declared_count
        linker_indices = [None] * declared_count
        chain_bead_indices = [None] * declared_count
        h1_positions = set()
        chains = {}
        for position, atom in enumerate(atoms):
            chains.setdefault(atom[1], []).append((position, atom))

        for chain_atoms in chains.values():
            nucleosome_index = 0
            linker_index = 0
            index = 0
            while index < len(chain_atoms):
                position, atom = chain_atoms[index]
                chain_bead_indices[position] = index
                if atom[2] == 1:  # linker DNA, including the pure-DNA system
                    linker_index += 1
                    linker_indices[position] = linker_index
                    index += 1
                    continue
                if index + 22 > len(chain_atoms) or tuple(
                    item[1][2] for item in chain_atoms[index:index + 22]
                ) not in map(tuple, CORE_TYPES):
                    raise ValueError(
                        f"{path}: unexpected nucleosome layout in chain {atom[1]} "
                        f"at atom {atom[0]}"
                    )
                end = index + 22
                if end + 1 < len(chain_atoms):
                    pair = [chain_atoms[j][1] for j in (end, end + 1)]
                    is_h1_pair = all(bead[2] == 20 for bead in pair) or all(
                        bead[2] == 8 and bead[3] == 5.0 for bead in pair
                    )
                    if is_h1_pair:
                        h1_positions.update(
                            chain_atoms[j][0] for j in (end, end + 1)
                        )
                        end += 2
                nucleosome_index += 1
                for core_position, _ in chain_atoms[index:end]:
                    chain_bead_indices[core_position] = core_position - chain_atoms[0][0]
                    nucleosome_indices[core_position] = nucleosome_index
                index = end

        return tuple(
            atom + (
                nucleosome_indices[position],
                linker_indices[position],
                chain_bead_indices[position],
                "H1" if position in h1_positions else TYPE_NAMES[atom[2]],
            )
            for position, atom in enumerate(atoms)
        )

    def arrow_name(relative):
        parts = [part for part in PurePosixPath(relative).parts if part != "data"]
        parts[-1] = parts[-1].removeprefix("data.")
        safe = [re.sub(r"[^A-Za-z0-9_.-]+", "_", part) for part in parts]
        return "__".join(safe) + ".arrow"

    def locus_metadata(relative):
        if relative.startswith("pou5f1/") or relative.startswith("pou5f1_modified/"):
            return (
                "chain 1 is the target mouse mm10 chr17:35484600-35534600 "
                "Pou5f1 region stated in the paper; chains 2-6 are background fibers"
            )
        if relative.startswith("sox2/"):
            return (
                "chain 1 is the target mouse mm10 chr3:34645000-34765000 "
                "Sox2 region stated in the paper; chains 2-6 are background fibers"
            )
        return "synthetic chromatin/DNA system; no reference-genome locus"

    def make_table(atoms, relative, structure_kind, xyz=None, extra_metadata=None):
        if xyz is None:
            xyz = np.asarray([atom[4:7] for atom in atoms], dtype=np.float64)
        else:
            xyz = np.asarray(xyz, dtype=np.float64)
            if xyz.shape != (len(atoms), 3):
                raise ValueError(f"Coordinate/topology mismatch for {relative}")
        if not np.isfinite(xyz).all():
            raise ValueError(f"Non-finite coordinates in {relative}")
        arrays = [
            pa.array(xyz[:, axis], type=pa.float64()) for axis in range(3)
        ] + [
            pa.array([atom[0] for atom in atoms], type=pa.int64()),
            pa.array([atom[10] for atom in atoms], type=pa.string()),
            pa.array([atom[2] for atom in atoms], type=pa.int64()),
            pa.array([atom[1] for atom in atoms], type=pa.int64()),
            pa.array([atom[9] for atom in atoms], type=pa.int64()),
            pa.array([atom[7] for atom in atoms], type=pa.int64()),
            pa.array([atom[8] for atom in atoms], type=pa.int64()),
            pa.array([atom[3] for atom in atoms], type=pa.float64()),
        ]
        names = [
            "x", "y", "z", "bead_serial", "bead_type", "atom_type_id",
            "chain_id", "bead_index", "nucleosome_index", "linker_index", "charge",
        ]
        metadata = {
            "paper_doi": "10.1093/nar/gkag535",
            "dataset_doi": "10.51093/bsm-00092",
            "source_file": relative,
            "source_url": f"{SOURCE_ROOT}/{relative}",
            "structure_kind": structure_kind,
            "coordinate_units": "angstrom; values unchanged from LAMMPS real units",
            "locus": locus_metadata(relative),
            "genomic_columns": (
                "chr and coord omitted: exact per-bead genomic assignments are not "
                "present in the deposit; sequence indices are not genomic positions"
            ),
        }
        if extra_metadata:
            metadata.update(extra_metadata)
        table = pa.Table.from_arrays(arrays, names=names)
        return table.replace_schema_metadata(
            {key.encode(): str(value).encode() for key, value in metadata.items()}
        )

    def write_arrow(table, destination):
        temporary = destination.with_suffix(".arrow.tmp")
        try:
            with pa.ipc.new_file(temporary, table.schema) as writer:
                writer.write_table(table)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)

    return arrow_name, make_table, np, pa, read_lammps_atoms, write_arrow


@app.cell
def _(
    OUT_DIR,
    arrow_name,
    downloaded,
    make_table,
    read_lammps_atoms,
    selected_sources,
    write_arrow,
):
    conversions = []
    output_names = set()
    for _relative, _ in selected_sources:
        _name = arrow_name(_relative)
        if _name in output_names:
            raise ValueError(f"Output name collision: {_name}")
        output_names.add(_name)
        _atoms = read_lammps_atoms(downloaded[_relative])
        _table = make_table(_atoms, _relative, "initial LAMMPS configuration")
        _destination = OUT_DIR / _name
        write_arrow(_table, _destination)
        conversions.append(
            {
                "file": _name,
                "source": _relative,
                "rows": _table.num_rows,
                "chains": len(set(_table["chain_id"].to_pylist())),
                "kind": "initial",
                "frame": None,
            }
        )
        print(f"Wrote {_name}: {_table.num_rows:,} beads")
    return (conversions,)


@app.cell
def _(mo):
    mo.md(
        """
        ## A small DCD trajectory example

        LAMMPS writes standard little-endian Fortran-record DCD files. The reader
        below checks the `CORD` header and atom count, skips the periodic-box
        record, and interleaves each frame's x/y/z float32 arrays in the atom order
        of the matching LAMMPS topology. Values are cast to Arrow float64 without
        changing their numerical values. Frame and timestep provenance are stored
        in schema metadata. This converts only the configured frames of the
        681-kB unwrapping example, not the other large raw trajectories.
        """
    )
    return


@app.cell
def _(
    CONVERT_DCD_EXAMPLE,
    DATA_DIR,
    DCD_EXAMPLE,
    DCD_TOPOLOGY,
    MAX_DCD_FRAMES,
    OUT_DIR,
    downloaded,
    make_table,
    np,
    read_lammps_atoms,
    write_arrow,
):
    import struct

    def read_dcd_frames(path, expected_atoms, maximum_frames):
        with path.open("rb") as stream:
            marker = stream.read(4)
            if len(marker) != 4:
                raise ValueError("Empty DCD file")
            if struct.unpack("<i", marker)[0] == 84:
                endian = "<"
            elif struct.unpack(">i", marker)[0] == 84:
                endian = ">"
            else:
                raise ValueError("Unsupported DCD header record")

            def read_record(optional=False):
                nonlocal marker
                if optional and not marker:
                    return None
                length = struct.unpack(endian + "i", marker)[0]
                if length < 0 or length > 2**30:
                    raise ValueError(f"Invalid DCD record length: {length}")
                payload = stream.read(length)
                trailer = stream.read(4)
                if len(payload) != length or len(trailer) != 4:
                    raise EOFError("Truncated DCD record")
                if struct.unpack(endian + "i", trailer)[0] != length:
                    raise ValueError("DCD record markers disagree")
                marker = stream.read(4)
                return payload

            header = read_record()
            if len(header) != 84 or header[:4] != b"CORD":
                raise ValueError("Expected a coordinate DCD with CORD header")
            control = struct.unpack(endian + "20i", header[4:84])
            declared_frames, first_step, step_interval = control[:3]
            read_record()  # title(s)
            atom_record = read_record()
            if len(atom_record) != 4:
                raise ValueError("Malformed DCD atom-count record")
            atom_count = struct.unpack(endian + "i", atom_record)[0]
            if atom_count != expected_atoms:
                raise ValueError(
                    f"DCD has {atom_count} atoms; topology has {expected_atoms}"
                )
            has_box = bool(control[10])
            frame_index = 0
            while maximum_frames is None or frame_index < maximum_frames:
                first = read_record(optional=True)
                if first is None:
                    break
                if has_box:
                    if len(first) not in {24, 48}:
                        raise ValueError("Unexpected DCD unit-cell record")
                    x_record = read_record()
                else:
                    x_record = first
                y_record = read_record()
                z_record = read_record()
                if any(
                    len(record) != atom_count * 4
                    for record in (x_record, y_record, z_record)
                ):
                    raise ValueError("DCD coordinate record has the wrong size")
                arrays = [
                    np.frombuffer(record, dtype=np.dtype(endian + "f4")).astype(
                        np.float64
                    )
                    for record in (x_record, y_record, z_record)
                ]
                yield (
                    frame_index,
                    first_step + frame_index * step_interval,
                    declared_frames,
                    np.column_stack(arrays),
                )
                frame_index += 1
            if maximum_frames is None and frame_index != declared_frames:
                raise ValueError(
                    f"Read {frame_index} frames; DCD header declares {declared_frames}"
                )

    dcd_conversions = []
    if CONVERT_DCD_EXAMPLE and MAX_DCD_FRAMES != 0:
        relative_dcd = DCD_EXAMPLE[0]
        topology = read_lammps_atoms(downloaded[DCD_TOPOLOGY])
        for _frame, _timestep, _total_frames, _xyz in read_dcd_frames(
            downloaded[relative_dcd], len(topology), MAX_DCD_FRAMES
        ):
            _name = "unwrapping__ac__run__" f"frame_{_frame:06d}.arrow"
            _table = make_table(
                topology,
                relative_dcd,
                "LAMMPS DCD trajectory frame",
                xyz=_xyz,
                extra_metadata={
                    "topology_source": DCD_TOPOLOGY,
                    "dcd_frame": _frame,
                    "dcd_frame_count": _total_frames,
                    "timestep": _timestep,
                    "dcd_precision": "float32 source coordinates, cast to float64",
                },
            )
            _destination = OUT_DIR / _name
            write_arrow(_table, _destination)
            dcd_conversions.append(
                {
                    "file": _name,
                    "source": relative_dcd,
                    "rows": _table.num_rows,
                    "chains": len(set(_table["chain_id"].to_pylist())),
                    "kind": "DCD frame",
                    "frame": _frame,
                }
            )
            print(
                f"Wrote {_name}: {_table.num_rows:,} beads, "
                f"timestep {_timestep} (frame {_frame + 1} of {_total_frames})"
            )
    return dcd_conversions, read_dcd_frames


@app.cell
def _(mo):
    mo.md(
        """
        ## Validate Arrow IPC output

        Every selected result is opened again. Coordinates must be finite float64;
        row counts must match conversion. `chr` and `coord` must be absent because
        the deposit does not contain exact genomic starts. The generic and
        background fibers remain in their files; no multi-chain model is flattened
        into a fictitious chromosome.
        """
    )
    return


@app.cell
def _(OUT_DIR, conversions, dcd_conversions, np, pa):
    validation = []
    first_rows = []
    for _index, _record in enumerate(conversions + dcd_conversions):
        _path = OUT_DIR / _record["file"]
        with pa.ipc.open_file(_path) as _reader:
            _table = _reader.read_all()
        if _table.num_rows != _record["rows"]:
            raise ValueError(f"{_path.name}: row count changed")
        if {"chr", "coord"}.intersection(_table.column_names):
            raise ValueError(f"{_path.name}: unsupported inferred genomic columns")
        _coordinates = []
        for _axis in ("x", "y", "z"):
            if _table.schema.field(_axis).type != pa.float64():
                raise TypeError(f"{_path.name}: {_axis} is not float64")
            _values = _table[_axis].to_numpy(zero_copy_only=False)
            if not np.isfinite(_values).all():
                raise ValueError(f"{_path.name}: non-finite {_axis}")
            _coordinates.append(_values)
        _checked = dict(_record)
        for _axis, _values in zip(("x", "y", "z"), _coordinates):
            _checked[f"{_axis}_range"] = (
                float(_values.min()), float(_values.max())
            )
        validation.append(_checked)
        if _index == 0:
            first_rows = _table.select(
                ["x", "y", "z", "bead_serial", "bead_type", "chain_id"]
            ).slice(0, 3).to_pylist()
        print(
            f"{_path.name}: {_table.num_rows:,} rows; "
            + "; ".join(
                f"{_axis}={_checked[f'{_axis}_range'][0]:.3f}.."
                f"{_checked[f'{_axis}_range'][1]:.3f}"
                for _axis in ("x", "y", "z")
            )
        )
    return first_rows, validation


@app.cell
def _(first_rows, mo, np, validation):
    if validation:
        global_min = np.array(
            [[row[f"{axis}_range"][0] for axis in "xyz"] for row in validation]
        ).min(axis=0)
        global_max = np.array(
            [[row[f"{axis}_range"][1] for axis in "xyz"] for row in validation]
        ).max(axis=0)
        rows = [
            {
                "file": row["file"],
                "kind": row["kind"],
                "frame": row["frame"],
                "rows": row["rows"],
                "chains": row["chains"],
                **{
                    f"{axis}_range": (
                        f"{row[f'{axis}_range'][0]:.3f} … "
                        f"{row[f'{axis}_range'][1]:.3f}"
                    )
                    for axis in "xyz"
                },
            }
            for row in validation
        ]
        display = mo.vstack(
            [
                mo.md(
                    f"Validated **{len(validation)} Arrow files** containing "
                    f"**{sum(row['rows'] for row in validation):,} beads**. "
                    f"Global x/y/z minima are `{global_min.round(3)}`; maxima are "
                    f"`{global_max.round(3)}` ångströms. `chr` and `coord` are "
                    "intentionally absent."
                ),
                mo.ui.table(rows),
                mo.md("First three rows of the first converted file:"),
                mo.ui.table(first_rows),
            ]
        )
    else:
        display = mo.md("No structures selected.")
    display
    return


if __name__ == "__main__":
    app.run()
