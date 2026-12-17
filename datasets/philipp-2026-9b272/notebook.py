# /// script
# requires-python = ">=3.12,<3.15"
# dependencies = ["marimo", "pyarrow", "numpy", "h5py"]
# ///

import marimo

__generated_with = "0.25.2"
app = marimo.App(width="medium")


@app.cell
def _(mo):
    mo.md(
        """
        # Dinoflagellate chromosome models → Arrow

        Convert the structures deposited by Philipp *et al.*, **3D Reconstruction
        of Dinoflagellate Chromosomes from Hi-C Data Challenges the Cholesteric
        Liquid Crystal Hypothesis** (*Nature Communications*, 2026), DOI
        [10.1038/s41467-026-78064-0](https://doi.org/10.1038/s41467-026-78064-0).
        The source is [Zenodo record 17913998](https://doi.org/10.5281/zenodo.17913998),
        published under CC-BY-4.0.

        The archive contains 1,100 final numbered text models: ten Hi-C-based IGM
        groups (including an older *B. minutum* set) and one synthetic cholesteric
        liquid-crystal (CLC) control group, with 100 models per group. Intermediate
        optimization checkpoints, contact matrices, and images are not structures
        selected for conversion.
        """
    )
    return


@app.cell
def _():
    from pathlib import Path

    import marimo as mo
    import numpy as np
    import pyarrow as pa

    BASE_DIR = Path(__file__).resolve().parent
    DATA_DIR = BASE_DIR / "data"
    OUT_DIR = BASE_DIR / "out"
    ARCHIVE_PATH = DATA_DIR / "IGM - zenodo.zip"
    RECORD_ID = 17913998
    EXPECTED_SIZE = 1_477_728_935
    EXPECTED_MD5 = "7645b17569335a239da85774a651c179"
    MAX_DOWNLOAD_BYTES = 5 * 1024**3

    # None converts all 1,100 models. Set to a small integer for a quick trial.
    # The limit applies to the total number of models, in the group order below.
    MAX_STRUCTURES = None

    DATA_DIR.mkdir(exist_ok=True)
    OUT_DIR.mkdir(exist_ok=True)
    return (
        ARCHIVE_PATH,
        DATA_DIR,
        EXPECTED_MD5,
        EXPECTED_SIZE,
        MAX_DOWNLOAD_BYTES,
        MAX_STRUCTURES,
        OUT_DIR,
        RECORD_ID,
        np,
        pa,
    )


@app.cell
def _(mo):
    mo.md(
        """
        ## Download the deposit

        Only the 1.38-GiB ZIP is downloaded (about 2.15 GiB uncompressed). Files
        are read directly from the archive, so it is not unpacked. An existing
        file with the expected size and MD5 is reused. Set `MAX_STRUCTURES` above
        to limit conversion, not the download: the models share this one archive.
        """
    )
    return


@app.cell
def _(
    ARCHIVE_PATH,
    EXPECTED_MD5,
    EXPECTED_SIZE,
    MAX_DOWNLOAD_BYTES,
    RECORD_ID,
):
    import hashlib
    import json as _json
    import urllib.request

    def md5sum(path):
        digest = hashlib.md5()
        with path.open("rb") as source:
            while chunk := source.read(8 * 1024**2):
                digest.update(chunk)
        return digest.hexdigest()

    def download_archive():
        if (
            ARCHIVE_PATH.exists()
            and ARCHIVE_PATH.stat().st_size == EXPECTED_SIZE
            and md5sum(ARCHIVE_PATH) == EXPECTED_MD5
        ):
            print(f"Using verified archive: {ARCHIVE_PATH.name}")
            return ARCHIVE_PATH
        if EXPECTED_SIZE > MAX_DOWNLOAD_BYTES:
            raise ValueError("The source archive exceeds the 5-GiB download limit")

        with urllib.request.urlopen(
            f"https://zenodo.org/api/records/{RECORD_ID}", timeout=60
        ) as response:
            record = _json.load(response)
        files = record.get("files", record.get("entries", []))
        matches = [item for item in files if item.get("key") == ARCHIVE_PATH.name]
        if len(matches) != 1:
            raise ValueError("Could not find IGM - zenodo.zip in the Zenodo record")
        source = matches[0]
        remote_size = int(source["size"])
        if remote_size != EXPECTED_SIZE or remote_size > MAX_DOWNLOAD_BYTES:
            raise ValueError(f"Unexpected or excessive archive size: {remote_size:,}")

        url = source["links"]["self"]
        partial = ARCHIVE_PATH.with_suffix(ARCHIVE_PATH.suffix + ".part")
        for attempt in range(1, 4):
            try:
                request = urllib.request.Request(
                    url, headers={"User-Agent": "dinoflagellate-arrow-converter/1.0"}
                )
                with urllib.request.urlopen(request, timeout=120) as response:
                    with partial.open("wb") as sink:
                        while chunk := response.read(4 * 1024**2):
                            sink.write(chunk)
                if partial.stat().st_size != EXPECTED_SIZE:
                    raise IOError("Downloaded archive has an incomplete size")
                actual_md5 = md5sum(partial)
                if actual_md5 != EXPECTED_MD5:
                    raise IOError(f"Archive checksum mismatch: {actual_md5}")
                partial.replace(ARCHIVE_PATH)
                print(f"Downloaded and verified {ARCHIVE_PATH.name}")
                return ARCHIVE_PATH
            except Exception:
                if attempt == 3:
                    raise
                print(f"Download attempt {attempt} failed; retrying")
        raise AssertionError("unreachable")

    archive_path = download_archive()
    return (archive_path,)


