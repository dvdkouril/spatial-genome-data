# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = [
#   "marimo",
#   "pyarrow",
#   "numpy",
#   "OpenMiChroM @ git+https://github.com/junioreif/OpenMiChroM.git@b7498f2",
# ]
# ///

import marimo

__generated_with = "0.25.2"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo

    mo.md(
        """
        # Cheng et al. chromosome trajectories → Arrow

        Convert selected structures from Cheng *et al.*, **Exploring chromosomal
        structural heterogeneity across multiple cell lines** (eLife, 2020), DOI
        [10.7554/eLife.60312](https://doi.org/10.7554/eLife.60312). The source is
        the [Nucleome Data Bank](https://ndb.rice.edu/Data) (NDB).

        The paper describes MEGABASE/MiChroM simulations of human autosomes at
        50-kb resolution (hg19), with 40 replicate simulations per chromosome.
        NDB hosts 22 chromosome files for each of H1-hESC, HMEC, HUVEC, HeLa-S3,
        IMR90 and K562, plus chr21 loop-perturbation files for IMR90 and K562:
        134 files, about 1.09 TB altogether. This is a multi-study portal, so
        this notebook deliberately converts **two example coordinate frames**
        rather than downloading the complete collection.
        """
    )
    return (mo,)


@app.cell
def _():
    from pathlib import Path as _Path

    import numpy as np
    import pyarrow as pa

    BASE_DIR = _Path(__file__).resolve().parent
    DATA_DIR = BASE_DIR / "data"
    OUT_DIR = BASE_DIR / "out"

    # Any indexed .cndb URL from the eight Cheng_etal_*_eLife_2020 collections
    # can be used here. ZIP entries are not directly streamable.
    SOURCE_URL = (
        "https://ndb.rice.edu/d/Cheng_etal_H1-hESC_eLife_2020/"
        "H1-hESC-C21.cndb"
    )
    SOURCE_FILENAME = "H1-hESC-C21.cndb"
    TRAJECTORY = "replica1_chr21"
    REQUESTED_FRAMES = ("1", "8001")

    # None means all frames listed above, NOT all 8,001 frames in the trajectory.
    # Set this to 1 for a quick trial. Add explicit frame IDs to convert more.
    MAX_STRUCTURES = None

    HTTP_TIMEOUT = 60.0
    MAX_NETWORK_BYTES = 64 * 1024**2

    # NDB's certificate chain failed verification with both curl and Python in
    # the extraction environment. Set True to require normal TLS verification.
    # False only permits public NDB downloads; no credentials are transmitted.
    VERIFY_SSL = False

    DATA_DIR.mkdir(exist_ok=True)
    OUT_DIR.mkdir(exist_ok=True)
    return (
        DATA_DIR,
        HTTP_TIMEOUT,
        MAX_NETWORK_BYTES,
        MAX_STRUCTURES,
        OUT_DIR,
        REQUESTED_FRAMES,
        SOURCE_FILENAME,
        SOURCE_URL,
        TRAJECTORY,
        VERIFY_SSL,
        np,
        pa,
    )


@app.cell
def _(mo):
    mo.md(
        """
        ## Select a remote file without downloading it wholesale

        The example is `H1-hESC-C21.cndb` (3,695,692,533 bytes; 3.44 GiB).
        A coordinate frame is one structure. Its replica and frame IDs are kept
        in the output filename instead of treating the entire CNDB file as one
        structure.

        First use HEAD and an eight-byte `Range` request to establish the remote
        size, require HTTP 206, and check the HDF5 signature. OpenMiChroM's
        streamer also rejects a server that answers a range request with 200 OK,
        guarding against an accidental multi-GB download. The only local input
        cache is the small embedded HDF5 object index in `data/`.
        """
    )
    return


