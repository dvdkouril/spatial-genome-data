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
        # Li et al. fitted tri-nucleosome conformations to Arrow

        Convert the fitted conformations in
        [figshare 32399967](https://doi.org/10.6084/m9.figshare.32399967), accompanying
        **“Molecular dynamics guided all-atom reconstruction of cryo-ET maps reveals
        mechanisms of histone tail mediated chromatin compaction”**
        ([10.1038/s41467-026-77871-9](https://doi.org/10.1038/s41467-026-77871-9)).

        There are four ensembles: human tri-nucleosomes without histone tails and 22-bp
        linkers, or with tails and 22-, 26-, or 31-bp linkers. Every gzipped PDB member
        is one fitted all-atom conformation. The notebook keeps one DNA base-pair center
        per row and writes one Arrow IPC file per conformation for uchimata.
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

    FIGSHARE_API = "https://api.figshare.com/v2/articles/32399967"
    PAPER_DOI = "10.1038/s41467-026-77871-9"
    DATASET_DOI = "10.6084/m9.figshare.32399967"
    REFERENCE_URL = (
        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?"
        "db=nuccore&id=EU877045.1&rettype=fasta&retmode=text"
    )
    ARCHIVE_NAMES = (
        "fitted_conformations_notail_22bp.tar",
        "fitted_conformations_withtail_22bp.tar",
        "fitted_conformations_withtail_26bp.tar",
        "fitted_conformations_withtail_31bp.tar",
    )

    # None converts every member of all four archives. A non-negative integer limits
    # the total, interleaving variants: 4 selects the first numeric fitted_N in each
    # archive. Only archives needed by the selection are downloaded. Existing outputs
    # from earlier runs are not deleted.
    MAX_STRUCTURES = None

    return (
        ARCHIVE_NAMES,
        BASE_DIR,
        DATASET_DOI,
        DATA_DIR,
        FIGSHARE_API,
        MAX_STRUCTURES,
        OUT_DIR,
        PAPER_DOI,
        REFERENCE_URL,
    )


@app.cell
def _(mo):
    mo.md(
        """
        ## Download and select structures

        The figshare record supplies the four archive URLs, exact byte sizes, and MD5
        checksums. Together they are **6,251,867,648 bytes (6.25 GB; 5.82 GiB)**; no
        individual file exceeds 5 GB. Downloads go into `data/`, are atomic, and are
        reused after validation. The small NCBI FASTA for EU877045.1 verifies the DNA
        mapping documented below.

        The tar directories and member ordering are not assumed (the tailed archives
        even use a `tailye` directory name). Members are found by their
        `fitted_N.pdb.gz` basename and selected in numeric `N` order.
        """
    )
    return


@app.cell
def _():
    import hashlib
    import os as _os
    import shutil
    import time
    from urllib.request import Request, urlopen

    def file_md5(path):
        with path.open("rb") as stream:
            return hashlib.file_digest(stream, "md5").hexdigest()

    def download_file(url, destination, expected_size=None, expected_md5=None):
        """Reuse a verified cached file, or download it atomically with retries."""
        if expected_size is not None and expected_size > 5_000_000_000:
            raise ValueError(f"Refusing a file larger than 5 GB: {destination.name}")
        if destination.exists() and destination.stat().st_size > 0:
            size_ok = expected_size is None or destination.stat().st_size == expected_size
            md5_ok = expected_md5 is None or (
                size_ok and file_md5(destination) == expected_md5
            )
            if size_ok and md5_ok:
                return "cached"

        temporary = destination.with_name(destination.name + ".part")
        for attempt in range(3):
            try:
                request = Request(
                    url, headers={"User-Agent": "li-2026-arrow-converter/1.0"}
                )
                with urlopen(request, timeout=120) as response, temporary.open("wb") as out:
                    shutil.copyfileobj(response, out, length=1024 * 1024)
                if expected_size is not None and temporary.stat().st_size != expected_size:
                    raise OSError(
                        f"Wrong size for {destination.name}: {temporary.stat().st_size:,} "
                        f"bytes, expected {expected_size:,}"
                    )
                if expected_md5 is not None and file_md5(temporary) != expected_md5:
                    raise OSError(f"MD5 mismatch for {destination.name}")
                _os.replace(temporary, destination)
                return "downloaded"
            except Exception:
                temporary.unlink(missing_ok=True)
                if attempt == 2:
                    raise
                time.sleep(2**attempt)
        raise AssertionError("unreachable")

    return (download_file,)


@app.cell
def _(
    ARCHIVE_NAMES,
    DATA_DIR,
    FIGSHARE_API,
    MAX_STRUCTURES,
    REFERENCE_URL,
    download_file,
):
    import json
    import re
    import tarfile

    if MAX_STRUCTURES is not None and (
        isinstance(MAX_STRUCTURES, bool)
        or not isinstance(MAX_STRUCTURES, int)
        or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")

    record_path = DATA_DIR / "figshare-article.json"
    try:
        record = json.loads(record_path.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        record_path.unlink(missing_ok=True)
        download_file(FIGSHARE_API, record_path)
        record = json.loads(record_path.read_text())
    files_by_name = {entry["name"]: entry for entry in record["files"]}
    missing = set(ARCHIVE_NAMES) - set(files_by_name)
    if missing:
        raise ValueError(f"figshare record is missing expected archives: {sorted(missing)}")

    # Quotas implement round-robin selection without downloading unselected archives.
    if MAX_STRUCTURES is None:
        quotas = [None] * len(ARCHIVE_NAMES)
    else:
        quotas = [
            (MAX_STRUCTURES - index + len(ARCHIVE_NAMES) - 1) // len(ARCHIVE_NAMES)
            if index < MAX_STRUCTURES
            else 0
            for index in range(len(ARCHIVE_NAMES))
        ]

    selected_archives = []
    for archive_index, (name, quota) in enumerate(zip(ARCHIVE_NAMES, quotas, strict=True)):
        if quota == 0:
            continue
        entry = files_by_name[name]
        if entry["size"] > 5_000_000_000:
            raise ValueError(f"Refusing a file larger than 5 GB: {name}")
        archive_path = DATA_DIR / name
        status = download_file(
            entry["download_url"], archive_path, entry["size"], entry["computed_md5"]
        )
        print(f"{status:10s} {name} ({entry['size']:,} bytes)")

        with tarfile.open(archive_path, "r:") as archive:
            members = []
            for member in archive.getmembers():
                match = re.fullmatch(r"fitted_(\d+)\.pdb\.gz", member.name.rsplit("/", 1)[-1])
                if member.isfile() and match:
                    members.append((int(match.group(1)), member.name))
        members.sort()
        ids = [structure_id for structure_id, _ in members]
        if not members or len(ids) != len(set(ids)):
            raise ValueError(f"Missing or duplicate fitted_N members in {name}")
        chosen = members if quota is None else members[:quota]
        variant = name.removeprefix("fitted_conformations_").removesuffix(".tar")
        linker_length = int(variant.removesuffix("bp").rsplit("_", 1)[-1])
        structures = [
            {
                "structure_id": structure_id,
                "member_name": member_name,
                "variant": variant,
                "linker_length": linker_length,
                "output_name": f"{variant}_fitted_{structure_id:04d}.arrow",
            }
            for structure_id, member_name in chosen
        ]
        selected_archives.append(
            {
                "archive_name": name,
                "archive_path": archive_path,
                "available": len(members),
                "structures": structures,
            }
        )
        print(f"  found {len(members):,} conformations; selected {len(structures):,}")

    reference_path = DATA_DIR / "EU877045.1.fasta"
    download_file(REFERENCE_URL, reference_path)
    fasta_lines = reference_path.read_text(encoding="ascii").splitlines()
    if not fasta_lines or not fasta_lines[0].startswith(">EU877045.1 "):
        raise ValueError("NCBI response is not the expected EU877045.1 FASTA")
    reference_record = "".join(
        line.strip().upper() for line in fasta_lines if not line.startswith(">")
    )
    # GenBank ranges are one-based and inclusive: 2486–2970 is Python [2485:2970].
    reference_segment = reference_record[2485:2970]
    if len(reference_segment) != 485 or set(reference_segment) - set("ATGC"):
        raise ValueError("Could not recover EU877045.1:2486-2970 from the FASTA")

    selected_count = sum(len(group["structures"]) for group in selected_archives)
    print(f"Selected {selected_count:,} conformations in total")
    return reference_segment, selected_archives


@app.cell
def _(mo):
    mo.md(
        r"""
        ## From all-atom DNA to one point per base pair

        The source PDBs contain histones and two DNA strands, not ready-made genomic
        beads. Chain IDs are blank and there are no `TER` records. This converter reads
        only the DNA **C1′** atom of each residue, using fixed PDB fields (atom name
        13–16, residue name 18–20, residue number 23–26, and coordinates 31–54). Fixed
        fields are essential because adjacent large coordinates can touch. A residue-
        number reset separates the two sequential strand blocks.

        For each base pair, the output coordinate is the **mean of the two complementary
        C1′ atoms**. This is a derived base-pair center in ångströms, not an atomic
        coordinate or a rescaled/transformed model. Histone atoms and all other DNA
        atoms are omitted. The reverse-complement check ensures that the two strands are
        paired in opposite orders rather than incorrectly joining equal residue numbers.

        The paper identifies the 22-bp-linker DNA as **human TP53 sequence EU877045.1:
        2486–2970**. The deposited 22-bp sequences match that segment exactly. `chr` is
        therefore `EU877045.1` and `coord` is its one-based sequence position (not a
        chr17 assembly coordinate). The 26/31-bp constructs contain synthetic linker
        insertions. Their three unchanged 147-bp nucleosomal segments are sequence-
        verified and mapped to the same reference; all linker rows conservatively have
        null `chr` and `coord`, because inserted base pairs have no source-reference
        position. Thus 22-bp outputs have 485 mapped rows, while 26/31-bp outputs have
        441 mapped rows and 52/62 unmapped linker rows, respectively.
        """
    )
    return


@app.cell
def _(DATASET_DOI, OUT_DIR, PAPER_DOI, reference_segment):
    import gzip
    import os as _os

    import numpy as np
    import pyarrow as pa

    DNA_BASE = {b"DA": "A", b"DT": "T", b"DG": "G", b"DC": "C"}
    COMPLEMENT = str.maketrans("ATGC", "TACG")

    def reverse_complement(sequence):
        return sequence.translate(COMPLEMENT)[::-1]

    def read_dna_strands(archive, member, expected_length):
        """Read C1-prime records, splitting the two blank-chain strands at resSeq reset."""
        strands = [[]]
        previous_residue = None
        atom_records = 0
        model_records = 0
        source = archive.extractfile(member)
        if source is None:
            raise ValueError(f"Cannot read {member.name}")
        with source, gzip.GzipFile(fileobj=source) as stream:
            for line_number, line in enumerate(stream, start=1):
                if line.startswith(b"MODEL "):
                    model_records += 1
                if not line.startswith(b"ATOM  "):
                    continue
                atom_records += 1
                if line[12:16].strip() != b"C1'" or line[17:20].strip() not in DNA_BASE:
                    continue
                try:
                    residue = int(line[22:26])
                    xyz = (
                        float(line[30:38]),
                        float(line[38:46]),
                        float(line[46:54]),
                    )
                except ValueError as error:
                    raise ValueError(
                        f"Bad fixed-width PDB field at {member.name}:{line_number}"
                    ) from error
                if previous_residue is not None and residue < previous_residue:
                    strands.append([])
                strands[-1].append((residue, DNA_BASE[line[17:20].strip()], xyz))
                previous_residue = residue

        if model_records > 1:
            raise ValueError(f"Expected one coordinate model in {member.name}")
        if atom_records == 0 or len(strands) != 2:
            raise ValueError(f"Expected ATOM records and two DNA strands in {member.name}")
        expected_residues = list(range(-(expected_length // 2), expected_length // 2 + 1))
        for strand in strands:
            if len(strand) != expected_length:
                raise ValueError(
                    f"{member.name}: expected {expected_length} C1' atoms per strand, "
                    f"got {len(strand)}"
                )
            if [record[0] for record in strand] != expected_residues:
                raise ValueError(f"{member.name}: non-contiguous or unexpected DNA resSeq")
        return strands

    def core_spans(linker_length):
        """(construct start, reference start) for the three unchanged 147-bp cores."""
        return [
            (index * (147 + linker_length), index * (147 + 22))
            for index in range(3)
        ]

    def convert_structure(archive, member, structure, reference):
        linker_length = structure["linker_length"]
        expected_length = 3 * 147 + 2 * linker_length
        strands = read_dna_strands(archive, member, expected_length)
        sequences = ["".join(record[1] for record in strand) for strand in strands]
        spans = core_spans(linker_length)

        direct_candidates = []
        for index, sequence in enumerate(sequences):
            cores_match = all(
                sequence[start : start + 147] == reference[ref_start : ref_start + 147]
                for start, ref_start in spans
            )
            full_match = linker_length != 22 or sequence == reference
            other = sequences[1 - index]
            if cores_match and full_match and other == reverse_complement(sequence):
                direct_candidates.append(index)
        if len(direct_candidates) != 1:
            raise ValueError(
                f"{member.name}: DNA does not match the oriented TP53 reference and "
                "its reverse complement"
            )
        direct_index = direct_candidates[0]
        direct = strands[direct_index]
        complementary = strands[1 - direct_index][::-1]
        if [record[0] for record in complementary] != [-record[0] for record in direct]:
            raise ValueError(f"{member.name}: complementary residue numbers do not align")

        direct_xyz = np.asarray([record[2] for record in direct], dtype=np.float64)
        complementary_xyz = np.asarray(
            [record[2] for record in complementary], dtype=np.float64
        )
        coordinates = (direct_xyz + complementary_xyz) / 2.0
        if coordinates.shape != (expected_length, 3) or not np.isfinite(coordinates).all():
            raise ValueError(f"{member.name}: invalid base-pair coordinates")
        c1prime_distances = np.linalg.norm(direct_xyz - complementary_xyz, axis=1)

        chromosomes = [None] * expected_length
        genomic_positions = [None] * expected_length
        if linker_length == 22:
            mapped_spans = [(0, 0, expected_length)]
        else:
            # Only sequence-verified nucleosomal cores are mapped; linker rows stay null.
            mapped_spans = [(start, ref_start, 147) for start, ref_start in spans]
        for start, ref_start, length in mapped_spans:
            for offset in range(length):
                chromosomes[start + offset] = "EU877045.1"
                genomic_positions[start + offset] = 2486 + ref_start + offset
        mapped_count = sum(position is not None for position in genomic_positions)

        schema = pa.schema(
            [
                pa.field("x", pa.float64(), nullable=False),
                pa.field("y", pa.float64(), nullable=False),
                pa.field("z", pa.float64(), nullable=False),
                pa.field("chr", pa.string()),
                pa.field("coord", pa.int64()),
            ],
            metadata={
                b"paper_doi": PAPER_DOI.encode(),
                b"dataset_doi": DATASET_DOI.encode(),
                b"source_archive": structure["archive_name"].encode(),
                b"source_member": structure["member_name"].encode(),
                b"fitted_id": str(structure["structure_id"]).encode(),
                b"variant": structure["variant"].encode(),
                b"linker_length_bp": str(linker_length).encode(),
                b"coordinate_units": b"angstrom",
                b"coordinate_derivation": b"mean of complementary DNA C1-prime atoms",
                b"reference_sequence": b"EU877045.1:2486-2970 (1-based inclusive)",
                b"mapping": (
                    b"all base pairs mapped to EU877045.1"
                    if linker_length == 22
                    else b"three 147-bp cores mapped; synthetic/extended linkers null"
                ),
            },
        )
        table = pa.Table.from_arrays(
            [
                pa.array(coordinates[:, axis], type=pa.float64())
                for axis in range(3)
            ]
            + [
                pa.array(chromosomes, type=pa.string()),
                pa.array(genomic_positions, type=pa.int64()),
            ],
            schema=schema,
        )

        destination = OUT_DIR / structure["output_name"]
        temporary = destination.with_suffix(".arrow.tmp")
        try:
            with pa.ipc.new_file(str(temporary), table.schema) as writer:
                writer.write_table(table)
            _os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)

        with pa.ipc.open_file(str(destination)) as reader:
            written = reader.read_all()
        if written.schema != table.schema or written.num_rows != expected_length:
            raise ValueError(f"Arrow round-trip validation failed for {destination.name}")
        for axis in "xyz":
            if not np.isfinite(written[axis].to_numpy(zero_copy_only=False)).all():
                raise ValueError(f"Non-finite {axis} in {destination.name}")
        if written["coord"].null_count != expected_length - mapped_count:
            raise ValueError(f"Genomic mapping changed during write of {destination.name}")

        result = {
            "file": destination.name,
            "variant": structure["variant"],
            "fitted_id": structure["structure_id"],
            "rows": expected_length,
            "mapped": mapped_count,
            "first_rows": written.slice(0, 3).to_pylist(),
            "c1prime_distance_range": (
                float(c1prime_distances.min()),
                float(c1prime_distances.max()),
            ),
        }
        for axis, name in enumerate("xyz"):
            values = written[name].to_numpy(zero_copy_only=False)
            result[f"{name}_range"] = (float(values.min()), float(values.max()))
        return result

    return convert_structure, np, pa


@app.cell
def _(convert_structure, reference_segment, selected_archives):
    import tarfile as _tarfile

    summaries = []
    _selected_count = sum(len(group["structures"]) for group in selected_archives)
    for group in selected_archives:
        with _tarfile.open(group["archive_path"], "r:") as _archive:
            _members = {member.name: member for member in _archive.getmembers()}
            for item in group["structures"]:
                structure = {**item, "archive_name": group["archive_name"]}
                summaries.append(
                    convert_structure(
                        _archive,
                        _members[item["member_name"]],
                        structure,
                        reference_segment,
                    )
                )
                if len(summaries) == _selected_count or len(summaries) % 100 == 0:
                    print(f"Converted {len(summaries):,}/{_selected_count:,} conformations")
    return (summaries,)


@app.cell
def _(mo, summaries):
    if not summaries:
        summary_display = mo.md("No structures selected; set `MAX_STRUCTURES` above.")
    else:
        lines = [
            "## Validation summary",
            "",
            "Every output was reopened with `pyarrow.ipc.open_file`. All have non-null "
            "float64 `x`, `y`, `z`, string `chr`, and int64 `coord`. Ranges below are "
            "aggregated by variant so the full 4,800-file run stays readable. The C1′ "
            "separation is a base-pairing sanity check, not an output column.",
            "",
            "| Variant | files | rows/file | mapped/file | x range (Å) | y range (Å) | z range (Å) | C1′ distance (Å) |",
            "|---|---:|---|---|---|---|---|---|",
        ]
        _variants = list(dict.fromkeys(row["variant"] for row in summaries))
        for _variant in _variants:
            _rows = [row for row in summaries if row["variant"] == _variant]
            _row_counts = ",".join(str(value) for value in sorted({row["rows"] for row in _rows}))
            _mapped_counts = ",".join(
                str(value) for value in sorted({row["mapped"] for row in _rows})
            )
            lines.append(
                f"| {_variant} | {len(_rows):,} | {_row_counts} | {_mapped_counts} | "
                + " | ".join(
                    f"{min(row[f'{axis}_range'][0] for row in _rows):.3f}…"
                    f"{max(row[f'{axis}_range'][1] for row in _rows):.3f}"
                    for axis in "xyz"
                )
                + f" | {min(row['c1prime_distance_range'][0] for row in _rows):.3f}…"
                f"{max(row['c1prime_distance_range'][1] for row in _rows):.3f} |"
            )
        print(f"Wrote and validated {len(summaries):,} Arrow IPC files")
        for row in summaries[:4]:
            print(f"First three rows of {row['file']}:")
            for bead in row["first_rows"]:
                print(" ", bead)
        summary_display = mo.md("\n".join(lines))
    summary_display
    return


if __name__ == "__main__":
    app.run()