@app.cell
def _():
    from dataclasses import dataclass

    @dataclass(frozen=True)
    class GroupSpec:
        name: str
        folder: str
        template: str
        use_hss: bool = True
        xyz: str | None = None
        chromosome: str | None = None
        check_hss_coordinates: bool = True

    @dataclass
    class LoadedGroup:
        spec: GroupSpec
        members: dict
        chromosome: str | None
        starts: object
        rows: int

    root = "IGM - zenodo"
    GROUPS = (
        GroupSpec(
            "f_kawagutii_chr1_5kb_adaptive",
            f"{root}/f_kawagutii_chr1_5000_adaptive_coarsegrained_max_violations_0.075_1x",
            "IGM_f_kawagutii_chr1_5000_adaptive_coarsegrained_coordinates_{index}.txt",
        ),
        GroupSpec(
            "s_microadriaticum_chr1_5kb",
            f"{root}/s_microadriaticum_chr1_5000 - done",
            "IGM_s_microadriaticum_chr1_5000_coordinates_{index}.txt",
            use_hss=False,
            xyz="IGM_s_microadriaticum_chr1_5000_coordinates_0.xyz",
            chromosome="chr1_pilon",
        ),
        GroupSpec(
            "b_minutum_HIC_SCAFFOLD_2_5kb_final",
            f"{root}/b_minutum_chr1_5000",
            "coordinates_final/coordinates_{index}.txt",
        ),
        GroupSpec(
            "b_minutum_HIC_SCAFFOLD_2_5kb_old",
            f"{root}/b_minutum_chr1_5000",
            "coordinates_old/coordinates_{index}.txt",
            check_hss_coordinates=False,
        ),
        GroupSpec(
            "f_kawagutii_chr1_100kb",
            f"{root}/f_kawagutii_chr1_100000 - done",
            "coordinates_{index}.txt",
        ),
        GroupSpec(
            "f_kawagutii_chr2_100kb",
            f"{root}/f_kawagutii_chr2_100000 - done",
            "coordinates_{index}.txt",
        ),
        GroupSpec(
            "f_kawagutii_chr3_100kb",
            f"{root}/f_kawagutii_chr3_100000 - done",
            "coordinates_{index}.txt",
        ),
        GroupSpec(
            "s_microadriaticum_chr1_100kb",
            f"{root}/s_microadriaticum_chr1_100000 - done",
            "coordinates_{index}.txt",
        ),
        GroupSpec(
            "s_microadriaticum_chr2_100kb",
            f"{root}/s_microadriaticum_chr2_100000 - done",
            "coordinates_{index}.txt",
        ),
        GroupSpec(
            "s_microadriaticum_chr3_100kb",
            f"{root}/s_microadriaticum_chr3_100000 - done",
            "coordinates_{index}.txt",
        ),
        GroupSpec(
            "clc_control",
            f"{root}/CLC",
            "coordinates/coordinates_{index}.txt",
            use_hss=False,
        ),
    )
    return GROUPS, GroupSpec, LoadedGroup