@app.cell
def _(HTTP_TIMEOUT, SOURCE_URL, VERIFY_SSL):
    import ssl
    from urllib.request import Request, urlopen

    def probe_remote_cndb(url):
        # An unverified context is needed only while NDB serves an incomplete
        # certificate chain. The streamer receives matching treatment below.
        context = None if VERIFY_SSL else ssl._create_unverified_context()
        request = Request(url, method="HEAD")
        with urlopen(request, timeout=HTTP_TIMEOUT, context=context) as response:
            size_header = response.headers.get("Content-Length")
            remote_size = int(size_header) if size_header else None

        request = Request(url, headers={"Range": "bytes=0-7"})
        with urlopen(request, timeout=HTTP_TIMEOUT, context=context) as response:
            if response.status != 206:
                raise RuntimeError(
                    f"NDB returned HTTP {response.status}, not 206 Partial Content; "
                    "refusing to stream this source."
                )
            signature = response.read(8)
        if signature != b"\x89HDF\r\n\x1a\n":
            raise ValueError("The selected URL does not start with an HDF5 signature")
        return {
            "url": url,
            "remote_file_bytes": remote_size,
            "range_supported": True,
            "format": "HDF5/CNDB",
        }

    remote_info = probe_remote_cndb(SOURCE_URL)
    print(remote_info)
    return (remote_info,)


@app.cell
def _(mo):
    mo.md(
        """
        ## Read one replica and map beads to Arrow columns

        The NDB streaming guide recommends OpenMiChroM/CNDBTools revision
        [`b7498f2`](https://github.com/junioreif/OpenMiChroM/tree/b7498f2).
        Its embedded-index reader fetches object metadata, genomic positions,
        and just the selected coordinate byte ranges. The parsed index is cached
        as `data/H1-hESC-C21.index.json.gz` and reused on subsequent runs.

        The selected CNDB file contains trajectories `replica1_chr21` through
        `replica40_chr21`, each with frames `1`–`8001` and 964 beads per frame.
        For a selected frame:

        - `/replicaN_chrM/spatial_position/<frame>` gives `(beads, 3)` float32 XYZ;
        - `/replicaN_chrM/genomic_position` gives `(beads, 2)` start/end values;
        - `x`, `y`, `z` are converted to float64 **without scaling**;
        - `chr` comes from `chrM` in the trajectory name;
        - `coord` is the int64 genomic interval start in bp.

        The paper specifies hg19 and 50 kb per monomer. The genomic intervals are
        1-based and closed (`[1, 50000]`, `[50001, 100000]`, …). Coordinates stay
        in their published model units; the inspected CNDB metadata does not
        declare a physical length unit.
        """
    )
    return


@app.cell
def _(OUT_DIR, SOURCE_FILENAME, TRAJECTORY, np, pa):
    import re
    import ssl as _ssl
    from contextlib import contextmanager
    from pathlib import Path as _Path
    from functools import partial
    from unittest.mock import patch
    from urllib.request import urlopen as _urlopen

    @contextmanager
    def cndb_ssl_context(verify_ssl):
        """Scope the pinned streamer's missing TLS option to its range calls."""
        if verify_ssl:
            yield
            return
        insecure_urlopen = partial(
            _urlopen, context=_ssl._create_unverified_context()
        )
        # b7498f2 exposes verify_ssl for detection, but not yet for its streamer.
        # Patch only the pinned module's imported urlopen, not global SSL defaults.
        with patch("OpenMiChroM._cndb_stream.remote.urlopen", insecure_urlopen):
            yield

    def chromosome_from_trajectory(trajectory, source_filename):
        match = re.fullmatch(
            r"replica(?P<replica>\d+)_chr(?P<chromosome>[A-Za-z0-9]+)",
            trajectory,
        )
        if match is None:
            raise ValueError(f"Unexpected trajectory name: {trajectory!r}")
        chromosome = f"chr{match.group('chromosome')}"
        source_match = re.search(r"-C(?P<chromosome>\d+)(?:\.|_)", source_filename)
        if source_match and source_match.group("chromosome") != match.group("chromosome"):
            raise ValueError("Chromosome in filename and trajectory do not agree")
        return chromosome

    def write_arrow_frame(tools, frame_id, chromosome):
        if frame_id not in tools.frame_ids:
            raise ValueError(
                f"Frame {frame_id!r} is absent; available IDs begin {tools.frame_ids[:5]}"
            )
        xyz = np.asarray(tools.xyz(frames=[frame_id])[0], dtype=np.float64)
        if xyz.shape != (tools.Nbeads, 3):
            raise ValueError(f"Unexpected coordinate shape for frame {frame_id}: {xyz.shape}")

        genomic_positions = np.asarray(tools.genomic_positions)
        if genomic_positions.shape != (tools.Nbeads, 2):
            raise ValueError(
                "Expected one genomic start/end pair per bead, got "
                f"{genomic_positions.shape}"
            )
        if not np.issubdtype(genomic_positions.dtype, np.integer):
            if not np.equal(genomic_positions, np.floor(genomic_positions)).all():
                raise ValueError("Genomic positions contain non-integer values")
        genomic_positions = genomic_positions.astype(np.int64)
        if (genomic_positions[:, 0] < 0).any() or (
            genomic_positions[:, 1] < genomic_positions[:, 0]
        ).any():
            raise ValueError("Invalid genomic start/end interval")

        table = pa.Table.from_arrays(
            [
                pa.array(xyz[:, 0], type=pa.float64()),
                pa.array(xyz[:, 1], type=pa.float64()),
                pa.array(xyz[:, 2], type=pa.float64()),
                pa.array([chromosome] * tools.Nbeads, type=pa.string()),
                pa.array(genomic_positions[:, 0], type=pa.int64()),
            ],
            names=["x", "y", "z", "chr", "coord"],
        )
        destination = OUT_DIR / (
            f"{_Path(SOURCE_FILENAME).stem}_{TRAJECTORY}_frame{frame_id}.arrow"
        )
        temporary = destination.with_suffix(".arrow.tmp")
        with temporary.open("wb") as sink:
            with pa.ipc.new_file(sink, table.schema) as writer:
                writer.write_table(table)
        temporary.replace(destination)
        print(f"Wrote {destination.name}: {table.num_rows:,} rows")
        return destination

    return (cndb_ssl_context, chromosome_from_trajectory, write_arrow_frame)


