# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = [
#   "marimo>=0.14",
#   "pyarrow>=18",
#   "numpy>=2",
#   "scipy>=1.14",
#   "inflate64>=1.0.3",
# ]
# ///

import marimo

__generated_with = "0.19.6"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo

    return (mo,)


@app.cell
def _(mo):
    mo.md(
        r"""
        # BARCFISH / Perturb-tracing chromatin structures

        Convert the single-chromosome traces published with **Cheng et al.,
        “Perturb-tracing enables high-content screening of multi-scale 3D genome
        regulators”** (Nature Methods, 2025;
        [doi:10.1038/s41592-025-02652-z](https://doi.org/10.1038/s41592-025-02652-z))
        into one Apache Arrow IPC file per chromosome/polymer.

        Source: [Siyuan Wang Lab BARCFISH page](https://campuspress.yale.edu/wanglab/BARCFISH/).
        """
    )
    return


@app.cell
def _():
    from pathlib import Path

    ROOT = Path(__file__).parent
    DATA_DIR = ROOT / "data"
    OUT_DIR = ROOT / "out"
    DATA_DIR.mkdir(exist_ok=True)
    OUT_DIR.mkdir(exist_ok=True)

    # None converts every published trace. Set to a positive integer for a trial.
    MAX_STRUCTURES = None

    ARCHIVE_URL = (
        "http://192.99.37.111/downloads/BARCFISH/Codes%20and%20Data.zip"
    )
    ARCHIVE_SIZE = 6_145_536_249
    COORDINATE_MEMBER = (
        "Codes and Data/codes/phenotype analysis codes for siRNA validation/"
        "hChr22_TAD_coordinate_hg18.txt"
    )
    return (
        ARCHIVE_SIZE,
        ARCHIVE_URL,
        COORDINATE_MEMBER,
        DATA_DIR,
        MAX_STRUCTURES,
        OUT_DIR,
    )


@app.cell
def _(mo, ARCHIVE_SIZE, MAX_STRUCTURES):
    mo.md(
        f"""
        ## Selective download from a ZIP64 archive

        `Codes and Data.zip` is **{ARCHIVE_SIZE / 1e9:.2f} GB**, mostly because it
        contains sequencing reads. Downloading the whole archive would exceed the
        single-file limit and is unnecessary. The code below makes HTTP range
        requests for the central directory and only the requested members.

        The archive also uses **Deflate64** (ZIP compression method 9), which the
        Python standard library cannot decompress. `inflate64` handles those
        members. Every downloaded member is checked against its uncompressed
        size and CRC32. Existing, size-matched files in `data/` are reused.

        `MAX_STRUCTURES = {MAX_STRUCTURES!r}` limits conversion, not catalog
        inspection. Source MAT files are downloaded in order until that many
        structures have been written; a source file is not partially downloaded.
        """
    )
    return