@app.cell
def _(mo):
    mo.md(
        """
        ## Recover bead-to-genome mappings

        Numbered text files contain headerless, tab-delimited `x`, `y`, `z` rows.
        For groups with a final `igm-model.hss`, use its authoritative `index/start`
        array and the full chromosome label in `config_data`; do not infer bins from
        row counts. The final HSS coordinates also check the identity of text model
        0. `coordinates_old` uses the same input index but is not expected to match
        the final HSS coordinates.

        The *S. microadriaticum* 5-kb group has no HSS file. Its four-column XYZ
        export gives bin ends (5,000 through 19,280,000 bp) and exactly duplicates
        the XYZ columns of text model 0. Thus `coord = bin_end - 5,000`, giving
        zero-based bin starts. The XYZ file does not become a duplicate Arrow file.
        The CLC control lacks a chromosome/bin index, so its output has only XYZ.
        """
    )
    return


@app.cell
def _(GROUPS, LoadedGroup, archive_path, np):
    import io
    import json as _json
    import re
    from zipfile import ZipFile as _ZipFile

    import h5py

    def read_coordinates(archive, member):
        values = np.loadtxt(io.BytesIO(archive.read(member)), dtype=np.float64)
        if values.ndim != 2 or values.shape[1] != 3:
            raise ValueError(f"Expected three coordinate columns in {member}")
        if not np.isfinite(values).all():
            raise ValueError(f"Non-finite coordinates in {member}")
        return values

    def hss_metadata(archive, member):
        with io.BytesIO(archive.read(member)) as buffer:
            with h5py.File(buffer, "r") as hss:
                config = _json.loads(hss["config_data"][()].decode("utf-8"))
                chromosomes = config["genome"]["usechr"]
                if len(chromosomes) != 1:
                    raise ValueError(f"Expected one modeled chromosome in {member}")
                starts = np.asarray(hss["index/start"][...], dtype=np.int64)
                model_zero = np.asarray(hss["coordinates"][:, 0, :])
                nstruct = int(hss.attrs["nstruct"])
        return chromosomes[0], starts, model_zero, nstruct

    def load_groups():
        loaded = []
        with _ZipFile(archive_path) as archive:
            archive_names = set(archive.namelist())
            for spec in GROUPS:
                prefix = spec.folder + "/"
                pattern = re.compile(
                    re.escape(spec.template).replace(
                        r"\{index\}", r"(?P<index>[0-9]+)"
                    )
                )
                members = {}
                for name in archive_names:
                    if name.startswith(prefix):
                        match = pattern.fullmatch(name[len(prefix) :])
                        if match:
                            members[int(match["index"])] = name
                expected_ids = list(range(100))
                if sorted(members) != expected_ids:
                    raise ValueError(
                        f"{spec.name}: expected models 0–99, found {sorted(members)}"
                    )

                model_zero = read_coordinates(archive, members[0])
                chromosome = spec.chromosome
                starts = None
                if spec.use_hss:
                    hss_name = prefix + "igm-model.hss"
                    chromosome, starts, hss_zero, nstruct = hss_metadata(
                        archive, hss_name
                    )
                    if nstruct != 100 or len(starts) != len(model_zero):
                        raise ValueError(f"HSS/text dimensions disagree for {spec.name}")
                    if spec.check_hss_coordinates and not np.array_equal(
                        hss_zero, model_zero.astype(np.float32)
                    ):
                        raise ValueError(f"HSS/text model 0 disagree for {spec.name}")
                elif spec.xyz is not None:
                    xyz = np.loadtxt(
                        io.BytesIO(archive.read(prefix + spec.xyz)), dtype=np.float64
                    )
                    if xyz.shape != (len(model_zero), 4):
                        raise ValueError(f"Unexpected XYZ shape for {spec.name}")
                    if not np.array_equal(xyz[:, 1:], model_zero):
                        raise ValueError(f"XYZ/text model 0 disagree for {spec.name}")
                    ends = xyz[:, 0]
                    resolution = ends[0]
                    if (
                        resolution <= 0
                        or not np.all(np.diff(ends) == resolution)
                        or not np.all(ends == ends.astype(np.int64))
                    ):
                        raise ValueError(f"XYZ does not contain regular bin ends: {spec.name}")
                    starts = np.concatenate(([0], ends[:-1])).astype(np.int64)
                if starts is not None and (
                    np.any(starts < 0) or np.any(np.diff(starts) <= 0)
                ):
                    raise ValueError(f"Invalid genomic starts for {spec.name}")
                loaded.append(
                    LoadedGroup(spec, members, chromosome, starts, len(model_zero))
                )
        return loaded

    loaded_groups = load_groups()
    sources = []
    for _loaded_group in loaded_groups:
        for model in range(100):
            sources.append(
                {
                    "group": _loaded_group.spec.name,
                    "model": model,
                    "member": _loaded_group.members[model],
                    "chromosome": _loaded_group.chromosome,
                    "starts": _loaded_group.starts,
                    "rows": _loaded_group.rows,
                    "output": f"{_loaded_group.spec.name}_{model:03d}.arrow",
                }
            )
    if sum(item.rows > 0 for item in loaded_groups) != 11 or len(sources) != 1100:
        raise ValueError("The complete coordinate inventory was not found")
    return loaded_groups, read_coordinates, sources