@app.cell
def _(
    DATA_DIR,
    HTTP_TIMEOUT,
    MAX_NETWORK_BYTES,
    MAX_STRUCTURES,
    REQUESTED_FRAMES,
    SOURCE_FILENAME,
    SOURCE_URL,
    TRAJECTORY,
    VERIFY_SSL,
    cndb_ssl_context,
    chromosome_from_trajectory,
    write_arrow_frame,
):
    from pathlib import Path

    from OpenMiChroM.CndbTools import CndbTools

    if MAX_STRUCTURES is not None and MAX_STRUCTURES < 0:
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")
    selected_frames = [str(frame) for frame in REQUESTED_FRAMES]
    if len(selected_frames) != len(set(selected_frames)):
        raise ValueError("REQUESTED_FRAMES contains duplicate frame IDs")
    if MAX_STRUCTURES is not None:
        selected_frames = selected_frames[:MAX_STRUCTURES]

    chromosome = chromosome_from_trajectory(TRAJECTORY, SOURCE_FILENAME)
    index_cache = DATA_DIR / f"{Path(SOURCE_FILENAME).stem}.index.json.gz"
    written_files = []
    source_details = {"selected_frames": selected_frames, "chromosome": chromosome}

    if selected_frames:
        with cndb_ssl_context(VERIFY_SSL):
            with CndbTools.from_remote(
                h5_url=SOURCE_URL,
                trajectory=TRAJECTORY,
                index_cache_path=index_cache,
                timeout=HTTP_TIMEOUT,
            ) as tools:
                if tools.stream_bytes_read > MAX_NETWORK_BYTES:
                    raise RuntimeError("Embedded index exceeded MAX_NETWORK_BYTES")
                print(
                    f"{len(tools.trajectories)} trajectories; selected {TRAJECTORY}: "
                    f"{tools.Nframes:,} frames, {tools.Nbeads:,} beads/frame"
                )
                for frame_id in selected_frames:
                    destination = write_arrow_frame(tools, frame_id, chromosome)
                    written_files.append(destination)
                    if tools.stream_bytes_read > MAX_NETWORK_BYTES:
                        raise RuntimeError(
                            "Streaming exceeded MAX_NETWORK_BYTES; "
                            "reduce REQUESTED_FRAMES or raise the explicit limit"
                        )
                source_details.update(
                    replicas=len(tools.trajectories),
                    frames_available=tools.Nframes,
                    beads=tools.Nbeads,
                    stream_stats=dict(tools.stream_stats()),
                )
    print(source_details)
    return (source_details, written_files)


