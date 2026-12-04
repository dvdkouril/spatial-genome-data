# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["marimo", "pyarrow", "numpy", "py7zr"]
# ///

import marimo

__generated_with = "0.25.2"
app = marimo.App(width="medium")


@app.cell
def _(mo):
    mo.md(
        r"""
        # Yan et al. (2025): mouse genome models to Arrow

        Convert the 3D genome models in [Zenodo 14129270](https://doi.org/10.5281/zenodo.14129270),
        accompanying **“Visualization of chromosomal reorganization induced by heterologous
        fusions in the mammalian nucleus”**
        ([paper DOI](https://doi.org/10.1038/s41467-024-55582-3)). Each output is one model in
        Apache Arrow IPC format, readable by uchimata.

        These are *Mus musculus* models at 100 kb resolution. Coordinates are copied unchanged;
        their physical units are not specified. Chromosome names and genomic starts come from
        the PDBs' chain/position fields, as detailed below.
        """
    )
    return


@app.cell
def _():
    import marimo as mo
    from pathlib import Path

    BASE_DIR = Path(__file__).resolve().parent
    DATA_DIR = BASE_DIR / "data"
    OUT_DIR = BASE_DIR / "out"
    DATA_DIR.mkdir(exist_ok=True)
    OUT_DIR.mkdir(exist_ok=True)

    # None converts all 4,999 model blocks. Set to a positive integer for a trial run.
    MAX_STRUCTURES = None
    return BASE_DIR, DATA_DIR, MAX_STRUCTURES, OUT_DIR, mo


@app.cell
def _(DATA_DIR, mo):
    # Sizes and MD5 digests are from the Zenodo API record. SourceData.7z is deliberately
    # absent: it contains derived figure tables, not coordinate models.
    DOWNLOADS = {
        "mrb_models.7z": (186_774_305, "5e75c5895e720c5201364e0d50baad23"),
        "nc_models.7z": (142_362_682, "8a89270fa72b8ae404b2981c7cc48cc8"),
        "tissue_models.7z": (138_395_390, "58a3c5f8bff8295a2ad354a89aa8b904"),
        "srb_models.7z": (280_201_539, "f8c8874f5214ea07871c962732e825ef"),
        "zq_models.7z": (188_805_389, "3cca252eab1b394d384e428381c4d245"),
        "zq_tissue.7z": (187_889_859, "dc0af2ad345a1842b0eb7846ce88e7fe"),
        "sic_models.7z": (41_002_567, "00098ee965da562fcb535437aa96638f"),
    }
    ARCHIVE_NAMES = tuple(DOWNLOADS)
    ZENODO_FILE_URL = "https://zenodo.org/api/records/14129270/files/{name}/content"

    mo.md(
        f"""
        ## Download the model archives

        Seven archives (1,165,431,721 bytes, about 1.09 GiB) are downloaded into
        `{DATA_DIR.name}/`. Complete cached files are reused; size and MD5 checks catch
        incomplete downloads. `SourceData.7z` is not needed: its files are derived plotting
        tables, and its nested PGS archive contains only chromosome-distance text.
        """
    )
    return ARCHIVE_NAMES, DOWNLOADS, ZENODO_FILE_URL


@app.cell
def _():
    import hashlib
    import os
    import shutil as _download_shutil
    from urllib.request import Request, urlopen

    def file_md5(path):
        digest = hashlib.md5()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
                digest.update(block)
        return digest.hexdigest()

    def download_file(url, destination, expected_size, expected_md5):
        """Reuse a verified download, or fetch it atomically and verify both size and MD5."""
        if destination.exists():
            if destination.stat().st_size != expected_size or file_md5(destination) != expected_md5:
                raise ValueError(f"Cached file fails verification: {destination}; delete it and rerun")
            return "cached"

        temporary = destination.with_suffix(destination.suffix + ".part")
        request = Request(url, headers={"User-Agent": "yan-2025-arrow-converter/1.0"})
        try:
            with urlopen(request, timeout=120) as response, temporary.open("wb") as output:
                _download_shutil.copyfileobj(response, output, length=8 * 1024 * 1024)
            if temporary.stat().st_size != expected_size:
                raise ValueError(f"Wrong downloaded size for {destination.name}")
            if file_md5(temporary) != expected_md5:
                raise ValueError(f"Wrong downloaded MD5 for {destination.name}")
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return "downloaded"

    return download_file, file_md5