@app.cell
def _(MAX_STRUCTURES, loaded_groups, mo, sources):
    if MAX_STRUCTURES is not None and MAX_STRUCTURES < 0:
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")
    selected_sources = sources[:MAX_STRUCTURES]
    inventory_lines = [
        f"### Inventory: {len(selected_sources):,} of {len(sources):,} models selected",
        "",
        "| Output group | Models | Beads/model | Chromosome | Genomic starts |",
        "| --- | ---: | ---: | --- | --- |",
    ]
    for _loaded_group in loaded_groups:
        inventory_lines.append(
            f"| `{_loaded_group.spec.name}` | {len(_loaded_group.members)} | {_loaded_group.rows:,} | "
            f"{_loaded_group.chromosome or '— (synthetic)'} | "
            f"{'0-based bp' if _loaded_group.starts is not None else 'not supplied'} |"
        )
    mo.md("\n".join(inventory_lines))
    return (selected_sources,)


@app.cell
def _(mo):
    mo.md(
        """
        ## Write one Arrow IPC file per model

        Coordinates are read from the published text (then stored as float64) and
        are not centered, rotated, or scaled. Each biological file contains
        `x`, `y`, `z`, `chr` (string), and `coord` (int64, zero-based genomic bin
        start in bp). CLC files omit the two genomic columns. Source paths are
        retained as Arrow schema metadata.
        """
    )
    return


@app.cell
def _(OUT_DIR, archive_path, np, pa, read_coordinates, selected_sources):
    from zipfile import ZipFile as _ZipFile

    def write_structure(archive, source):
        xyz = read_coordinates(archive, source["member"])
        if xyz.shape != (source["rows"], 3):
            raise ValueError(f"Unexpected row count in {source['member']}")
        arrays = [pa.array(xyz[:, i], type=pa.float64()) for i in range(3)]
        names = ["x", "y", "z"]
        if source["starts"] is not None:
            if len(source["starts"]) != len(xyz):
                raise ValueError(f"Bead/index length mismatch in {source['member']}")
            arrays.extend(
                [
                    pa.array([source["chromosome"]] * len(xyz), type=pa.string()),
                    pa.array(source["starts"], type=pa.int64()),
                ]
            )
            names.extend(["chr", "coord"])
        table = pa.Table.from_arrays(arrays, names=names)
        metadata = {
            b"source": source["member"].encode("utf-8"),
            b"source_doi": b"10.5281/zenodo.17913998",
            b"model_index": str(source["model"]).encode("ascii"),
            b"coordinate_units": b"as published; units not stated",
        }
        if source["starts"] is not None:
            metadata[b"coord_semantics"] = b"0-based genomic bin start in bp"
        table = table.replace_schema_metadata(metadata)

        destination = OUT_DIR / source["output"]
        temporary = destination.with_suffix(".arrow.tmp")
        with temporary.open("wb") as sink:
            with pa.ipc.new_file(sink, table.schema) as writer:
                writer.write_table(table)
        temporary.replace(destination)
        return destination

    written_files = []
    with _ZipFile(archive_path) as archive:
        for index, selected_source in enumerate(selected_sources, start=1):
            destination = write_structure(archive, selected_source)
            written_files.append(
                (selected_source["group"], destination, selected_source["rows"])
            )
            if index == 1 or index % 25 == 0 or index == len(selected_sources):
                print(
                    f"[{index:,}/{len(selected_sources):,}] Wrote "
                    f"{destination.name}: {selected_source['rows']:,} rows"
                )
    if len({path for _, path, _ in written_files}) != len(written_files):
        raise ValueError("Output filenames are not unique")
    return (written_files,)