@app.cell
def _(mo):
    mo.md(
        """
        ## Check the Arrow IPC files

        Read every output back, verify the exact five-column schema, and summarize
        coordinate ranges and genomic starts. Non-finite coordinates would be
        preserved and counted rather than silently dropping published beads.
        """
    )
    return


@app.cell
def _(mo, np, pa, source_details, written_files):
    expected_schema = pa.schema(
        [
            pa.field("x", pa.float64()),
            pa.field("y", pa.float64()),
            pa.field("z", pa.float64()),
            pa.field("chr", pa.string()),
            pa.field("coord", pa.int64()),
        ]
    )
    records = []
    for path in written_files:
        with pa.ipc.open_file(str(path)) as reader:
            table = reader.read_all()
        if table.schema != expected_schema:
            raise ValueError(f"Unexpected schema in {path.name}: {table.schema}")
        if source_details.get("beads") not in (None, table.num_rows):
            raise ValueError(f"Unexpected row count in {path.name}")

        xyz = np.column_stack([table[column].to_numpy() for column in ("x", "y", "z")])
        starts = table["coord"].to_numpy()
        chromosomes = set(table["chr"].to_pylist())
        record = {
            "file": path.name,
            "rows": table.num_rows,
            "chr": ",".join(sorted(chromosomes)),
            "coord_first_bp": int(starts[0]),
            "coord_last_bp": int(starts[-1]),
            "nonfinite_beads": int((~np.isfinite(xyz).all(axis=1)).sum()),
        }
        for index, axis in enumerate(("x", "y", "z")):
            record[f"{axis}_range"] = (
                f"{xyz[:, index].min():.3f} … {xyz[:, index].max():.3f}"
            )
        records.append(record)
        print(f"\n{path.name}: {table.num_rows:,} rows")
        print(table.slice(0, 3).to_pylist())

    if records:
        columns = list(records[0])
        lines = [
            "### Output summary",
            "",
            "Coordinates are unscaled model units; genomic positions are hg19 bp.",
            "",
            "| " + " | ".join(columns) + " |",
            "| " + " | ".join("---" for _ in columns) + " |",
        ]
        lines.extend(
            "| " + " | ".join(str(record[column]) for column in columns) + " |"
            for record in records
        )
        lines.extend(
            [
                "",
                f"Remote bytes accounted by CNDBTools: "
                f"{source_details['stream_stats']['bytes_read']:,}. "
                f"Index cache hit: {source_details['stream_stats']['index_cache_hit']}.",
            ]
        )
        mo.md("\n".join(lines))
    else:
        mo.md("No structures selected; set `MAX_STRUCTURES` to a positive integer or `None`.")
    return (records,)


@app.cell
def _(mo):
    mo.md(
        """
        ## Scope and caveats

        - Defaults convert only H1-hESC chr21 replica 1, frames 1 and 8001. Edit
          `SOURCE_URL`, `SOURCE_FILENAME`, `TRAJECTORY`, and `REQUESTED_FRAMES`
          together to request other indexed CNDB examples from the portal.
          `MAX_STRUCTURES = None` means all **requested** examples, not all NDB.
        - The default full-source size is 3.44 GiB, but only the index (about
          2.2 MB), metadata, and selected frame payloads are transferred. The
          full 134-file catalogue is about 1.09 TB and is never bulk downloaded.
        - Five catalogue entries are ZIP archives rather than indexed CNDB files
          (H1-hESC C01/C03, HMEC C21/C22, HUVEC C03). This notebook does not
          stream inside those ZIPs; use an indexed counterpart or explicitly
          download and unpack a small archive under `data/` for future work.
        - `VERIFY_SSL = False` is a temporary workaround for NDB's incomplete
          certificate chain in the extraction environment. Try `True` first on a
          network where NDB's chain is repaired. The pinned private-module patch
          should be revisited when CNDBTools exposes streaming TLS configuration.
        - Other chromosomes/cell lines and all 8,001-frame trajectories were not
          exhaustively opened. Coordinate units are unspecified in the inspected
          metadata; no nanometre or base-pair interpretation is applied.
        """
    )
    return


if __name__ == "__main__":
    app.run()
