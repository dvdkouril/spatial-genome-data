# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "marimo",
#   "numpy",
#   "openpyxl",
#   "pyarrow",
#   "scipy",
# ]
# ///

import marimo

__generated_with = "0.17.7"
app = marimo.App(width="medium")


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
        # Cancer 3D Genome: MATLAB traces to Arrow

        This notebook converts the analyzed DNA MERFISH structures released with
        **Liu et al., “Tracing the evolution of single-cell 3D genomes in
        Kras-driven cancers”** (*Nature Genetics*, 2025,
        [DOI: 10.1038/s41588-025-02297-w](https://doi.org/10.1038/s41588-025-02297-w)).

        Source: <https://campuspress.yale.edu/wanglab/Cancer3DGenome/>.
        The archive contains mouse cell-line, lung, and pancreas data. One output
        structure is one analyzed cell in a `CellList` file, containing its available
        chromosome or fine-scale region traces. The separate `ChrTraces` files hold
        the same traces grouped by chromosome/region and are not converted again.
        """
    )
    return


@app.cell
def _():
    import json
    import re
    import shutil
    import urllib.request
    import zipfile
    from collections import Counter, defaultdict
    from pathlib import Path

    import marimo as mo
    import numpy as np
    import pyarrow as pa
    from openpyxl import load_workbook
    from scipy.io import loadmat

    # Maximum number of cells converted from EACH CellList MAT file.
    # None converts all 91,021 cells in the 29 source files. Try 1 or 2 first.
    MAX_STRUCTURES = None
    # Existing Arrow files are reused by default; set True after changing conversion code.
    OVERWRITE = False

    ROOT = Path(__file__).resolve().parent
    DATA = ROOT / "data"
    OUT = ROOT / "out"
    EXTRACTED = DATA / "extracted"
    ARCHIVE_PATH = DATA / "CodesAndData.zip"
    SUPPLEMENT_PATH = DATA / "Supplementary_Tables_1-7.xlsx"
    ARCHIVE_URL = "http://192.99.37.111/downloads/Cancer3DGenome/CodesAndData.zip"
    SUPPLEMENT_URL = (
        "https://static-content.springer.com/esm/"
        "art%3A10.1038%2Fs41588-025-02297-w/MediaObjects/"
        "41588_2025_2297_MOESM3_ESM.xlsx"
    )
    ARCHIVE_SIZE = 932_730_875
    SUPPLEMENT_SIZE = 18_080_117
    DATA.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)
    return (
        ARCHIVE_PATH,
        ARCHIVE_SIZE,
        ARCHIVE_URL,
        Counter,
        DATA,
        EXTRACTED,
        MAX_STRUCTURES,
        OUT,
        OVERWRITE,
        ROOT,
        SUPPLEMENT_PATH,
        SUPPLEMENT_SIZE,
        SUPPLEMENT_URL,
        defaultdict,
        json,
        load_workbook,
        loadmat,
        mo,
        np,
        pa,
        re,
        shutil,
        urllib,
        zipfile,
    )


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
        ## 1. Download and unpack only the inputs

        `CodesAndData.zip` is 932,730,875 bytes (about 890 MiB); the supplementary
        workbook is 18,080,117 bytes. Existing files with the expected sizes are
        reused. Only the 29 `CellList` MAT files, their READMEs, the published locus
        helper, and one processing script are unpacked (not raw images or duplicate
        `ChrTraces`). The script documents `UmPerPxl = 0.108` and `StepSize = 0.2`,
        establishing that the saved x/y/z coordinates are in micrometres.
        """
    )
    return


@app.cell
def _(
    ARCHIVE_PATH,
    ARCHIVE_SIZE,
    ARCHIVE_URL,
    DATA,
    EXTRACTED,
    SUPPLEMENT_PATH,
    SUPPLEMENT_SIZE,
    SUPPLEMENT_URL,
    re,
    shutil,
    urllib,
    zipfile,
):
    def download_file(url, destination, expected_size):
        if destination.exists() and destination.stat().st_size == expected_size:
            print(f"Reuse {destination.name}: {expected_size:,} bytes")
            return
        if destination.exists():
            raise ValueError(
                f"Unexpected size for {destination}: {destination.stat().st_size:,}; "
                f"expected {expected_size:,}. Remove the file to download it again."
            )
        temporary = destination.with_suffix(destination.suffix + ".part")
        request = urllib.request.Request(
            url, headers={"User-Agent": "Cancer3DGenome-Arrow-converter/1.0"}
        )
        print(f"Downloading {url}\n  -> {destination}")
        with urllib.request.urlopen(request, timeout=120) as response, temporary.open(
            "wb"
        ) as handle:
            shutil.copyfileobj(response, handle, length=8 * 1024 * 1024)
        actual_size = temporary.stat().st_size
        if actual_size != expected_size:
            raise ValueError(f"Downloaded {actual_size:,} bytes; expected {expected_size:,}")
        temporary.replace(destination)

    def natural_key(text):
        return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", text)]

    def is_cell_list(zip_name):
        folder = zip_name.split("/")[-2] if "/" in zip_name else ""
        name = zip_name.rsplit("/", 1)[-1]
        return zip_name.endswith(".mat") and (
            (folder == "Cell_Line" and name.startswith("ChrTraces_CellLine_CellList_Dataset"))
            or (folder == "Lung_Fine_Scale" and name.startswith("CellList_"))
            or (folder == "Lung_Large_Scale" and name.startswith("FinalCellList_"))
            or (folder == "Pancreas_Large_Scale" and name.startswith("CellList_dataset_updated"))
        )

    download_file(ARCHIVE_URL, ARCHIVE_PATH, ARCHIVE_SIZE)
    download_file(SUPPLEMENT_URL, SUPPLEMENT_PATH, SUPPLEMENT_SIZE)

    with zipfile.ZipFile(ARCHIVE_PATH) as archive:
        source_names = sorted(
            (name for name in archive.namelist() if is_cell_list(name)), key=natural_key
        )
        prefix = "CodesAndData/"
        input_folder = prefix + "Analyzed Imaging Data/"
        extra_names = [
            input_folder + "Cell_Line/README.txt",
            input_folder + "Lung_Fine_Scale/README.txt",
            input_folder + "Pancreas_Large_Scale/README.txt",
            prefix + "Raw Image Processing/DNA MERFISH/Helper functions/ChrLoci_final_final.mat",
            prefix + "Raw Image Processing/DNA MERFISH/runT8_LinkTraces_DNA_MERFISH.m",
        ]
        for name in source_names + extra_names:
            member = archive.getinfo(name)
            target = EXTRACTED / name
            if target.exists() and target.stat().st_size == member.file_size:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            print(f"Extract {name}")
            with archive.open(member) as source, target.open("wb") as destination:
                shutil.copyfileobj(source, destination, length=1024 * 1024)

    source_paths = [EXTRACTED / name for name in source_names]
    locus_mat_path = EXTRACTED / extra_names[-2]
    fine_readme_path = EXTRACTED / extra_names[1]
    if len(source_paths) != 29:
        raise ValueError(f"Expected 29 CellList files, found {len(source_paths)}")
    print(f"Ready: {len(source_paths)} CellList MAT files")
    return fine_readme_path, locus_mat_path, source_paths


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
        ## 2. Recover genomic coordinates

        Genome-wide traces contain at most 473 target TADs over mouse autosomes 1–19,
        at an average spacing of 5 Mb. `Supplementary Table 2-1` gives each region’s
        **mm9** start/end; its ordered rows exactly match the bundled
        `ChrLoci_final_final.mat`, checked below. `ChrID` selects the chromosome and
        the trace array index selects a region within that chromosome.

        Fine-scale traces use `GeneID`. The README supplies the ordered list of 30
        gene-region names, and `Supplementary Table 2-4` supplies their **mm10**
        loci. Names, rather than spreadsheet row number, join these two listings.
        The notebook uses target-region starts for Arrow `coord`, not midpoints.
        """
    )
    return


@app.cell
def _(
    SUPPLEMENT_PATH,
    fine_readme_path,
    load_workbook,
    loadmat,
    locus_mat_path,
    defaultdict,
    np,
    re,
):
    def read_locus_metadata(workbook_path, helper_path, readme_path):
        large_loci = defaultdict(list)
        fine_loci = defaultdict(list)
        workbook = load_workbook(workbook_path, read_only=True, data_only=True)
        try:
            for chrom, start, end, *_ in workbook[
                "Supplementary Table 2-1"
            ].iter_rows(min_row=2, values_only=True):
                if chrom is not None:
                    chrom_id = int(str(chrom).removeprefix("chr"))
                    large_loci[chrom_id].append((int(start), int(end)))
            for gene, chrom, start, end in workbook[
                "Supplementary Table 2-4"
            ].iter_rows(min_row=2, values_only=True):
                if gene is not None:
                    fine_loci[str(gene)].append((int(chrom), int(start), int(end)))
        finally:
            workbook.close()

        if sum(map(len, large_loci.values())) != 473 or set(large_loci) != set(range(1, 20)):
            raise ValueError("The genome-wide Table 2-1 does not contain 473 loci on chr1–19")

        # Independently check Table 2-1 against the MAT-file locus ordering used by the code.
        helper = loadmat(helper_path, squeeze_me=True, struct_as_record=False)
        helper_loci = np.atleast_1d(helper["ChrLoci"]).ravel()
        flat_table = [
            (chrom, start, end)
            for chrom, loci in large_loci.items()
            for start, end in loci
        ]
        if len(helper_loci) != len(flat_table):
            raise ValueError("ChrLoci and Table 2-1 disagree on locus count")
        for item, (chrom, start, end) in zip(helper_loci, flat_table, strict=True):
            if (
                int(str(item.ChrID).removeprefix("chr")),
                int(item.DomainStart),
                int(item.DomainEnd),
            ) != (
                chrom,
                start,
                end,
            ):
                raise ValueError("ChrLoci and Table 2-1 disagree on locus identity/order")

        # This README order defines numeric GeneID 1–30 in fine-scale MAT traces.
        fine_gene_order = re.findall(r"'([^']+)'", readme_path.read_text())
        if len(fine_gene_order) != 30 or set(fine_gene_order) != set(fine_loci):
            raise ValueError("Fine-scale README GeneIDs and Table 2-4 gene names differ")
        # Preserve published row order (one chr6 pair is not sorted by start).
        for gene_loci in fine_loci.values():
            if [start for _, start, _ in gene_loci] != sorted(
                start for _, start, _ in gene_loci
            ):
                raise ValueError("Unexpected fine-scale locus ordering")

        print(
            f"Validated {len(flat_table)} genome-wide loci (mm9) and "
            f"{sum(map(len, fine_loci.values()))} fine-scale loci in "
            f"{len(fine_loci)} gene regions (mm10)."
        )
        return dict(large_loci), dict(fine_loci), fine_gene_order

    large_loci, fine_loci, fine_gene_order = read_locus_metadata(
        SUPPLEMENT_PATH, locus_mat_path, fine_readme_path
    )
    return fine_gene_order, fine_loci, large_loci


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
        ## 3. Convert analyzed cells

        Each MAT cell has `DatasetID`, `FOVid`, `CellID`, `CellState`, and `ChrList`.
        These identifiers and the source filename are retained as Arrow schema
        metadata. Coordinates are copied as published, without centering or scaling.

        `r = 1` marks a detected locus. Rows with `r = 0` (whose x/y/z are normally
        `(0,0,0)`) or non-finite coordinates are removed: leaving those zeroes in
        would fabricate detections at the origin. Every trace length is checked
        against its locus definition. The five required fields are always present:
        float64 `x`, `y`, `z`, string `chr`, and int64 `coord`.
        """
    )
    return