@app.cell
def _():
    import io
    import struct
    import time
    import urllib.request
    import zlib
    from pathlib import PurePosixPath

    from inflate64 import Inflater


    class HTTPRangeFile(io.RawIOBase):
        """A read-only, seekable HTTP file; unbounded reads are deliberately blocked."""

        def __init__(self, url, timeout=180):
            self.url = url
            self.timeout = timeout
            self.pos = 0
            request = urllib.request.Request(url, method="HEAD")
            with urllib.request.urlopen(request, timeout=timeout) as response:
                self.size = int(response.headers["Content-Length"])

        def readable(self):
            return True

        def seekable(self):
            return True

        def tell(self):
            return self.pos

        def seek(self, offset, whence=0):
            if whence == 0:
                position = offset
            elif whence == 1:
                position = self.pos + offset
            elif whence == 2:
                position = self.size + offset
            else:
                raise ValueError(f"Bad whence: {whence}")
            if position < 0:
                raise ValueError("Negative seek")
            self.pos = position
            return self.pos

        def read_at(self, start, size):
            if size == 0:
                return b""
            if size < 0 or start < 0 or start + size > self.size:
                raise ValueError("Invalid HTTP byte range")
            # This also prevents accidentally requesting the multi-GB sequence data.
            if size > 500_000_000:
                raise ValueError(f"Refusing a {size:,}-byte range request")
            request = urllib.request.Request(
                self.url,
                headers={
                    "Range": f"bytes={start}-{start + size - 1}",
                    "User-Agent": "barcfish-arrow-converter/1.0",
                },
            )
            for attempt in range(3):
                try:
                    with urllib.request.urlopen(request, timeout=self.timeout) as response:
                        if response.status != 206:
                            raise RuntimeError(
                                f"Server ignored Range (HTTP {response.status}); "
                                "stopped to avoid downloading the whole archive"
                            )
                        payload = response.read()
                    if len(payload) != size:
                        raise RuntimeError(
                            f"Short range response: {len(payload):,} of {size:,} bytes"
                        )
                    return payload
                except Exception:
                    if attempt == 2:
                        raise
                    time.sleep(2**attempt)
            raise AssertionError("unreachable")

        def read(self, size=-1):
            if size < 0:
                raise ValueError("Unbounded remote reads are disabled")
            size = min(size, self.size - self.pos)
            if size <= 0:
                return b""
            payload = self.read_at(self.pos, size)
            self.pos += size
            return payload


    def extract_member(remote, info, data_dir):
        """Range-download, inflate, verify, and cache one non-directory ZIP member."""
        relative = PurePosixPath(info.filename)
        if relative.parts[:1] != ("Codes and Data",):
            raise ValueError(f"Unexpected archive root: {info.filename}")
        destination = data_dir.joinpath(*relative.parts[2:])
        if destination.exists() and destination.stat().st_size == info.file_size:
            return destination, False
        destination.parent.mkdir(parents=True, exist_ok=True)

        header = remote.read_at(info.header_offset, 30)
        fields = struct.unpack("<IHHHHHIIIHH", header)
        signature, _, flags, _, _, _, _, _, _, name_length, extra_length = fields
        if signature != 0x04034B50:
            raise ValueError(f"Bad local ZIP header for {info.filename}")
        if flags & 1:
            raise ValueError(f"Encrypted ZIP member: {info.filename}")
        body = remote.read_at(
            info.header_offset + 30,
            name_length + extra_length + info.compress_size,
        )
        payload = body[name_length + extra_length :]
        if info.compress_type == 0:
            data = payload
        elif info.compress_type == 8:
            data = zlib.decompress(payload, -15)
        elif info.compress_type == 9:
            data = Inflater().inflate(payload)
        else:
            raise NotImplementedError(
                f"ZIP method {info.compress_type} in {info.filename}"
            )
        if len(data) != info.file_size:
            raise ValueError(f"Wrong uncompressed size for {info.filename}")
        if zlib.crc32(data) & 0xFFFFFFFF != info.CRC:
            raise ValueError(f"CRC32 mismatch for {info.filename}")
        temporary = destination.with_name(destination.name + ".part")
        temporary.write_bytes(data)
        temporary.replace(destination)
        return destination, True


    return HTTPRangeFile, extract_member


@app.cell
def _(ARCHIVE_SIZE, ARCHIVE_URL, COORDINATE_MEMBER, HTTPRangeFile):
    import zipfile


    def natural_key(text):
        import re

        return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", text)]


    remote = HTTPRangeFile(ARCHIVE_URL)
    if remote.size != ARCHIVE_SIZE:
        raise ValueError(f"Archive size changed: {remote.size:,} bytes")
    with zipfile.ZipFile(remote) as archive:
        infos = {info.filename: info for info in archive.infolist() if not info.is_dir()}
        coordinate_info = infos[COORDINATE_MEMBER]
        sources = []
        for info in infos.values():
            name = info.filename
            is_screen = (
                "/traces/screen/" in name
                and name.endswith(".mat")
                and "/TracedGene" in name
            )
            is_validation = "/traces/validation traces/" in name and name.endswith(".mat")
            is_simulation = "/traces/Figure 6 - simulation/" in name and name.endswith(".mat")
            if is_screen:
                variant = "T7" if "/TracedGeneT7" in name else "ordinary"
                kind = f"screen {variant}"
            elif is_validation:
                kind = "validation"
            elif is_simulation:
                kind = "simulation"
            else:
                continue
            sources.append({"kind": kind, "info": info})

    # Put experimentally measured structures first, then the tiny simulated polymers.
    priority = {"screen ordinary": 0, "screen T7": 1, "validation": 2, "simulation": 3}
    sources.sort(key=lambda s: (priority[s["kind"]], natural_key(s["info"].filename)))
    expected = {"screen ordinary": 17, "screen T7": 17, "validation": 28, "simulation": 300}
    observed = {kind: sum(s["kind"] == kind for s in sources) for kind in expected}
    if observed != expected:
        raise ValueError(f"Archive catalog changed: {observed}")
    download_bytes = sum(s["info"].compress_size for s in sources)
    return coordinate_info, download_bytes, observed, remote, sources


