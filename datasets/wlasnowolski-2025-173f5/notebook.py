# /// script
# requires-python = ">=3.12"
# dependencies = ["marimo", "pyarrow", "numpy", "remotezip"]
# ///

import marimo

__generated_with = "0.20.2"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo

    mo.md(
        """
        # enhancer3D chromatin models → Arrow

        This notebook converts models from **Wlasnowolski et al., “enhancer3D:
        3D chromatin structures and enhancer-promoter distance profiles for
        archaic and modern human genomes”**, *Nucleic Acids Research* (2025),
        [10.1093/nar/gkaf1256](https://doi.org/10.1093/nar/gkaf1256).
        The data come from the paper's
        [enhancer3D download page](https://3dgnome.mini.pw.edu.pl/old/download_enhancer3D/).

        The human (hg38) structures were predicted with cudaMMC/3D-GNOME from
        CTCF ChIA-PET data for GM12878, H1-ESC, and HFFC6 cells. Regional
        ensembles compare reference chromatin with in-silico Denisovan or
        Neanderthal structural variants. Coordinates are in arbitrary model
        units, not physical ångströms despite the mmCIF container format.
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

    # Limit per regional archive for a quick run (for example, 1). None converts
    # all 323,200 regional structures and downloads all nine ZIPs (15.14 GB).
    MAX_STRUCTURES = None

    # The three full-chromosome downloads are actually tar.gz streams, not ZIPs.
    # Read only this many early members from each stream; never save the 15 GB
    # containers. One gives a manageable example of every cell line.
    FULL_CHROMOSOME_EXAMPLES = 1
    MAX_DOWNLOAD_BYTES = 5 * 1024**3

    DOWNLOAD_ROOT = (
        "https://3dgnome.mini.pw.edu.pl/old/download/enhancer3D/"
        "download_models3D/"
    )
    regional_sizes = {
        "GM12878": (1_737_350_266, 1_812_343_099, 1_718_498_328),
        "H1ESC": (1_714_792_749, 1_795_469_385, 1_711_746_843),
        "HFFC6": (1_513_015_099, 1_597_676_963, 1_537_281_398),
    }
    expected_regional_counts = {
        "GM12878": (37_100, 37_300, 35_200),
        "H1ESC": (36_700, 37_200, 35_100),
        "HFFC6": (35_100, 35_500, 34_000),
    }
    variants = ("Reference", "Denisovan", "Neanderthal")
    REGIONAL_SOURCES = []
    for cell_line, sizes in regional_sizes.items():
        for variant, size, expected_count in zip(
            variants, sizes, expected_regional_counts[cell_line], strict=True
        ):
            comparison = "Nean" if variant == "Neanderthal" else "Deni"
            filename = f"models3D_{cell_line}_{variant}.zip"
            REGIONAL_SOURCES.append(
                {
                    "key": f"{cell_line}_{variant}",
                    "cell_line": cell_line,
                    "variant": variant,
                    "kind": "regional",
                    "filename": filename,
                    "size": size,
                    "expected_count": expected_count,
                    "url": (
                        f"{DOWNLOAD_ROOT}archaic/{cell_line}/{comparison}/{filename}"
                    ),
                }
            )

    FULL_CHROMOSOME_SOURCES = []
    for cell_line, size in (
        ("GM12878", 15_879_242_802),
        ("H1ESC", 15_871_797_372),
        ("HFFC6", 15_639_983_549),
    ):
        filename = f"models3D_{cell_line}_full_chromosome.zip"
        FULL_CHROMOSOME_SOURCES.append(
            {
                "key": f"{cell_line}_full_chromosome",
                "cell_line": cell_line,
                "variant": "Reference",
                "kind": "full_chromosome",
                "filename": filename,
                "size": size,
                "url": f"{DOWNLOAD_ROOT}full_chromosomal/{filename}",
            }
        )

    return (
        DATA_DIR,
        FULL_CHROMOSOME_EXAMPLES,
        FULL_CHROMOSOME_SOURCES,
        MAX_DOWNLOAD_BYTES,
        MAX_STRUCTURES,
        OUT_DIR,
        REGIONAL_SOURCES,
    )


@app.cell
def _(mo):
    mo.md(
        """
        ## Download strategy

        A **limited** regional run uses HTTP range requests: it reads a ZIP's
        central directory and only the selected mmCIF members, caching those
        small files under `data/samples/`. It does not download the whole ZIP.
        With `MAX_STRUCTURES = None`, each regional ZIP is instead downloaded
        once to `data/archives/` (existing complete files are reused), and its
        members are decompressed one at a time without extracting the archive.

        The full-chromosome objects named `.zip` begin with gzip magic bytes and
        decompress to a tar stream. They have no ZIP central directory. The
        notebook therefore opens them as `tarfile` streams and stops after the
        requested early examples; it never attempts to download these 15 GB
        objects. Only the first stored models are examples, not a representative
        sample of chromosomes or ensemble members.
        """
    )
    return


@app.cell
def _(DATA_DIR, MAX_DOWNLOAD_BYTES, OUT_DIR):
    import os
    import re
    import shutil
    import urllib.request as _urllib_request
    from pathlib import PurePosixPath

    import numpy as np
    import pyarrow as pa
    import pyarrow.ipc as ipc

    REGIONAL_NAME = re.compile(
        r"loops_(chr[A-Za-z0-9]+)_(\d+)_(\d+)_(\d+)\.hcm\.smooth\.cif$"
    )
    FULL_NAME = re.compile(r"loops_(chr[A-Za-z0-9]+)_(\d+)\.hcm\.smooth\.cif$")

    def download_zip(source):
        """Download one regional ZIP atomically, refusing containers over 5 GiB."""
        expected_size = source["size"]
        if expected_size > MAX_DOWNLOAD_BYTES:
            raise ValueError(f"Refusing oversized download: {source['filename']}")
        destination = DATA_DIR / "archives" / source["filename"]
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists() and destination.stat().st_size == expected_size:
            print(f"Using cached archive: {source['filename']}")
            return destination
        if destination.exists():
            destination.unlink()

        request = _urllib_request.Request(
            source["url"], method="HEAD", headers={"User-Agent": "enhancer3d-arrow/1.0"}
        )
        with _urllib_request.urlopen(request, timeout=60) as response:
            remote_size = response.headers.get("Content-Length")
        if remote_size is not None and int(remote_size) != expected_size:
            raise ValueError(
                f"Remote size changed for {source['filename']}: "
                f"{remote_size} != {expected_size}"
            )

        partial = destination.with_suffix(".zip.part")
        for attempt in range(1, 4):
            try:
                print(
                    f"Downloading {source['filename']} "
                    f"({expected_size / 1e9:.2f} GB), attempt {attempt}"
                )
                request = _urllib_request.Request(
                    source["url"],
                    headers={
                        "User-Agent": "enhancer3d-arrow/1.0",
                        "Accept-Encoding": "identity",
                    },
                )
                with _urllib_request.urlopen(request, timeout=120) as response:
                    with partial.open("wb") as sink:
                        shutil.copyfileobj(response, sink, length=1024**2)
                actual_size = partial.stat().st_size
                if actual_size != expected_size:
                    raise OSError(
                        f"Incomplete download: {actual_size:,} of {expected_size:,} bytes"
                    )
                os.replace(partial, destination)
                return destination
            except Exception:
                if attempt == 3:
                    raise
                print("Download failed; restarting this archive")
        raise AssertionError("unreachable")

    def member_metadata(member_name, source):
        """Read genomic interval and ensemble number from the published filename."""
        basename = PurePosixPath(member_name).name
        match = (
            REGIONAL_NAME.fullmatch(basename)
            if source["kind"] == "regional"
            else FULL_NAME.fullmatch(basename)
        )
        if match is None:
            raise ValueError(f"Unrecognized model filename: {member_name}")
        if source["kind"] == "regional":
            chromosome, start, end, ensemble_member = match.groups()
            interval = (int(start), int(end))
        else:
            chromosome, ensemble_member = match.groups()
            interval = None
        output_name = f"{source['key']}__{basename[:-4]}.arrow"
        metadata = {
            "source_url": source["url"],
            "source_member": member_name,
            "cell_line": source["cell_line"],
            "genome_variant": source["variant"],
            "model_kind": source["kind"],
            "genome_assembly": "hg38",
            "chromosome": chromosome,
            "ensemble_member": ensemble_member,
            "coordinate_units": "arbitrary model units",
            "bead_order": "_atom_site.label_seq_id, preserved as row order",
        }
        if interval is not None:
            metadata["filename_interval_bp"] = f"{interval[0]}-{interval[1]}"
        return basename, chromosome, interval, output_name, metadata

    def read_mmcif(stream, member_name):
        """Parse the simple one-chain atom_site loop written by cudaMMC."""
        atom_fields = []
        xyz = []
        for raw_line in stream:
            line = raw_line.decode("utf-8").strip()
            if line.startswith("_atom_site."):
                atom_fields.append(line.split()[0])
            elif line.startswith("ATOM "):
                if not atom_fields:
                    raise ValueError(f"Atom row before atom_site header in {member_name}")
                columns = {name: index for index, name in enumerate(atom_fields)}
                required = (
                    "_atom_site.Cartn_x",
                    "_atom_site.Cartn_y",
                    "_atom_site.Cartn_z",
                    "_atom_site.label_seq_id",
                )
                if any(name not in columns for name in required):
                    raise ValueError(f"Missing coordinate or bead field in {member_name}")
                fields = line.split()
                try:
                    bead_id = int(fields[columns["_atom_site.label_seq_id"]])
                    point = tuple(
                        float(fields[columns[f"_atom_site.Cartn_{axis}"]])
                        for axis in "xyz"
                    )
                except (IndexError, ValueError) as error:
                    raise ValueError(f"Malformed atom row in {member_name}: {line}") from error
                if bead_id != len(xyz) + 1:
                    raise ValueError(
                        f"Non-sequential bead IDs in {member_name}: "
                        f"expected {len(xyz) + 1}, found {bead_id}"
                    )
                xyz.append(point)
        coordinates = np.asarray(xyz, dtype=np.float64)
        if coordinates.ndim != 2 or coordinates.shape[1] != 3 or not len(coordinates):
            raise ValueError(f"No bead coordinates found in {member_name}")
        if not np.isfinite(coordinates).all():
            raise ValueError(f"Non-finite coordinate in {member_name}")
        return coordinates

    def cache_member(stream, destination, expected_size):
        if destination.exists() and destination.stat().st_size == expected_size:
            return destination, True
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_suffix(".cif.part")
        try:
            with temporary.open("wb") as sink:
                shutil.copyfileobj(stream, sink, length=1024**2)
            if temporary.stat().st_size != expected_size:
                raise OSError(f"Short read while caching {destination.name}")
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return destination, False

    def write_and_summarize(cif_source, arrow_path, chromosome, metadata, status):
        """Write one Arrow IPC file atomically, then reopen it for validation."""
        if isinstance(cif_source, (str, bytes, os.PathLike)):
            with open(cif_source, "rb") as stream:
                coordinates = read_mmcif(stream, str(cif_source))
        else:
            coordinates = read_mmcif(cif_source, metadata["source_member"])
        table = pa.Table.from_arrays(
            [
                pa.array(coordinates[:, 0], type=pa.float64()),
                pa.array(coordinates[:, 1], type=pa.float64()),
                pa.array(coordinates[:, 2], type=pa.float64()),
                pa.array([chromosome] * len(coordinates), type=pa.string()),
            ],
            names=["x", "y", "z", "chr"],
        )
        table = table.replace_schema_metadata(
            {key.encode(): value.encode() for key, value in metadata.items()}
        )
        temporary = arrow_path.with_suffix(".arrow.tmp")
        try:
            with temporary.open("wb") as sink:
                with ipc.new_file(sink, table.schema) as writer:
                    writer.write_table(table)
            os.replace(temporary, arrow_path)
        finally:
            temporary.unlink(missing_ok=True)
        return summarize_arrow(arrow_path, metadata, status)

    def summarize_arrow(arrow_path, metadata, status):
        with ipc.open_file(str(arrow_path)) as reader:
            table = reader.read_all()
        if table.column_names != ["x", "y", "z", "chr"]:
            raise ValueError(f"Unexpected schema in {arrow_path}: {table.schema}")
        if table.num_rows == 0:
            raise ValueError(f"Empty Arrow structure: {arrow_path}")
        chromosomes = set(table["chr"].to_pylist())
        result = {
            "path": arrow_path,
            "file": arrow_path.name,
            "kind": metadata["model_kind"],
            "source": f"{metadata['cell_line']} / {metadata['genome_variant']}",
            "rows": table.num_rows,
            "chr": ", ".join(sorted(chromosomes)),
            "coord": "coord" in table.column_names,
            "status": status,
        }
        for axis in "xyz":
            values = table[axis].to_numpy(zero_copy_only=False)
            result[f"{axis}_range"] = (float(values.min()), float(values.max()))
        return result

    return (
        cache_member,
        download_zip,
        ipc,
        member_metadata,
        np,
        pa,
        summarize_arrow,
        write_and_summarize,
    )


@app.cell
def _(mo):
    mo.md(
        """
        ## Coordinates and genomic mapping

        `x`, `y`, and `z` are copied from `_atom_site.Cartn_x/y/z` without
        rescaling. `CA`/`ALA` labels are polymer-bead placeholders. `chr` comes
        from the model filename. Each file is one ensemble member, even though
        `_atom_site.pdbx_PDB_model_num` is always `1`; the true member number is
        the trailing number in the filename and is retained in Arrow metadata.

        **No `coord` column is written.** The mmCIF rows have bead ordinals but
        no base-pair starts. Regional bead counts are not consistent with a
        fixed bin width (for example, a roughly 2 Mb interval can have 19 or
        about 2,000 beads), and the main help describes variable bead sizes.
        Interpolating across the filename interval would therefore invent
        genomic locations. For regional models, the filename interval and the
        fact that row order is `_atom_site.label_seq_id` are preserved in Arrow
        schema metadata. A future converter should add `coord` only after
        obtaining the model's actual bead-to-anchor mapping.

        Output names use the **external download's** cell line and variant.
        This deliberately avoids internal names such as `models3D_HFFC6_Deni`
        in the Reference ZIP and `..._Deni_mod` in the Denisovan ZIP.
        """
    )
    return


@app.cell
def _(
    DATA_DIR,
    OUT_DIR,
    cache_member,
    download_zip,
    member_metadata,
    summarize_arrow,
    write_and_summarize,
):
    import urllib.request
    import zipfile

    from remotezip import RemoteZip

    def output_path(source, member_name):
        basename, chromosome, interval, output_name, metadata = member_metadata(
            member_name, source
        )
        return (
            OUT_DIR / output_name,
            basename,
            chromosome,
            interval,
            metadata,
        )

    def existing_or_none(arrow_path, metadata):
        if not arrow_path.exists():
            return None
        try:
            return summarize_arrow(arrow_path, metadata, "existing Arrow")
        except Exception:
            arrow_path.unlink()  # also protects against interrupted older runs
            return None

    def convert_zip_members(archive, source, limit, remote):
        members = [info for info in archive.infolist() if info.filename.endswith(".cif")]
        if limit is None and len(members) != source["expected_count"]:
            raise ValueError(
                f"Unexpected member count in {source['filename']}: "
                f"{len(members)} != {source['expected_count']}"
            )
        selected = members if limit is None else members[:limit]
        results = []
        for index, info in enumerate(selected, start=1):
            arrow_path, basename, chromosome, _, metadata = output_path(
                source, info.filename
            )
            existing = existing_or_none(arrow_path, metadata)
            if existing is not None:
                results.append(existing)
            elif remote:
                sample_path = DATA_DIR / "samples" / source["key"] / basename
                if sample_path.exists() and sample_path.stat().st_size == info.file_size:
                    cached = True
                else:
                    with archive.open(info) as stream:
                        sample_path, cached = cache_member(
                            stream, sample_path, info.file_size
                        )
                results.append(
                    write_and_summarize(
                        sample_path,
                        arrow_path,
                        chromosome,
                        metadata,
                        "cached mmCIF" if cached else "range download",
                    )
                )
            else:
                with archive.open(info) as stream:
                    results.append(
                        write_and_summarize(
                            stream,
                            arrow_path,
                            chromosome,
                            metadata,
                            "ZIP member",
                        )
                    )
            if limit is not None or index == 1 or index % 100 == 0:
                print(
                    f"{source['key']}: {index}/{len(selected)} — "
                    f"{results[-1]['rows']:,} rows ({results[-1]['status']})",
                    flush=True,
                )
        return results

    def process_regional(source, limit):
        if limit == 0:
            return []
        if limit is None:
            archive_path = download_zip(source)
            with zipfile.ZipFile(archive_path) as archive:
                return convert_zip_members(archive, source, limit, remote=False)
        with RemoteZip(source["url"]) as archive:
            return convert_zip_members(archive, source, limit, remote=True)

    def process_full_chromosome(source, limit):
        """Read early mmCIF members from a gzip tar stream with a misleading .zip name."""
        if limit == 0:
            return []
        import tarfile

        request = urllib.request.Request(
            source["url"],
            headers={
                "User-Agent": "enhancer3d-arrow/1.0",
                "Accept-Encoding": "identity",
            },
        )
        print(f"Streaming early full-chromosome members for {source['cell_line']}")
        results = []
        with urllib.request.urlopen(request, timeout=120) as response:
            with tarfile.open(fileobj=response, mode="r|gz") as archive:
                for member in archive:
                    if not member.isfile() or not member.name.endswith(".cif"):
                        continue
                    arrow_path, basename, chromosome, _, metadata = output_path(
                        source, member.name
                    )
                    existing = existing_or_none(arrow_path, metadata)
                    if existing is not None:
                        results.append(existing)
                    else:
                        sample_path = DATA_DIR / "samples" / source["key"] / basename
                        stream = archive.extractfile(member)
                        if stream is None:
                            raise OSError(f"Cannot read tar member {member.name}")
                        with stream:
                            sample_path, cached = cache_member(
                                stream, sample_path, member.size
                            )
                        results.append(
                            write_and_summarize(
                                sample_path,
                                arrow_path,
                                chromosome,
                                metadata,
                                "cached mmCIF" if cached else "tar.gz stream",
                            )
                        )
                    print(
                        f"{source['key']}: {len(results)}/{limit} — {member.name}, "
                        f"{results[-1]['rows']:,} rows ({results[-1]['status']})",
                        flush=True,
                    )
                    if len(results) >= limit:
                        break
        if len(results) != limit:
            raise RuntimeError(
                f"Only found {len(results)} of {limit} requested models in {source['url']}"
            )
        return results

    return existing_or_none, output_path, process_full_chromosome, process_regional


@app.cell
def _(mo):
    mo.md(
        """
        ## Convert and verify

        Every selected mmCIF becomes `out/<cell>_<variant>__<model>.arrow` via
        `pyarrow.ipc.new_file`. Files have `x`, `y`, `z` (`float64`) and `chr`
        (`string`). Each output is reopened to check its schema, count rows,
        and calculate coordinate ranges. Existing valid outputs are reused.
        """
    )
    return


@app.cell
def _(
    FULL_CHROMOSOME_EXAMPLES,
    FULL_CHROMOSOME_SOURCES,
    MAX_STRUCTURES,
    REGIONAL_SOURCES,
    process_full_chromosome,
    process_regional,
):
    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")
    if not isinstance(FULL_CHROMOSOME_EXAMPLES, int) or FULL_CHROMOSOME_EXAMPLES < 0:
        raise ValueError("FULL_CHROMOSOME_EXAMPLES must be a non-negative integer")

    results = []
    for source in REGIONAL_SOURCES:
        print(f"Processing {source['key']}", flush=True)
        results.extend(process_regional(source, MAX_STRUCTURES))
    for source in FULL_CHROMOSOME_SOURCES:
        results.extend(process_full_chromosome(source, FULL_CHROMOSOME_EXAMPLES))
    print(f"Selected outputs: {len(results):,}", flush=True)
    return (results,)


@app.cell
def _(ipc, mo, np, results):
    if not results:
        summary = mo.md("No structures selected; choose a positive limit.")
    else:
        ranges = np.asarray(
            [[record[f"{axis}_range"] for axis in "xyz"] for record in results]
        )
        global_min = ranges[:, :, 0].min(axis=0)
        global_max = ranges[:, :, 1].max(axis=0)
        lines = [
            f"**{len(results):,} Arrow files**, "
            f"**{sum(record['rows'] for record in results):,} rows** total.  ",
            f"Global x/y/z minima: `{np.round(global_min, 3)}`; "
            f"maxima: `{np.round(global_max, 3)}`.  ",
            "`chr` is filled in every file. `coord` is absent because exact "
            "per-bead base-pair starts are not published.",
            "",
            "| File | Kind | Source | Rows | x range | y range | z range | Status |",
            "|---|---|---|---:|---|---|---|---|",
        ]
        for record in results[:30]:
            lines.append(
                f"| {record['file']} | {record['kind']} | {record['source']} | "
                f"{record['rows']:,} | "
                + " | ".join(
                    f"{record[f'{axis}_range'][0]:.3f} … "
                    f"{record[f'{axis}_range'][1]:.3f}"
                    for axis in "xyz"
                )
                + f" | {record['status']} |"
            )
        if len(results) > 30:
            lines.append(f"| … | {len(results) - 30:,} more files not shown | | | | | | |")
        summary = mo.md("\n".join(lines))

        print("\n".join(lines[:3]))
        for record in results:
            print(
                record["file"], f"rows={record['rows']:,}", record["chr"],
                {axis: record[f"{axis}_range"] for axis in "xyz"},
                f"coord={record['coord']}",
            )
        for record in results[:2]:
            with ipc.open_file(str(record["path"])) as reader:
                preview = reader.read_all().slice(0, 3)
            print(f"\n{record['file']} schema:\n{preview.schema}")
            print("First three rows:", preview.to_pylist())
    summary
    return


@app.cell
def _(mo):
    mo.md(
        """
        ## Scope and next steps

        - All nine regional archives are supported. An unrestricted run converts
          323,200 structures and needs substantial time and output storage; use
          a small `MAX_STRUCTURES` first.
        - One early model per full-chromosome tar.gz stream is converted by
          default. Increase `FULL_CHROMOSOME_EXAMPLES` only with a suitable
          network/time budget. Converting all of them would require streaming
          roughly 47 GB of compressed containers and is outside this extraction's
          limits.
        - Exact per-bead genomic starts remain the main missing information.
          The authors' anchor/segment mapping or model-generation inputs are
          needed before a trustworthy `coord` column can be added.
        """
    )
    return


if __name__ == "__main__":
    app.run()