@app.cell
def _(
    MAX_STRUCTURES,
    OUT,
    OVERWRITE,
    fine_gene_order,
    fine_loci,
    json,
    large_loci,
    loadmat,
    np,
    pa,
    re,
    source_paths,
):
    def source_details(path):
        parts = path.parts
        if "Cell_Line" in parts:
            number = int(re.search(r"Dataset(\d+)", path.stem).group(1))
            return "cell_line", "large", f"cell_line_dataset{number:02d}", "mm9"
        if "Lung_Fine_Scale" in parts:
            label = path.stem.removeprefix("CellList_").lower()
            return "lung_fine", "fine", f"lung_fine_{label}", "mm10"
        if "Lung_Large_Scale" in parts:
            label = path.stem.removeprefix("FinalCellList_").lower()
            return "lung_large", "large", f"lung_large_{label}", "mm9"
        if "Pancreas_Large_Scale" in parts:
            number = int(re.search(r"updated(\d+)", path.stem).group(1))
            return "pancreas", "large", f"pancreas_dataset{number:02d}", "mm9"
        raise ValueError(f"Unknown source folder: {path}")

    def metadata_text(value):
        if isinstance(value, np.ndarray):
            value = value.item() if value.size == 1 else value.tolist()
        if isinstance(value, float) and value.is_integer():
            return str(int(value))
        return str(value)

    def traces_of(cell):
        traces = getattr(cell, "ChrList", [])
        if isinstance(traces, np.ndarray) and traces.size == 0:
            return []
        return list(np.atleast_1d(traces).ravel())

    def cell_to_table(cell, scale, assembly, metadata):
        xs, ys, zs, chromosomes, coordinates = [], [], [], [], []
        trace_descriptors = []
        removed = 0
        traces = traces_of(cell)
        for trace in traces:
            x = np.asarray(trace.x, dtype=np.float64).reshape(-1)
            y = np.asarray(trace.y, dtype=np.float64).reshape(-1)
            z = np.asarray(trace.z, dtype=np.float64).reshape(-1)
            detected = np.asarray(trace.r).reshape(-1)
            if not (len(x) == len(y) == len(z) == len(detected)):
                raise ValueError("Trace x/y/z/r lengths differ")

            if scale == "large":
                chrom = int(trace.ChrID)
                if chrom not in large_loci or len(x) != len(large_loci[chrom]):
                    raise ValueError(
                        f"chr{chrom} trace length {len(x)} does not match its locus table"
                    )
                locus_starts = [start for start, _ in large_loci[chrom]]
                trace_chromosomes = [f"chr{chrom}"] * len(x)
                descriptor = {"ChrID": chrom, "length": len(x)}
            else:
                gene_id = int(trace.GeneID)
                if not 1 <= gene_id <= len(fine_gene_order):
                    raise ValueError(f"Unknown fine-scale GeneID {gene_id}")
                gene = fine_gene_order[gene_id - 1]
                gene_loci = fine_loci[gene]
                if len(x) != len(gene_loci):
                    raise ValueError(
                        f"{gene} trace length {len(x)} does not match {len(gene_loci)} loci"
                    )
                chrom_ids = {chrom for chrom, _, _ in gene_loci}
                if len(chrom_ids) != 1:
                    raise ValueError(f"{gene} unexpectedly spans multiple chromosomes")
                chrom = chrom_ids.pop()
                locus_starts = [start for _, start, _ in gene_loci]
                trace_chromosomes = [f"chr{chrom}"] * len(x)
                descriptor = {"GeneID": gene_id, "gene": gene, "length": len(x)}

            valid = (detected != 0) & np.isfinite(x) & np.isfinite(y) & np.isfinite(z)
            removed += int((~valid).sum())
            xs.append(x[valid])
            ys.append(y[valid])
            zs.append(z[valid])
            chromosomes.extend(
                chromosome for chromosome, keep in zip(trace_chromosomes, valid) if keep
            )
            coordinates.extend(
                start for start, keep in zip(locus_starts, valid, strict=True) if keep
            )
            trace_descriptors.append(descriptor)

        if not xs:
            # This does not occur in the release, but preserve an empty cell if one is added.
            xs = [np.array([], dtype=np.float64)]
            ys = [np.array([], dtype=np.float64)]
            zs = [np.array([], dtype=np.float64)]
        metadata = {
            **metadata,
            "genome_assembly": assembly,
            "coordinate_units": "micrometres",
            "valid_locus_rule": "r != 0 and finite x/y/z",
            "invalid_loci_removed": str(removed),
            "trace_descriptors": json.dumps(trace_descriptors, separators=(",", ":")),
            "paper_doi": "10.1038/s41588-025-02297-w",
            "dataset_page": "https://campuspress.yale.edu/wanglab/Cancer3DGenome/",
        }
        arrays = [
            pa.array(np.concatenate(xs), type=pa.float64()),
            pa.array(np.concatenate(ys), type=pa.float64()),
            pa.array(np.concatenate(zs), type=pa.float64()),
            pa.array(chromosomes, type=pa.string()),
            pa.array(coordinates, type=pa.int64()),
        ]
        schema = pa.schema(
            [
                ("x", pa.float64()),
                ("y", pa.float64()),
                ("z", pa.float64()),
                ("chr", pa.string()),
                ("coord", pa.int64()),
            ],
            metadata={key: str(value) for key, value in metadata.items()},
        )
        return pa.Table.from_arrays(arrays, schema=schema)

    def write_arrow(table, output_path, overwrite):
        if output_path.exists() and not overwrite:
            with pa.ipc.open_file(str(output_path)) as reader:
                reused = reader.read_all()
            if reused.schema.names != ["x", "y", "z", "chr", "coord"]:
                raise ValueError(f"Existing output has unexpected schema: {output_path}")
            return reused.num_rows, True
        temporary = output_path.with_suffix(".arrow.tmp")
        with pa.ipc.new_file(str(temporary), table.schema) as writer:
            writer.write_table(table)
        temporary.replace(output_path)
        return table.num_rows, False

    output_records = []
    source_counts = {}
    total_source_cells = 0
    for source_path in source_paths:
        group, scale, slug, assembly = source_details(source_path)
        mat = loadmat(source_path, squeeze_me=True, struct_as_record=False)
        cells = np.atleast_1d(mat["CellList"]).ravel()
        source_counts[slug] = len(cells)
        total_source_cells += len(cells)
        selected = cells if MAX_STRUCTURES is None else cells[:MAX_STRUCTURES]
        print(f"{slug}: {len(cells):,} cells; processing {len(selected):,}")
        for index, cell in enumerate(selected):
            output_path = OUT / f"{slug}__cell-{index + 1:05d}.arrow"
            metadata = {
                "source_mat": source_path.name,
                "source_group": group,
                "cell_index_1based": index + 1,
                "dataset_id": metadata_text(cell.DatasetID),
                "fov_id": metadata_text(cell.FOVid),
                "cell_id": metadata_text(cell.CellID),
                "cell_state": metadata_text(cell.CellState),
            }
            rows, reused = write_arrow(
                cell_to_table(cell, scale, assembly, metadata), output_path, OVERWRITE
            )
            output_records.append(
                {
                    "path": str(output_path.relative_to(OUT)),
                    "group": group,
                    "scale": scale,
                    "rows": rows,
                    "reused": reused,
                }
            )
        del mat, cells
    if total_source_cells != 91_021:
        raise ValueError(f"Expected 91,021 analyzed cells, found {total_source_cells:,}")
    print(
        f"\nSelected {len(output_records):,} structures from {total_source_cells:,} source cells; "
        f"{sum(row['rows'] for row in output_records):,} valid locus rows."
    )
    return output_records, source_counts, total_source_cells


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
        ## 4. Inspect the outputs

        Files are Apache Arrow IPC streams written with `pyarrow.ipc.new_file`.
        A complete run creates 91,021 small `.arrow` files (29 datasets: 48,830
        cell-line, 12,661 lung fine-scale, 26,852 lung large-scale, and 2,678
        pancreas cells). The summary below covers only the selected cells.
        """
    )
    return


@app.cell
def _(OUT, Counter, mo, np, output_records, pa):
    summary = {
        "structures": len(output_records),
        "newly_written": sum(not row["reused"] for row in output_records),
        "reused": sum(row["reused"] for row in output_records),
        "valid_rows": sum(row["rows"] for row in output_records),
        "rows_by_group": dict(
            Counter(
                {
                    group: sum(row["rows"] for row in output_records if row["group"] == group)
                    for group in sorted({row["group"] for row in output_records})
                }
            )
        ),
    }
    print(summary)
    print("Rows per selected structure:", Counter(row["rows"] for row in output_records))

    example_path = None
    example_table = None
    if output_records:
        example_path = OUT / output_records[0]["path"]
        with pa.ipc.open_file(str(example_path)) as reader:
            example_table = reader.read_all()
        print(f"\nExample: {example_path.name}")
        print(example_table.schema)
        print(example_table.slice(0, 8).to_pylist())
        for column in ("x", "y", "z"):
            values = example_table[column].to_numpy(zero_copy_only=False)
            if len(values):
                print(f"{column} range: [{np.min(values):.6g}, {np.max(values):.6g}]")
        print("chr values:", sorted(set(example_table["chr"].to_pylist())))
        print("coord filled:", example_table["coord"].null_count == 0)
    display = mo.vstack(
        [
            mo.md("Selected output files (first 200):"),
            mo.ui.table(output_records[:200], page_size=10),
        ]
    )
    display
    return display, example_path, example_table, summary


if __name__ == "__main__":
    app.run()
