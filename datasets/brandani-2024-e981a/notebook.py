# /// script
# requires-python = ">=3.12"
# dependencies = ["marimo", "pyarrow", "numpy", "remotezip"]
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
        # Brandani et al. (2024): chromatin configurations to Arrow

        Convert the deposited one-frame models accompanying **“Multiscale Bayesian
        simulations reveal functional chromatin condensation of gene loci”**
        ([paper DOI](https://doi.org/10.1093/pnasnexus/pgae226)) from
        [Zenodo 11207120](https://doi.org/10.5281/zenodo.11207120). Each output is
        one structure in Apache Arrow IPC format, readable by uchimata.

        The 8.17 GB ZIP is **not** downloaded wholesale. HTTP Range requests retrieve
        its central directory and only the 652 PDB configurations, 193 LAMMPS data
        configurations, and two one-frame initial LAMMPS dumps (about 62 MiB before
        ZIP compression). The many multi-frame DCD, XTC, and trajectory-dump files
        are deliberately not expanded; see the final notes.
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

    # None converts every one-frame configuration. Set to a small integer for a trial.
    MAX_STRUCTURES = None
    SOURCE_URL = (
        "https://zenodo.org/api/records/11207120/files/"
        "HiC_metainference_data.zip/content"
    )
    ZIP_BYTES = 8_173_781_553
    ARCHIVE_ROOT = "HiC_metainference_data/"
    README_MEMBER = ARCHIVE_ROOT + "README.txt"
    INVENTORY_PATH = DATA_DIR / "zip_inventory.json"
    MAX_MEMBER_BYTES = 5 * 1024**3
    return (
        ARCHIVE_ROOT,
        BASE_DIR,
        DATA_DIR,
        INVENTORY_PATH,
        MAX_MEMBER_BYTES,
        MAX_STRUCTURES,
        OUT_DIR,
        README_MEMBER,
        SOURCE_URL,
        ZIP_BYTES,
    )


@app.cell
def _(mo):
    mo.md(
        """
        ## Read the remote ZIP directory

        `remotezip` uses byte ranges to inspect the archive. The resulting inventory
        is cached in `data/zip_inventory.json`. Static sources are recognized by their
        names: all `*.pdb`, `in.lammps`, `in.lammps_fit*`, `in.lammps_last_*`, and the
        two `in.dump` files. Binary restart files and trajectory files are not treated
        as additional static inputs. Output names retain the source path, replacing
        `/` with `__`, so same-named replicas in different directories cannot collide.
        """
    )
    return


@app.cell
def _(
    ARCHIVE_ROOT,
    DATA_DIR,
    INVENTORY_PATH,
    MAX_MEMBER_BYTES,
    MAX_STRUCTURES,
    OUT_DIR,
    SOURCE_URL,
    ZIP_BYTES,
):
    import json
    from pathlib import PurePosixPath

    from remotezip import RemoteZip as _RemoteZip

    def load_inventory():
        if INVENTORY_PATH.exists():
            rows = json.loads(INVENTORY_PATH.read_text())
            if rows and all({"name", "size", "compressed"} <= row.keys() for row in rows):
                return rows
        with _RemoteZip(SOURCE_URL) as archive:
            rows = [
                {
                    "name": item.filename,
                    "size": item.file_size,
                    "compressed": item.compress_size,
                    "method": item.compress_type,
                }
                for item in archive.infolist()
            ]
        temporary = INVENTORY_PATH.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(rows, indent=2))
        temporary.replace(INVENTORY_PATH)
        return rows

    def source_kind(name):
        basename = PurePosixPath(name).name
        if name.endswith(".pdb"):
            return "pdb"
        if basename == "in.lammps" or basename.startswith("in.lammps_"):
            return "lammps_data"
        if basename == "in.dump":
            return "lammps_dump"
        return None

    def output_name(name, kind):
        relative = name.removeprefix(ARCHIVE_ROOT)
        if kind in {"pdb", "lammps_dump"}:
            relative = str(PurePosixPath(relative).with_suffix(""))
        return relative.replace("/", "__") + ".arrow"

    inventory = load_inventory()
    by_name = {archive_row["name"]: archive_row for archive_row in inventory}
    if len(by_name) != len(inventory):
        raise ValueError("Duplicate member names in ZIP inventory")

    all_sources = []
    for archive_row in inventory:
        kind = source_kind(archive_row["name"])
        if kind is None:
            continue
        if not 0 < archive_row["size"] <= MAX_MEMBER_BYTES:
            raise ValueError(f"Unsafe or empty source member: {archive_row}")
        all_sources.append({**archive_row, "kind": kind, "arrow_name": output_name(archive_row["name"], kind)})
    all_sources.sort(key=lambda row: (row["kind"], row["name"]))
    if len({row["arrow_name"] for row in all_sources}) != len(all_sources):
        raise ValueError("Arrow output names are not unique")

    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")
    selected_sources = (
        all_sources if MAX_STRUCTURES is None else all_sources[:MAX_STRUCTURES]
    )
    print(f"Remote ZIP size: {ZIP_BYTES:,} bytes; directory entries: {len(inventory):,}")
    print(
        f"Static configurations: {len(all_sources):,}; selected: {len(selected_sources):,}; "
        f"uncompressed selected source bytes: {sum(source_row['size'] for source_row in selected_sources):,}"
    )
    return all_sources, by_name, inventory, selected_sources


@app.cell
def _(all_sources, inventory, mo, selected_sources):
    from collections import Counter

    counts = Counter(row["kind"] for row in all_sources)
    trajectory_counts = Counter(
        "DCD" if row["name"].endswith(".dcd")
        else "XTC" if row["name"].endswith(".xtc")
        else "trajectory LAMMPS dumps"
        for row in inventory
        if row["name"].endswith((".dcd", ".xtc", ".dump"))
        and not row["name"].endswith("/in.dump")
    )
    mo.vstack(
        [
            mo.md(
                f"Discovered **{len(all_sources)}** one-frame configurations: "
                + ", ".join(f"**{count} {kind}**" for kind, count in sorted(counts.items()))
                + f". Selected **{len(selected_sources)}** for conversion."
            ),
            mo.md("Multi-frame members left unexpanded: " + str(dict(trajectory_counts))),
        ]
    )
    return


@app.cell
def _(mo):
    mo.md(
        """
        ## Download only the selected members

        Files are cached under `data/members/` with their ZIP paths. A file already
        present with the expected uncompressed size is reused. Each fetched member is
        size-checked and renamed atomically. On a later run with complete caches, this
        step needs no network access (the cached inventory is also reused).
        """
    )
    return


@app.cell
def _(
    ARCHIVE_ROOT,
    DATA_DIR,
    README_MEMBER,
    SOURCE_URL,
    by_name,
    selected_sources,
):
    import os as _os_download
    import time

    from remotezip import RemoteZip as _RemoteZipDownload

    def member_cache_path(member):
        relative = member.removeprefix(ARCHIVE_ROOT)
        path = DATA_DIR / "members" / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    wanted = list(selected_sources)
    if README_MEMBER in by_name and README_MEMBER not in {row["name"] for row in wanted}:
        readme_row = by_name[README_MEMBER]
        wanted.append({**readme_row, "kind": "readme", "arrow_name": None})

    download_records = []
    missing = []
    for download_row in wanted:
        destination = member_cache_path(download_row["name"])
        if destination.exists() and destination.stat().st_size == download_row["size"]:
            download_records.append({"member": download_row["name"], "status": "cached"})
        else:
            destination.unlink(missing_ok=True)
            missing.append((download_row, destination))

    if missing:
        with _RemoteZipDownload(SOURCE_URL) as archive:
            for download_number, (download_row, destination) in enumerate(missing, start=1):
                payload = None
                for attempt in range(1, 6):
                    try:
                        payload = archive.read(download_row["name"])
                        if len(payload) != download_row["size"]:
                            raise IOError(
                                f"Short member: {len(payload):,} of {download_row['size']:,} bytes"
                            )
                        break
                    except Exception as error:
                        if attempt == 5:
                            raise RuntimeError(f"Could not fetch {download_row['name']}") from error
                        status = getattr(getattr(error, "response", None), "status_code", None)
                        delay = 30 if status == 429 else 2**attempt
                        print(f"Retry {attempt} for {download_row['name']}: {error}; wait {delay}s")
                        time.sleep(delay)
                temporary = destination.with_suffix(destination.suffix + ".part")
                try:
                    temporary.write_bytes(payload)
                    _os_download.replace(temporary, destination)
                finally:
                    temporary.unlink(missing_ok=True)
                download_records.append({"member": download_row["name"], "status": "downloaded"})
                # Each remotezip read may issue header and payload requests; pace the API.
                time.sleep(1.2)
                if download_number % 50 == 0 or download_number == len(missing):
                    print(f"Fetched {download_number}/{len(missing)} members")

    print(
        f"Ready: {len(download_records) - 1} selected structures plus README; "
        f"{len(missing)} downloaded, {len(download_records) - len(missing)} cached"
    )
    return download_records, member_cache_path


@app.cell
def _(mo):
    mo.md(
        """
        ## Parse beads and reconstruct genomic starts

        * **PDB:** read fixed-column `ATOM` coordinates and check consecutive residue
          numbers. Every deposited PDB selected here has one model (or no `MODEL`
          wrapper), so one source file is one structure.
        * **LAMMPS data / initial dump:** follow the authors' `tools1cpn.py`: retain only
          **atom type 1**, the nucleosome centers, in topology order. Type-2 DNA and
          type-3 ghost/orientation particles are not separate genomic beads.
        * **1 kb loci:** the Hi-C filenames and analysis notebooks define mm10 bin starts:
          Nanog `chr6:122600000`, Sox2 `chr3:34620000`, Pou5f1 `chr17:35420000`;
          successive beads advance by 1,000 bp.
        * **1CPN Nanog:** 50 nucleosomes represent `chr6` from 122,701,000 bp in
          200 bp steps, matching the associated 10 kb Micro-C file.

        `chr` and `coord` are omitted for the generic Sox2/Pou5f1 template and synthetic
        prior/copolymer/TTAGGG fibers. Coordinates are copied unchanged. In particular,
        the 1 kb PDB values are reduced simulation coordinates despite the PDB format's
        nominal ångström convention; no physical-unit rescaling is applied.
        """
    )
    return


@app.cell
def _(member_cache_path):
    import os as _os_convert

    import numpy as np
    import pyarrow as pa

    LOCI = (
        ("chromatin_1kb/nanog_locus/", "chr6", 122_600_000, 1_000, 200),
        ("chromatin_1kb/validation_sox2_pou5f1/trajs_sox2_", "chr3", 34_620_000, 1_000, 300),
        ("chromatin_1kb/validation_sox2_pou5f1/trajs_pou5f1_", "chr17", 35_420_000, 1_000, 300),
        ("chromatin_1cpn/n50nrl200/run_meta128_coverage13_all/", "chr6", 122_701_000, 200, 50),
    )

    def locus_for(member):
        for marker, chromosome, start, resolution, expected_beads in LOCI:
            if marker in member:
                return chromosome, start, resolution, expected_beads
        return None

    def check_xyz(xyz, member):
        values = np.asarray(xyz, dtype=np.float64)
        if values.ndim != 2 or values.shape[1] != 3 or values.shape[0] == 0:
            raise ValueError(f"No x/y/z bead array in {member}")
        if not np.isfinite(values).all():
            raise ValueError(f"Non-finite coordinate in {member}")
        return values

    def parse_pdb(text, member):
        xyz, residue_numbers, model_numbers = [], [], []
        active_model = None
        for line in text.splitlines():
            if line.startswith("MODEL"):
                fields = line.split()
                active_model = int(fields[1]) if len(fields) > 1 else len(model_numbers) + 1
                model_numbers.append(active_model)
            elif line.startswith("ENDMDL"):
                active_model = None
            elif line.startswith("ATOM"):
                if len(model_numbers) > 1:
                    raise ValueError(f"Multiple PDB models need separate outputs: {member}")
                try:
                    residue_numbers.append(int(line[22:26]))
                    xyz.append([float(line[30:38]), float(line[38:46]), float(line[46:54])])
                except ValueError as error:
                    raise ValueError(f"Bad PDB ATOM record in {member}: {line!r}") from error
        values = check_xyz(xyz, member)
        if residue_numbers != list(range(1, len(values) + 1)):
            raise ValueError(f"Nonconsecutive PDB residue numbers in {member}")
        return values, "PDB ATOM records in residue order"

    def parse_lammps_data(text, member):
        lines = text.splitlines()
        try:
            section = next(i for i, line in enumerate(lines) if line.split("#")[0].strip() == "Atoms")
        except StopIteration as error:
            raise ValueError(f"No Atoms section in {member}") from error
        xyz = []
        for line in lines[section + 1 :]:
            fields = line.split()
            if not fields:
                continue
            if not fields[0].isdigit():
                if xyz:
                    break
                continue
            if len(fields) < 5:
                raise ValueError(f"Bad LAMMPS atom line in {member}: {line!r}")
            if int(fields[1]) == 1:
                xyz.append([float(fields[2]), float(fields[3]), float(fields[4])])
        return check_xyz(xyz, member), "LAMMPS type-1 nucleosome centers in topology order"

    def parse_lammps_dump(text, member):
        lines = text.splitlines()
        atom_header = None
        xyz = []
        timesteps = []
        index = 0
        while index < len(lines):
            line = lines[index]
            if line == "ITEM: TIMESTEP":
                timesteps.append(int(lines[index + 1]))
            elif line.startswith("ITEM: ATOMS"):
                if atom_header is not None:
                    raise ValueError(f"Expected one initial frame, found another in {member}")
                atom_header = line.split()[2:]
                column = {name: atom_header.index(name) for name in ("id", "type", "x", "y", "z")}
                index += 1
                while index + 1 < len(lines) and not lines[index + 1].startswith("ITEM:"):
                    index += 1
                    fields = lines[index].split()
                    if int(fields[column["type"]]) == 1:
                        xyz.append([float(fields[column[axis]]) for axis in ("x", "y", "z")])
            index += 1
        if atom_header is None or len(timesteps) != 1:
            raise ValueError(f"Expected exactly one initial dump frame in {member}")
        return check_xyz(xyz, member), "initial LAMMPS dump; type-1 nucleosome centers in file order"

    def convert_source(row, out_dir):
        member = row["name"]
        path = member_cache_path(member)
        text = path.read_text(encoding="utf-8")
        if row["kind"] == "pdb":
            xyz, selection = parse_pdb(text, member)
            units = "published reduced 1-kb PDB coordinates (not rescaled)"
        elif row["kind"] == "lammps_data":
            xyz, selection = parse_lammps_data(text, member)
            units = "published LAMMPS real-unit coordinates (angstrom; not rescaled)"
        elif row["kind"] == "lammps_dump":
            xyz, selection = parse_lammps_dump(text, member)
            units = "published LAMMPS real-unit coordinates (angstrom; not rescaled)"
        else:
            raise ValueError(f"Unknown source kind: {row['kind']}")

        locus = locus_for(member)
        arrays = [pa.array(xyz[:, axis], type=pa.float64()) for axis in range(3)]
        names = ["x", "y", "z"]
        metadata = {
            b"paper_doi": b"10.1093/pnasnexus/pgae226",
            b"dataset_doi": b"10.5281/zenodo.11207120",
            b"source_archive": b"HiC_metainference_data.zip",
            b"source_member": member.encode(),
            b"source_kind": row["kind"].encode(),
            b"coordinate_units": units.encode(),
            b"bead_selection": selection.encode(),
        }
        if locus is not None:
            chromosome, start, resolution, expected_beads = locus
            if len(xyz) != expected_beads:
                raise ValueError(
                    f"{member}: {len(xyz)} beads but locus mapping expects {expected_beads}"
                )
            arrays.extend(
                [
                    pa.array([chromosome] * len(xyz), type=pa.string()),
                    pa.array(start + np.arange(len(xyz), dtype=np.int64) * resolution, type=pa.int64()),
                ]
            )
            names.extend(["chr", "coord"])
            metadata[b"genome_build"] = b"mm10"
            metadata[b"genomic_start_rule"] = (
                f"{start} + zero_based_bead_index * {resolution} bp".encode()
            )

        schema = pa.schema(
            [pa.field(name, array.type, nullable=False) for name, array in zip(names, arrays)],
            metadata=metadata,
        )
        table = pa.Table.from_arrays(arrays, schema=schema)
        destination = out_dir / row["arrow_name"]
        temporary = destination.with_suffix(".arrow.tmp")
        try:
            with pa.ipc.new_file(temporary, schema) as writer:
                writer.write_table(table)
            _os_convert.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return {
            "file": destination.name,
            "path": destination,
            "member": member,
            "kind": row["kind"],
            "rows": len(xyz),
            "mapped": locus is not None,
            "chromosome": locus[0] if locus else None,
            "start": locus[1] if locus else None,
            "resolution": locus[2] if locus else None,
        }

    return convert_source, np, pa


@app.cell
def _(MAX_STRUCTURES, OUT_DIR, convert_source, selected_sources):
    conversions = []
    for conversion_number, conversion_row in enumerate(selected_sources, start=1):
        conversions.append(convert_source(conversion_row, OUT_DIR))
        if conversion_number % 100 == 0 or conversion_number == len(selected_sources):
            print(f"Converted {conversion_number}/{len(selected_sources)} structures")
    print(f"MAX_STRUCTURES={MAX_STRUCTURES!r}; wrote {len(conversions)} Arrow files")
    return (conversions,)


@app.cell
def _(mo):
    mo.md(
        """
        ## Validate the Arrow outputs

        Every file is read back with `pyarrow.ipc.open_file`. Checks cover required
        types, row counts, finite coordinates, source metadata, and the exact genomic
        start progression. Coordinate ranges are calculated from the written values.
        """
    )
    return


@app.cell
def _(conversions, np, pa):
    validation = []
    for record in conversions:
        path = record["path"]
        with pa.ipc.open_file(path) as reader:
            table = reader.read_all()
        expected_names = ["x", "y", "z"] + (["chr", "coord"] if record["mapped"] else [])
        if table.column_names != expected_names:
            raise ValueError(f"{path.name}: unexpected columns {table.column_names}")
        if table.num_rows != record["rows"]:
            raise ValueError(f"{path.name}: row count changed")
        for axis in ("x", "y", "z"):
            if table.schema.field(axis).type != pa.float64():
                raise TypeError(f"{path.name}: {axis} is not float64")
        if record["mapped"]:
            if table.schema.field("chr").type != pa.string() or table.schema.field("coord").type != pa.int64():
                raise TypeError(f"{path.name}: incorrect genomic column types")
            coordinates = table["coord"].to_numpy(zero_copy_only=False)
            expected = record["start"] + np.arange(record["rows"], dtype=np.int64) * record["resolution"]
            if not np.array_equal(coordinates, expected):
                raise ValueError(f"{path.name}: genomic starts do not match the locus rule")
            if set(table["chr"].to_pylist()) != {record["chromosome"]}:
                raise ValueError(f"{path.name}: inconsistent chromosome")
        if table.schema.metadata[b"source_member"].decode() != record["member"]:
            raise ValueError(f"{path.name}: source metadata mismatch")

        result = {key: value for key, value in record.items() if key != "path"}
        for axis in ("x", "y", "z"):
            values = table[axis].to_numpy(zero_copy_only=False)
            if not np.isfinite(values).all():
                raise ValueError(f"{path.name}: non-finite {axis}")
            result[f"{axis}_range"] = (float(values.min()), float(values.max()))
        validation.append(result)
    return (validation,)


@app.cell
def _(conversions, mo, np, validation):
    from collections import defaultdict

    grouped = defaultdict(lambda: {"structures": 0, "rows": 0, "mapped": 0})
    for row in validation:
        group = row["chromosome"] or "synthetic / generic"
        grouped[group]["structures"] += 1
        grouped[group]["rows"] += row["rows"]
        grouped[group]["mapped"] += int(row["mapped"])

    lines = [
        "## Output summary",
        "",
        f"**{len(validation)} Arrow files**, **{sum(row['rows'] for row in validation):,} rows**; "
        f"`chr` and `coord` are present in **{sum(row['mapped'] for row in validation)}** files.",
        "",
        "| Group | Files | Rows | Files with genomic mapping |",
        "|---|---:|---:|---:|",
    ]
    lines.extend(
        f"| {group} | {values['structures']} | {values['rows']:,} | {values['mapped']} |"
        for group, values in sorted(grouped.items())
    )
    if validation:
        ranges = np.array([[row[f"{axis}_range"] for axis in "xyz"] for row in validation])
        lines.extend(
            [
                "",
                f"Global x/y/z minima: **{ranges[:, :, 0].min(axis=0).round(3).tolist()}**; "
                f"maxima: **{ranges[:, :, 1].max(axis=0).round(3).tolist()}**.",
            ]
        )
    print("\n".join(lines[2:]))
    for row in validation[:3]:
        print(row)

    preview = [
        {
            "file": row["file"],
            "rows": row["rows"],
            "columns": "x, y, z, chr, coord" if row["mapped"] else "x, y, z",
            "x_range": row["x_range"],
            "y_range": row["y_range"],
            "z_range": row["z_range"],
        }
        for row in validation[:20]
    ]
    mo.vstack([mo.md("\n".join(lines)), mo.md("First 20 converted structures:"), mo.ui.table(preview)])
    return


@app.cell
def _(mo):
    mo.md(
        """
        ## Scope and caveats

        This is a complete conversion of the deposit's **one-frame configuration files**,
        not of every trajectory frame. The archive additionally has 642 DCD files, one
        XTC file, and 192 multi-frame LAMMPS dumps. Expanding those would create hundreds
        of thousands of structures and require a much larger, multi-gigabyte download;
        their initial static configurations are already included where supplied. A future
        trajectory converter can reuse the parsers and locus rules above, adding one
        numerical frame suffix per Arrow filename.

        The 1CPN files contain 1,367 physical particles, but the authors' analysis code
        selects the 50 type-1 nucleosome centers as the genomic polymer. The other 1,317
        DNA/orientation particles are intentionally excluded. For 1 kb PDB files, all
        coarse-grained ATOM beads are genomic polymer beads. Coordinates remain exactly
        as published; no centering, unwrapping, rotation, or unit conversion is done.
        """
    )
    return


if __name__ == "__main__":
    app.run()