@app.cell
def _(ARCHIVE_NAMES, DATA_DIR, DOWNLOADS, ZENODO_FILE_URL, download_file):
    download_status = []
    for name in ARCHIVE_NAMES:
        size, md5 = DOWNLOADS[name]
        status = download_file(
            ZENODO_FILE_URL.format(name=name), DATA_DIR / name, size, md5
        )
        download_status.append({"archive": name, "bytes": size, "status": status})
    download_status
    return (download_status,)


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Interpret the two PDB layouts

        **nuc_dynamics archives** (`mrb`, `nc`, `tissue`, `srb`, `zq`, and `zq_tissue`) hold 480
        PDB files with ten `MODEL` blocks each. Every `MODEL` is a separate structure, so its
        coordinates become a separate Arrow file. `HETATM` records use chains `a`–`t` for
        `chr1`–`chr19`, `chrX`, with chain `u` / `chrY` additionally present in some male models.
        The extended final column explicitly gives each bead's genomic start (for example
        `3000000`), and PDB remarks define the 100,000 bp atom spacing.

        **Si-C** holds 199 single-model PDB files (one expected O48 model is absent in the deposit).
        These use a nonstandard ATOM layout: the chromosome letter is column 20 rather than the
        standard PDB chain column. Residue numbers run contiguously from 1 within every chain.
        Their 20 chain lengths exactly equal `ceil(mm10 chromosome length / 100000)`, so residue
        `i` maps to genomic start `(i - 1) * 100000`. This confirms the inference against every
        chain, rather than relying only on approximate lengths. The matching `.assign.dat` files
        contain ±1 annotations but no coordinates and are not carried into the Arrow schema.

        Output names retain archive, source-model, and (for multi-model PDBs) `MODEL` identifiers.
        Temporary extracted PDBs are removed after each archive; the downloaded 7z files remain.
        """
    )
    return


@app.cell
def _():
    import numpy as np
    import py7zr
    import pyarrow as pa
    import shutil
    from pathlib import PurePosixPath

    # UCSC mm10 lengths, in PDB chain order (the PDB REMARK records explicitly define this order).
    MM10_LENGTHS = {
        "a": ("chr1", 195_471_971),
        "b": ("chr2", 182_113_224),
        "c": ("chr3", 160_039_680),
        "d": ("chr4", 156_508_116),
        "e": ("chr5", 151_834_684),
        "f": ("chr6", 149_736_546),
        "g": ("chr7", 145_441_459),
        "h": ("chr8", 129_401_213),
        "i": ("chr9", 124_595_110),
        "j": ("chr10", 130_694_993),
        "k": ("chr11", 122_082_543),
        "l": ("chr12", 120_129_022),
        "m": ("chr13", 120_421_639),
        "n": ("chr14", 124_902_244),
        "o": ("chr15", 104_043_685),
        "p": ("chr16", 98_207_768),
        "q": ("chr17", 94_987_271),
        "r": ("chr18", 90_702_639),
        "s": ("chr19", 61_431_566),
        "t": ("chrX", 171_031_299),
        "u": ("chrY", 91_744_698),
    }

    def write_arrow(
        archive_name, member_name, model_number, pdb_path, out_dir,
        chromosomes, genomic_starts, xs, ys, zs, sic_format,
    ):
        """Validate one bead model and atomically write one Arrow IPC file."""
        x = np.asarray(xs, dtype=np.float64)
        y = np.asarray(ys, dtype=np.float64)
        z = np.asarray(zs, dtype=np.float64)
        if not len(x) or not (
            np.isfinite(x).all() and np.isfinite(y).all() and np.isfinite(z).all()
        ):
            raise ValueError(f"Empty or non-finite coordinates in {pdb_path}, model {model_number}")

        stem = f"{PurePosixPath(archive_name).stem}__{pdb_path.stem}"
        suffix = "" if sic_format else f"__M{model_number:02d}"
        destination = out_dir / f"{stem}{suffix}.arrow"
        metadata = {
            b"paper_doi": b"10.1038/s41467-024-55582-3",
            b"dataset_doi": b"10.5281/zenodo.14129270",
            b"source_archive": archive_name.encode(),
            b"source_member": member_name.encode(),
            b"source_model": (b"implicit single model" if sic_format else str(model_number).encode()),
            b"organism": b"Mus musculus",
            b"assembly": b"mm10",
            b"resolution_bp": b"100000",
            b"coordinate_units": b"not specified in source deposit",
            b"genomic_start_source": (
                b"inferred from contiguous 100 kb residues; all chain lengths match mm10"
                if sic_format else b"explicit final field of each extended-PDB HETATM record"
            ),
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
                pa.array(x, type=pa.float64()),
                pa.array(y, type=pa.float64()),
                pa.array(z, type=pa.float64()),
                pa.array(chromosomes, type=pa.string()),
                pa.array(genomic_starts, type=pa.int64()),
            ],
            schema=schema,
        )
        temporary = destination.with_suffix(".arrow.tmp")
        try:
            with pa.ipc.new_file(str(temporary), schema) as writer:
                writer.write_table(table)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)

        return {
            "archive": archive_name,
            "source_member": member_name,
            "model": None if sic_format else model_number,
            "output": destination.name,
            "rows": len(x),
            "chromosomes": len(set(chromosomes)),
            "coord_min": min(genomic_starts),
            "coord_max": max(genomic_starts),
            "x_min": float(x.min()), "x_max": float(x.max()),
            "y_min": float(y.min()), "y_max": float(y.max()),
            "z_min": float(z.min()), "z_max": float(z.max()),
            "bytes": destination.stat().st_size,
        }

    def convert_pdb(archive_name, member_name, pdb_path, out_dir, max_models=None):
        """Split a PDB into its MODEL blocks, or convert its implicit single Si-C model."""
        results = []
        active_model = None
        source_kind = None
        xs = ys = zs = chromosomes = genomic_starts = None
        last_start = {}
        expected_sic_residue = {}

        def start_model(model_number):
            nonlocal active_model, xs, ys, zs, chromosomes, genomic_starts
            nonlocal last_start, expected_sic_residue
            active_model = model_number
            xs, ys, zs, chromosomes, genomic_starts = [], [], [], [], []
            last_start, expected_sic_residue = {}, {}

        def finish_model():
            nonlocal active_model, source_kind
            if not xs:
                raise ValueError(f"MODEL {active_model} has no beads in {pdb_path}")
            if source_kind == "sic":
                expected_counts = {
                    chromosome: (length + 99_999) // 100_000
                    for chromosome, length in MM10_LENGTHS.values()
                    if chromosome != "chrY"
                }
                observed_counts = {c: chromosomes.count(c) for c in set(chromosomes)}
                if observed_counts != expected_counts:
                    raise ValueError(f"Si-C chromosome lengths do not match mm10 in {pdb_path}")
            results.append(
                write_arrow(
                    archive_name, member_name, active_model, pdb_path, out_dir,
                    chromosomes, genomic_starts, xs, ys, zs, source_kind == "sic",
                )
            )
            active_model = None

        with pdb_path.open("rt", encoding="ascii", newline="") as stream:
            for line_number, line in enumerate(stream, 1):
                if line.startswith("MODEL"):
                    if active_model is not None:
                        raise ValueError(f"Nested MODEL at {pdb_path}:{line_number}")
                    if source_kind not in (None, "nuc_dynamics"):
                        raise ValueError(f"Mixed PDB layouts in {pdb_path}")
                    source_kind = "nuc_dynamics"
                    start_model(int(line.split()[1]))
                    continue

                if line.startswith("ENDMDL"):
                    if active_model is None or source_kind != "nuc_dynamics":
                        raise ValueError(f"Unexpected ENDMDL at {pdb_path}:{line_number}")
                    finish_model()
                    if max_models is not None and len(results) >= max_models:
                        break
                    continue

                if not line.startswith(("ATOM  ", "HETATM")):
                    continue
                is_sic = line.startswith("ATOM  ")
                kind = "sic" if is_sic else "nuc_dynamics"
                if source_kind not in (None, kind):
                    raise ValueError(f"Mixed coordinate records at {pdb_path}:{line_number}")
                source_kind = kind
                if active_model is None:
                    if not is_sic:
                        raise ValueError(f"HETATM outside MODEL at {pdb_path}:{line_number}")
                    start_model(0)
                if is_sic != (active_model == 0):
                    raise ValueError(f"Unexpected atom layout at {pdb_path}:{line_number}")

                try:
                    if is_sic:
                        # Si-C puts the chain letter in the third residue-name column (index 19).
                        chain = line[19]
                        residue = int(line[22:26])
                        if residue != expected_sic_residue.get(chain, 1):
                            raise ValueError("Si-C residues are not contiguous from one")
                        expected_sic_residue[chain] = residue + 1
                        genomic_start = (residue - 1) * 100_000
                    else:
                        chain = line[21]
                        extended_fields = line[76:].split()
                        if len(extended_fields) < 2:
                            raise ValueError("Missing extended-PDB genomic position")
                        genomic_start = int(extended_fields[-1])
                        residue = int(line[22:26])
                        if genomic_start % 100_000 or residue != genomic_start // 1_000_000 + 1:
                            raise ValueError("Inconsistent nuc_dynamics genomic fields")
                    chromosome, chromosome_length = MM10_LENGTHS[chain]
                    if not 0 <= genomic_start < chromosome_length:
                        raise ValueError("Genomic start lies outside the mm10 chromosome")
                    if genomic_start < last_start.get(chromosome, -1):
                        raise ValueError("Beads are not genomically ordered within a chromosome")
                    x, y, z = (float(line[a:b]) for a, b in ((30, 38), (38, 46), (46, 54)))
                except (KeyError, IndexError, ValueError) as error:
                    raise ValueError(f"Cannot parse {pdb_path}:{line_number}: {error}") from error

                chromosomes.append(chromosome)
                genomic_starts.append(genomic_start)
                xs.append(x)
                ys.append(y)
                zs.append(z)
                last_start[chromosome] = genomic_start
            else:
                if source_kind == "sic" and active_model == 0:
                    finish_model()
                elif active_model is not None:
                    raise ValueError(f"Unterminated MODEL in {pdb_path}")

        if max_models is not None and len(results) > max_models:
            raise AssertionError("Model limit was exceeded")
        return results

    def convert_archives(data_dir, out_dir, archive_names, max_structures):
        if max_structures is not None and (
            not isinstance(max_structures, int) or max_structures < 0
        ):
            raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")

        converted = []
        extraction_dir = data_dir / "_extracted"
        extraction_dir.mkdir(exist_ok=True)
        for archive_name in archive_names:
            remaining = None if max_structures is None else max_structures - len(converted)
            if remaining is not None and remaining <= 0:
                break
            archive_root = None
            try:
                with py7zr.SevenZipFile(data_dir / archive_name) as archive:
                    pdb_members = sorted(
                        f.filename for f in archive.list()
                        if not f.is_directory and f.filename.lower().endswith(".pdb")
                    )
                    if not pdb_members:
                        raise ValueError(f"No PDB members in {archive_name}")
                    for member in pdb_members:
                        parts = PurePosixPath(member).parts
                        if PurePosixPath(member).is_absolute() or ".." in parts:
                            raise ValueError(f"Unsafe archive member path: {member}")
                    # One nuc_dynamics PDB has ten models, so a small limit may extract a few
                    # unneeded PDBs; they are deleted without being converted.
                    targets = pdb_members if remaining is None else pdb_members[:remaining]
                    archive_root = extraction_dir / PurePosixPath(targets[0]).parts[0]
                    shutil.rmtree(archive_root, ignore_errors=True)
                    archive.extract(path=extraction_dir, targets=targets)

                for member in targets:
                    remaining = None if max_structures is None else max_structures - len(converted)
                    if remaining is not None and remaining <= 0:
                        break
                    pdb_path = extraction_dir / member
                    converted.extend(
                        convert_pdb(archive_name, member, pdb_path, out_dir, remaining)
                    )
                    pdb_path.unlink()
            finally:
                if archive_root is not None:
                    shutil.rmtree(archive_root, ignore_errors=True)
            print(f"{archive_name}: {len(converted):,} structures converted", flush=True)

        try:
            extraction_dir.rmdir()
        except OSError:
            pass
        output_names = [result["output"] for result in converted]
        if len(output_names) != len(set(output_names)):
            raise ValueError("Output filenames are not unique")
        return converted

    return MM10_LENGTHS, convert_archives, convert_pdb, np, pa, py7zr, write_arrow


@app.cell
def _(ARCHIVE_NAMES, DATA_DIR, MAX_STRUCTURES, OUT_DIR, convert_archives, mo):
    mo.md(
        """
        ## Convert

        The converter processes one archive at a time and writes `out/<archive>__<model>.arrow`.
        With no limit this produces 4,999 structures: 4,800 nuc_dynamics `MODEL` blocks and 199
        Si-C models. Set `MAX_STRUCTURES` above to try only the first few.
        """
    )
    conversions = convert_archives(DATA_DIR, OUT_DIR, ARCHIVE_NAMES, MAX_STRUCTURES)
    f"Converted {len(conversions):,} structures ({sum(r['rows'] for r in conversions):,} beads)."
    return (conversions,)


@app.cell
def _(OUT_DIR, conversions, np, pa):
    # Read every Arrow file back, checking schema, row counts, values, and provenance.
    expected_fields = [
        ("x", pa.float64()), ("y", pa.float64()), ("z", pa.float64()),
        ("chr", pa.string()), ("coord", pa.int64()),
    ]
    validation = {"structures": 0, "rows": 0, "bytes": 0}
    for result in conversions:
        path = OUT_DIR / result["output"]
        with pa.ipc.open_file(str(path)) as reader:
            schema = reader.schema
            if [(f.name, f.type) for f in schema] != expected_fields:
                raise ValueError(f"Unexpected schema in {path}")
            if schema.metadata.get(b"dataset_doi") != b"10.5281/zenodo.14129270":
                raise ValueError(f"Missing provenance in {path}")
            table = reader.read_all()
        if table.num_rows != result["rows"] or table.num_rows == 0:
            raise ValueError(f"Wrong row count in {path}")
        for field in ("x", "y", "z"):
            values = table[field].to_numpy()
            if not np.isfinite(values).all():
                raise ValueError(f"Non-finite {field} values in {path}")
        if table["chr"].null_count or table["coord"].null_count:
            raise ValueError(f"Missing genomic annotation in {path}")
        validation["structures"] += 1
        validation["rows"] += table.num_rows
        validation["bytes"] += path.stat().st_size
    validation
    return expected_fields, validation


@app.cell
def _(conversions, mo, validation):
    # A compact aggregate is more useful here than displaying thousands of individual rows.
    summary = []
    for archive in dict.fromkeys(r["archive"] for r in conversions):
        rows = [r for r in conversions if r["archive"] == archive]
        summary.append(
            {
                "archive": archive,
                "structures": len(rows),
                "min_rows": min(r["rows"] for r in rows),
                "max_rows": max(r["rows"] for r in rows),
                "x_range": [min(r["x_min"] for r in rows), max(r["x_max"] for r in rows)],
                "y_range": [min(r["y_min"] for r in rows), max(r["y_max"] for r in rows)],
                "z_range": [min(r["z_min"] for r in rows), max(r["z_max"] for r in rows)],
            }
        )
    global_ranges = {
        axis: [min(r[f"{axis}_min"] for r in conversions), max(r[f"{axis}_max"] for r in conversions)]
        for axis in ("x", "y", "z")
    } if conversions else {}
    if conversions:
        mo.md(
            f"""
            ## Result

            Validated **{validation['structures']:,} Arrow files**, containing
            **{validation['rows']:,} beads** and occupying **{validation['bytes'] / 2**30:.2f} GiB**.
            Every row has `x`, `y`, `z`, `chr`, and `coord`.

            Global coordinate ranges: {global_ranges}.
            """
        )
    summary
    return global_ranges, summary


if __name__ == "__main__":
    app.run()