@app.cell
def _(mo, np, pa, selected_sources, written_files):
    source_by_output = {source["output"]: source for source in selected_sources}
    aggregates = {}
    sample_tables = {}
    for group, path, expected_rows in written_files:
        with pa.ipc.open_file(str(path)) as reader:
            table = reader.read_all()
        expected_names = (
            ["x", "y", "z", "chr", "coord"]
            if source_by_output[path.name]["starts"] is not None
            else ["x", "y", "z"]
        )
        if table.column_names != expected_names or table.num_rows != expected_rows:
            raise ValueError(f"Schema or row-count check failed for {path.name}")
        sample_tables.setdefault(group, table.slice(0, 3))
        aggregate = aggregates.setdefault(
            group,
            {
                "files": 0,
                "rows": set(),
                "chromosomes": set(),
                "coord_min": None,
                "coord_max": None,
                **{
                    f"{axis}_{bound}": None
                    for axis in ("x", "y", "z")
                    for bound in ("min", "max")
                },
            },
        )
        aggregate["files"] += 1
        aggregate["rows"].add(table.num_rows)
        if "chr" in table.column_names:
            aggregate["chromosomes"].add(table["chr"][0].as_py())
            coords = table["coord"].combine_chunks().to_numpy(zero_copy_only=False)
            for bound, value in (("min", coords.min()), ("max", coords.max())):
                key = f"coord_{bound}"
                old = aggregate[key]
                aggregate[key] = value if old is None else getattr(np, bound)([old, value])
        for axis in ("x", "y", "z"):
            values = table[axis].combine_chunks().to_numpy(zero_copy_only=False)
            for bound, value in (("min", values.min()), ("max", values.max())):
                key = f"{axis}_{bound}"
                old = aggregate[key]
                aggregate[key] = value if old is None else getattr(np, bound)([old, value])

    if aggregates:
        summary_lines = [
            "## Arrow output check",
            "",
            "Ranges span every converted model in each group. Coordinates use the",
            "published model units, whose physical units are not stated in the source.",
            "",
            "| Group | Files | Rows/model | chr | coord range (bp) | x range | y range | z range |",
            "| --- | ---: | ---: | --- | --- | --- | --- | --- |",
        ]
        for group_name, aggregate in aggregates.items():
            rows = "/".join(str(value) for value in sorted(aggregate["rows"]))
            chromosomes = ", ".join(sorted(aggregate["chromosomes"])) or "—"
            coord_range = (
                f"{aggregate['coord_min']:,}–{aggregate['coord_max']:,}"
                if aggregate["coord_min"] is not None
                else "—"
            )
            xyz_ranges = [
                f"{aggregate[f'{axis}_min']:.3g}…{aggregate[f'{axis}_max']:.3g}"
                for axis in ("x", "y", "z")
            ]
            summary_lines.append(
                f"| `{group_name}` | {aggregate['files']} | {rows} | {chromosomes} | "
                + " | ".join([coord_range, *xyz_ranges])
                + " |"
            )
        result = mo.md("\n".join(summary_lines))
        for sample_path in (path for _, path, _ in written_files):
            sample_source = source_by_output[sample_path.name]
            if sample_source["model"] == 0:
                print(
                    f"\n{sample_path.name}\n"
                    f"{sample_tables[sample_source['group']].to_pylist()}"
                )
        result
    else:
        mo.md("No models selected; set `MAX_STRUCTURES` to a positive integer or `None`.")
    return


@app.cell
def _(mo):
    mo.md(
        """
        ## Caveats

        - The archive's `b_minutum_chr1_5000` directory is internally labeled
          `b_minutum_chr2` / `HIC_SCAFFOLD_2`. The latter metadata determines `chr`
          and the output names here; its short HDF5 `chromstr` field is truncated.
        - `coordinates_old` and `coordinates_final` are distinct 100-model sets.
          Prefer `final` for new analyses; `old` is retained for deposit completeness.
        - Assembly labels such as `chr1_name` and `chr1_pilon` are retained verbatim
          rather than silently normalized to `chr1`.
        - The paper describes a 20-Mb, 4,000-monomer CLC generator, but the deposited
          control files have 3,000 beads and no genomic index. Inventing `chr` or
          `coord` from those inconsistent descriptions would be unsafe.
        - Intermediate `.hss` optimization checkpoints are not additional final
          published structures and are not converted.
        """
    )
    return


if __name__ == "__main__":
    app.run()