@app.cell
def _(mo, download_bytes, observed):
    mo.md(
        f"""
        The catalog contains **{sum(observed.values())} source MAT files**:
        {observed["screen ordinary"]} ordinary screen files,
        {observed["screen T7"]} T7-augmented screen files,
        {observed["validation"]} validation files, and
        {observed["simulation"]} simulations. Their payloads total about
        **{download_bytes / 1e6:.1f} MB** (plus file headers and the tiny coordinate
        table), not 6.15 GB.

        The notebook deliberately excludes the DAPI-only feature table and
        `allTraces_filterbyG1.mat`: the former has no chromosome coordinates and
        the latter is a 107.7 MB merge of the ordinary screen files.
        """
    )
    return


@app.cell
def _(COORDINATE_MEMBER, DATA_DIR, coordinate_info, extract_member, remote):
    import numpy as _np

    coordinate_path, coordinate_downloaded = extract_member(
        remote, coordinate_info, DATA_DIR
    )
    rows = _np.loadtxt(coordinate_path, dtype=str, ndmin=2)
    if rows.shape != (27, 3) or any(row[0] != "chr22" for row in rows):
        raise ValueError("Unexpected chr22 TAD coordinate table")
    chr22_intervals = [
        (row[0], int(row[1]), int(row[2])) for row in rows
    ]
    print(
        f"{'Downloaded' if coordinate_downloaded else 'Reused'} {COORDINATE_MEMBER}; "
        f"loaded {len(chr22_intervals)} hg18 intervals"
    )
    return chr22_intervals, coordinate_path


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Read MATLAB traces and write Arrow

        For experimental traces, matrix columns 1–3 are `x`, `y`, `z` in the
        published micrometre coordinate system; column 11 is the 1-based TAD
        index. Unobserved TADs remain absent rather than being densified with
        NaNs. Chr22 TAD indices are joined to the supplied hg18 table, and
        `coord` is the corresponding **TAD interval start**. Note that imaging
        targeted the central 100 kb of each TAD, so this is the TAD start, not the
        exact start of that 100-kb probe region.

        Screen output names retain experiment, ordinary/T7 variant, sgRNA, and
        nested trace index. Validation names retain condition/file and trace
        index. Chr21 files contain 34-TAD traces: their chromosome is recorded,
        but `coord` is omitted because no chr21 coordinate table is included in
        this deposit. The chr22 table is never applied to them.

        Each simulation file contains one 30-node polymer in `X`, `Y`, `Z`.
        These synthetic lattice coordinates have no genomic mapping, so those
        Arrow files contain only `x`, `y`, `z` and are not multiplied by the
        plotting-only factor of 10 found in the MATLAB figure code.
        """
    )
    return


@app.cell
def _():
    import re
    from pathlib import PurePosixPath as _PurePosixPath

    import numpy as np
    import pyarrow as pa
    import pyarrow.ipc as ipc
    from scipy.io import loadmat


    def slug(text):
        return re.sub(r"[^A-Za-z0-9._-]+", "-", str(text)).strip("-") or "unnamed"


    def numeric_matrix(value):
        array = np.asarray(value)
        while array.dtype == object and array.size == 1:
            array = np.asarray(array.flat[0])
        return array


    def experimental_trace(value):
        array = numeric_matrix(value)
        if array.size == 0:
            return None
        if array.ndim != 2 or array.shape[1] != 11 or array.dtype.kind not in "fiuc":
            raise ValueError(f"Expected an n x 11 numeric trace, got {array.shape} {array.dtype}")
        coordinates = array[:, :3]
        tad_values = array[:, -1]
        # One validation trace has an imaginary artifact in auxiliary column 4.
        # No required field may be complex; all other MATLAB columns are unused.
        if np.iscomplexobj(array):
            required = np.column_stack([coordinates, tad_values])
            if np.any(required.imag != 0):
                raise ValueError("Complex coordinate or TAD index")
            coordinates = coordinates.real
            tad_values = tad_values.real
        tad_index = np.asarray(tad_values, dtype=np.float64)
        if not np.all(np.isfinite(tad_index)) or not np.all(tad_index == np.floor(tad_index)):
            raise ValueError("Non-integral TAD index")
        return coordinates, tad_index.astype(np.int64)


    def iter_structures(mat_path, source):
        """Yield (output stem, xyz, TAD indices, chromosome, group) for one MAT file."""
        info = source["info"]
        kind = source["kind"]
        archive_path = _PurePosixPath(info.filename)
        mat = loadmat(mat_path, squeeze_me=False, struct_as_record=False)

        if kind == "simulation":
            xyz = np.column_stack(
                [np.asarray(mat[axis]).reshape(-1) for axis in ("X", "Y", "Z")]
            ).astype(np.float64)
            if xyz.shape != (30, 3):
                raise ValueError(f"Unexpected simulation shape {xyz.shape} in {info.filename}")
            simulation_group = archive_path.parent.name
            stem = f"simulation__{slug(simulation_group)}__{slug(archive_path.stem)}"
            yield stem, xyz, None, None, f"simulation {simulation_group}"
            return

        if kind.startswith("screen"):
            traced_gene = mat["TracedGene"]
            if traced_gene.ndim != 2 or traced_gene.shape[1] not in (2, 4):
                raise ValueError(f"Unexpected TracedGene shape {traced_gene.shape}")
            experiment = archive_path.parent.name
            for row in range(traced_gene.shape[0]):
                label = str(np.asarray(traced_gene[row, 0]).squeeze())
                cells = traced_gene[row, 1]
                for trace_number, value in enumerate(np.asarray(cells).flat, start=1):
                    result = experimental_trace(value)
                    if result is None:
                        continue
                    xyz, tad_index = result
                    stem = (
                        f"screen__{slug(experiment)}__{slug(kind.split()[1])}__"
                        f"{slug(label)}__trace-{trace_number:04d}"
                    )
                    yield stem, xyz, tad_index, "chr22", kind
            return

        if kind == "validation":
            traces = mat["Traces"]
            chromosome = "chr21" if "/chr21/" in info.filename else "chr22"
            experiment = str(archive_path.parent.relative_to("Codes and Data/traces"))
            is_struct = traces.dtype.names is not None and "trace" in traces.dtype.names
            for trace_number, value in enumerate(traces.flat, start=1):
                matrix_value = value["trace"] if is_struct else value
                result = experimental_trace(matrix_value)
                if result is None:
                    continue
                xyz, tad_index = result
                stem = (
                    f"validation__{slug(experiment)}__{slug(archive_path.stem)}"
                    f"__trace-{trace_number:04d}"
                )
                yield stem, xyz, tad_index, chromosome, f"validation {chromosome}"
            return

        raise ValueError(f"Unknown source kind: {kind}")


    def write_arrow(path, xyz, tad_index, chromosome, intervals):
        arrays = [pa.array(xyz[:, column], type=pa.float64()) for column in range(3)]
        names = ["x", "y", "z"]
        if chromosome is not None:
            arrays.append(pa.array([chromosome] * len(xyz), type=pa.string()))
            names.append("chr")
        if tad_index is not None and chromosome == "chr22":
            if np.any(tad_index < 1) or np.any(tad_index > len(intervals)):
                raise ValueError(f"Out-of-range chr22 TAD index in {path.name}")
            arrays.append(
                pa.array(
                    [intervals[index - 1][1] for index in tad_index],
                    type=pa.int64(),
                )
            )
            names.append("coord")
        elif tad_index is not None and chromosome != "chr21":
            raise ValueError(f"Unexpected chromosome {chromosome}")
        table = pa.Table.from_arrays(arrays, names=names)
        temporary = path.with_name(path.name + ".tmp")
        with pa.OSFile(str(temporary), "wb") as sink:
            with ipc.new_file(sink, table.schema) as writer:
                writer.write_table(table)
        temporary.replace(path)
        return table


    return iter_structures, np, write_arrow


@app.cell
def _(
    DATA_DIR,
    MAX_STRUCTURES,
    OUT_DIR,
    chr22_intervals,
    extract_member,
    iter_structures,
    np,
    remote,
    sources,
    write_arrow,
):
    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or MAX_STRUCTURES <= 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a positive integer")

    used_names = set()
    summaries = {}
    examples = {}
    converted = 0
    downloaded_files = 0
    stop = False

    for source_number, source in enumerate(sources, start=1):
        if stop:
            break
        _info = source["info"]
        mat_path, was_downloaded = extract_member(remote, _info, DATA_DIR)
        downloaded_files += int(was_downloaded)
        before = converted
        for stem, xyz, tad_index, chromosome, group in iter_structures(mat_path, source):
            if MAX_STRUCTURES is not None and converted >= MAX_STRUCTURES:
                stop = True
                break
            if stem in used_names:
                raise ValueError(f"Output name collision: {stem}")
            used_names.add(stem)
            output_path = OUT_DIR / f"{stem}.arrow"
            table = write_arrow(
                output_path, np.asarray(xyz), tad_index, chromosome, chr22_intervals
            )
            converted += 1
            summary = summaries.setdefault(
                group,
                {
                    "structures": 0,
                    "rows": 0,
                    "min_rows": None,
                    "max_rows": 0,
                    "min_xyz": np.full(3, np.inf),
                    "max_xyz": np.full(3, -np.inf),
                    "chr": chromosome,
                    "coord": chromosome == "chr22",
                },
            )
            summary["structures"] += 1
            summary["rows"] += len(table)
            summary["min_rows"] = (
                len(table)
                if summary["min_rows"] is None
                else min(summary["min_rows"], len(table))
            )
            summary["max_rows"] = max(summary["max_rows"], len(table))
            finite_xyz = np.asarray(xyz)[np.isfinite(xyz).all(axis=1)]
            if len(finite_xyz):
                summary["min_xyz"] = np.minimum(
                    summary["min_xyz"], finite_xyz.min(axis=0)
                )
                summary["max_xyz"] = np.maximum(
                    summary["max_xyz"], finite_xyz.max(axis=0)
                )
            examples.setdefault(group, output_path)

        if source["kind"] != "simulation" or source_number % 25 == 0 or stop:
            print(
                f"[{source_number}/{len(sources)}] {_info.filename}: "
                f"{converted - before:,} structures; {converted:,} total"
            )

    print(f"\nWrote {converted:,} Arrow files; downloaded {downloaded_files} source MAT files.")
    return converted, examples, summaries


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Check the products

        Summaries below are for this run (a previous, larger run can leave other
        files in `out/`). One example per group is read back through Arrow IPC to
        verify its schema, first rows, and coordinate ranges.
        """
    )
    return


@app.cell
def _(converted, examples, summaries):
    import pyarrow.ipc as _ipc

    print(f"Structures written in this run: {converted:,}\n")
    for _group, _summary in summaries.items():
        _coordinate_text = ", ".join(
            f"[{_lo:.4g}, {_hi:.4g}]"
            for _lo, _hi in zip(_summary["min_xyz"], _summary["max_xyz"])
        )
        print(
            f"{_group}: {_summary['structures']:,} structures, {_summary['rows']:,} rows; "
            f"rows/structure {_summary['min_rows']}–{_summary['max_rows']}; "
            f"chr={_summary['chr']!r}, coord={_summary['coord']}; "
            f"x/y/z ranges {_coordinate_text}"
        )

    for _group, _path in examples.items():
        with _ipc.open_file(_path) as _reader:
            _table = _reader.read_all()
        print(f"\nExample: {_path.name}\nSchema: {_table.schema}")
        print(_table.slice(0, min(3, len(_table))).to_pylist())
    return


if __name__ == "__main__":
    app.run()
