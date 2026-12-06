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
        r"""
        # 3DGene topoi to Apache Arrow

        Convert representative structures from [3DGene](https://3dgene.igc.ed.ac.uk/),
        accompanying Chiang et al., **“Genome-wide chromosome architecture prediction
        reveals biophysical principles underlying gene structure”**
        ([DOI: 10.1016/j.xgen.2024.100698](https://doi.org/10.1016/j.xgen.2024.100698)).

        3DGene is a portal, not a single bulk deposit: it holds three common topology
        representatives for each of 10,742 active GM12878 genes. This notebook selects
        five genes on five chromosomes and converts all three topologies for each (15
        structures). It does not request the email-delivered archives of all 600 simulations.
        Each result is one Arrow IPC file with unchanged Cartesian coordinates and hg19
        genomic positions for consecutive 1 kbp chromatin beads.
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

    PORTAL = "https://3dgene.igc.ed.ac.uk"
    EXAMPLES = (
        {"gene": "GAPDH", "ensembl_id": "ENSG00000111640", "chromosome": "12"},
        {"gene": "CD40", "ensembl_id": "ENSG00000101017", "chromosome": "20"},
        {"gene": "ZBTB5", "ensembl_id": "ENSG00000168795", "chromosome": "9"},
        {"gene": "TERF1", "ensembl_id": "ENSG00000147601", "chromosome": "8"},
        {"gene": "PTPN22", "ensembl_id": "ENSG00000134242", "chromosome": "1"},
    )
    TOPOLOGIES = (1, 2, 3)

    # Limit the selected structure list for a quick trial; None converts all 15.
    MAX_STRUCTURES = None
    return BASE_DIR, DATA_DIR, EXAMPLES, MAX_STRUCTURES, OUT_DIR, PORTAL, TOPOLOGIES


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Download metadata and the small companion table

        Portal search results provide the published hg19 gene coordinates. The archived
        Ensembl GRCh37 API supplies strand; its coordinates must agree exactly with the
        portal. Edinburgh DataShare's **fig4.tar.gz** (125,527 bytes) supplies topos sizes,
        partner counts, and exact partner positions for three of the selected genes. These
        are used to validate, not replace, the coordinate reconstruction. Existing files
        are reused; new files are downloaded atomically into `data/`.
        """
    )
    return


@app.cell
def _():
    import os
    import shutil
    import time
    from urllib.request import Request, urlopen

    def download(url, destination, form=None, expected_bytes=None, attempts=3):
        """Reuse a cached download, or atomically fetch a URL with bounded retries."""
        if destination.exists():
            if expected_bytes is not None and destination.stat().st_size != expected_bytes:
                raise ValueError(f"Unexpected size for cached file: {destination}")
            return "cached"

        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_name(destination.name + ".part")
        last_error = None
        try:
            for attempt in range(attempts):
                try:
                    request = Request(
                        url,
                        data=form,
                        headers={"User-Agent": "3dgene-arrow-converter/1.0"},
                    )
                    with urlopen(request, timeout=60) as response, temporary.open("wb") as out:
                        shutil.copyfileobj(response, out)
                    if expected_bytes is not None and temporary.stat().st_size != expected_bytes:
                        raise ValueError(
                            f"{destination.name}: got {temporary.stat().st_size} bytes, "
                            f"expected {expected_bytes}"
                        )
                    os.replace(temporary, destination)
                    return "downloaded"
                except Exception as error:
                    last_error = error
                    temporary.unlink(missing_ok=True)
                    if attempt + 1 < attempts:
                        time.sleep(2**attempt)
            raise RuntimeError(f"Could not download {url}") from last_error
        finally:
            temporary.unlink(missing_ok=True)

    return (download,)


@app.cell
def _(DATA_DIR, EXAMPLES, PORTAL, download):
    from urllib.parse import urlencode

    FIG4_URL = (
        "https://datashare.ed.ac.uk/bitstreams/"
        "ab77c7d2-a003-4261-88b3-bf5cacb28c5c/download"
    )
    download_report = [
        {
            "item": "fig4.tar.gz",
            "status": download(
                FIG4_URL, DATA_DIR / "fig4.tar.gz", expected_bytes=125_527
            ),
        }
    ]
    for _example in EXAMPLES:
        _gene = _example["gene"]
        _ensembl_id = _example["ensembl_id"]
        _form = urlencode(
            {"search_key": "ensembl_id", "search_term": _ensembl_id}
        ).encode()
        download_report.append(
            {
                "item": f"{_gene} portal metadata",
                "status": download(
                    f"{PORTAL}/web/metadata.php",
                    DATA_DIR / "metadata" / f"{_ensembl_id}_portal.html",
                    form=_form,
                ),
            }
        )
        download_report.append(
            {
                "item": f"{_gene} GRCh37 metadata",
                "status": download(
                    f"https://grch37.rest.ensembl.org/lookup/id/{_ensembl_id}"
                    "?content-type=application/json",
                    DATA_DIR / "metadata" / f"{_ensembl_id}_ensembl.json",
                ),
            }
        )
    download_report
    return FIG4_URL, download_report


@app.cell
def _(DATA_DIR, EXAMPLES, download_report, mo):
    import html
    import json
    import re

    def portal_gene(path, ensembl_id):
        text = path.read_text()
        for row in re.findall(r"<tr[^>]*>(.*?)</tr>", text, flags=re.DOTALL):
            cells = [
                html.unescape(re.sub(r"<[^>]+>", "", cell)).strip()
                for cell in re.findall(r"<td[^>]*>(.*?)</td>", row, flags=re.DOTALL)
            ]
            if len(cells) == 6 and cells[0] == ensembl_id:
                return {
                    "ensembl_id": cells[0],
                    "chromosome": cells[1],
                    "start": int(cells[2]),
                    "end": int(cells[3]),
                    "gene": cells[5],
                }
        raise ValueError(f"No portal metadata row for {ensembl_id} in {path}")

    genes = []
    for _example in EXAMPLES:
        _ensembl_id = _example["ensembl_id"]
        _portal = portal_gene(
            DATA_DIR / "metadata" / f"{_ensembl_id}_portal.html", _ensembl_id
        )
        _archived = json.loads(
            (DATA_DIR / "metadata" / f"{_ensembl_id}_ensembl.json").read_text()
        )
        for _key in ("gene", "chromosome", "start", "end"):
            _archived_key = {
                "gene": "display_name",
                "chromosome": "seq_region_name",
            }.get(_key, _key)
            if _portal[_key] != _archived[_archived_key]:
                raise ValueError(
                    f"{_example['gene']}: portal {_key}={_portal[_key]!r}, "
                    f"Ensembl={_archived[_archived_key]!r}"
                )
        if _archived["assembly_name"] != "GRCh37":
            raise ValueError(f"{_example['gene']}: unexpected Ensembl assembly")
        genes.append({**_portal, "strand": _archived["strand"]})

    mo.vstack(
        [
            mo.md(f"Downloaded/reused **{len(download_report)}** metadata/table files."),
            mo.ui.table(
                [
                    {
                        "gene": g["gene"],
                        "chr": g["chromosome"],
                        "hg19_start": g["start"],
                        "hg19_end": g["end"],
                        "strand": "+" if g["strand"] == 1 else "−",
                    }
                    for g in genes
                ]
            ),
        ]
    )
    return (genes,)


@app.cell
def _(DATA_DIR, genes, mo):
    import csv
    import io
    import tarfile

    def archive_text(archive, member):
        extracted = archive.extractfile(member)
        if extracted is None:
            raise ValueError(f"Missing {member} in fig4.tar.gz")
        return extracted.read().decode("utf-8")

    topos_data = {}
    partner_data = {}
    with tarfile.open(DATA_DIR / "fig4.tar.gz", "r:gz") as _archive:
        _rows = csv.DictReader(
            io.StringIO(archive_text(_archive, "fig4/gene_topoi_data.dat")),
            delimiter="\t",
        )
        for _row in _rows:
            topos_data[_row["#gene"]] = {
                "partners": int(_row["num_of_partners"]),
                "size": int(_row["topos_size"]),
            }
        for _gene in ("ZBTB5", "TERF1", "PTPN22"):
            _rows = csv.DictReader(
                io.StringIO(archive_text(_archive, f"fig4/interact_{_gene}.dat")),
                delimiter="\t",
            )
            partner_data[_gene] = [int(_row["start"]) for _row in _rows]

    if len(topos_data) != 10_742:
        raise ValueError(f"Expected 10,742 topos records, found {len(topos_data)}")
    missing = [g["gene"] for g in genes if g["gene"] not in topos_data]
    if missing:
        raise ValueError(f"Genes absent from Figure 4 table: {missing}")

    mo.ui.table(
        [
            {
                "gene": gene["gene"],
                "topos_size_bp": topos_data[gene["gene"]]["size"],
                "ATAC_partners": topos_data[gene["gene"]]["partners"],
                "exact_partner_table": gene["gene"] in partner_data,
            }
            for gene in genes
        ]
    )
    return partner_data, topos_data


@app.cell
def _(DATA_DIR, MAX_STRUCTURES, PORTAL, TOPOLOGIES, download, genes):
    if MAX_STRUCTURES is not None and (
        not isinstance(MAX_STRUCTURES, int) or MAX_STRUCTURES < 0
    ):
        raise ValueError("MAX_STRUCTURES must be None or a non-negative integer")

    requested = [
        (gene, topology) for gene in genes for topology in TOPOLOGIES
    ]
    selected = requested if MAX_STRUCTURES is None else requested[:MAX_STRUCTURES]
    structures = []
    for _gene, _topology in selected:
        _stem = f"{_gene['ensembl_id']}_{_gene['gene']}_topo_{_topology}"
        _url = (
            f"{PORTAL}/3d_data/chr_{_gene['chromosome']}/"
            f"{_gene['ensembl_id']}_{_gene['gene']}/{_stem}.cif"
        )
        _path = DATA_DIR / "structures" / f"{_stem}.cif"
        _status = download(_url, _path)
        structures.append(
            {
                **_gene,
                "topology": _topology,
                "url": _url,
                "path": _path,
                "status": _status,
            }
        )
    structures
    return requested, selected, structures


@app.cell
def _(mo):
    mo.md(
        r"""
        ## Interpret CIF beads and recover hg19 starts

        The minimal `_atom_site` loops contain IDs, CPK-style `type_symbol`s and `Cartn_x/y/z`.
        The symbols are display colors, not chemistry: **O** red = coding, **S** yellow =
        promoter/ATAC partner, **P** orange = other ATAC, **N** blue = H3K27ac, **C** grey =
        H3K27me3, **B** pink = H3K9me3, and **H** white = unenriched.

        CIFs do not state locus origins. The companion data establish that the online CIF
        adds **100 kbp on each side** of the topos: bead count = topos size in kbp + 200.
        For each structure, the notebook tries each yellow bead as the gene promoter
        and finds the unique origin for which:
        1. positive-strand promoters are in the gene-start 1 kbp bin, or negative-strand
           promoters in the gene-end bin;
        2. every 1 kbp bin across the gene is red or yellow (yellow overrides red), and
           no red bead lies outside the gene;
        3. the remaining yellow beads match the published partner count, with the outer
           partners at beads 101 and `topos_kbp + 100`.

        For ZBTB5, TERF1 and PTPN22, every inferred partner coordinate must additionally
        equal the exact Figure 4 table. The same rule yields unique, validated origins for
        GAPDH and CD40. Coordinates are **0-based starts of consecutive 1 kbp bins**;
        `chr` is `chrN`. Do not generalize to other genes without these checks passing.
        """
    )
    return


@app.cell
def _(partner_data, topos_data):
    import math

    BEAD_TYPES = frozenset({"O", "S", "P", "N", "C", "B", "H"})

    def read_cif(path):
        beads = []
        in_atoms = False
        for line in path.read_text().splitlines():
            if not line.strip():
                continue
            if line.startswith("ATOM "):
                fields = line.split()
                if len(fields) != 6:
                    raise ValueError(f"{path.name}: malformed atom row: {line!r}")
                bead_id = int(fields[1])
                if bead_id != len(beads) + 1:
                    raise ValueError(f"{path.name}: IDs are not consecutive from 1")
                if fields[2] not in BEAD_TYPES:
                    raise ValueError(f"{path.name}: unknown bead type {fields[2]}")
                xyz = tuple(float(value) for value in fields[3:6])
                if not all(math.isfinite(value) for value in xyz):
                    raise ValueError(f"{path.name}: non-finite coordinate")
                beads.append((bead_id, fields[2], *xyz))
                in_atoms = True
            elif in_atoms:
                raise ValueError(f"{path.name}: unexpected content after atom rows")
        if not beads:
            raise ValueError(f"{path.name}: no ATOM rows")
        return beads

    def genomic_start(bead_id, origin):
        return origin + (bead_id - 1) * 1_000

    def resolve_locus(beads, gene):
        """Find and thoroughly validate the unique topos origin in hg19 bp."""
        name = gene["gene"]
        topos = topos_data[name]
        if topos["size"] % 1_000:
            raise ValueError(f"{name}: topos size is not a whole number of kbp")
        topos_kbp = topos["size"] // 1_000
        if len(beads) != topos_kbp + 200:
            raise ValueError(
                f"{name}: {len(beads)} beads != topos {topos_kbp} + 200 flank beads"
            )

        types = {bead[0]: bead[1] for bead in beads}
        yellow = [bead_id for bead_id, kind in types.items() if kind == "S"]
        # Ensembl coordinates are 1-based inclusive; subtract one for 0-based bins.
        promoter_position = gene["start"] if gene["strand"] == 1 else gene["end"]
        promoter_start = (promoter_position - 1) // 1_000 * 1_000
        gene_bin_start = (gene["start"] - 1) // 1_000 * 1_000
        gene_bin_end = (gene["end"] - 1) // 1_000 * 1_000
        solutions = []

        for promoter_id in yellow:
            origin = promoter_start - (promoter_id - 1) * 1_000
            gene_ids = range(
                (gene_bin_start - origin) // 1_000 + 1,
                (gene_bin_end - origin) // 1_000 + 2,
            )
            gene_ids = list(gene_ids)
            if any(types.get(bead_id) not in {"O", "S"} for bead_id in gene_ids):
                continue
            if any(
                kind == "O" and bead_id not in gene_ids
                for bead_id, kind in types.items()
            ):
                continue
            partners = [bead_id for bead_id in yellow if bead_id != promoter_id]
            if len(partners) != topos["partners"]:
                continue
            if not partners or partners[0] != 101 or partners[-1] != topos_kbp + 100:
                continue
            solutions.append((origin, promoter_id, partners))

        if len(solutions) != 1:
            raise ValueError(f"{name}: expected one locus solution, found {len(solutions)}")
        origin, promoter_id, partners = solutions[0]
        inferred_starts = [genomic_start(bead_id, origin) for bead_id in partners]
        if name in partner_data and inferred_starts != partner_data[name]:
            raise ValueError(f"{name}: inferred partners differ from Figure 4 coordinates")
        return {
            "origin": origin,
            "promoter_id": promoter_id,
            "partner_starts": inferred_starts,
            "topos_kbp": topos_kbp,
        }

    return BEAD_TYPES, genomic_start, read_cif, resolve_locus


@app.cell
def _(DATA_DIR, FIG4_URL, OUT_DIR, genomic_start, read_cif, resolve_locus):
    import pyarrow as pa

    ANNOTATIONS = {
        "O": "coding region",
        "S": "promoter or ATAC interaction partner",
        "P": "ATAC peak",
        "N": "H3K27ac enriched",
        "C": "H3K27me3 enriched",
        "B": "H3K9me3 enriched",
        "H": "unenriched",
    }

    def convert_structure(structure):
        import os

        beads = read_cif(structure["path"])
        locus = resolve_locus(beads, structure)
        name = structure["path"].stem
        coords = [genomic_start(bead[0], locus["origin"]) for bead in beads]
        chrom = f"chr{structure['chromosome']}"
        end_exclusive = locus["origin"] + len(beads) * 1_000
        topos_start = locus["origin"] + 100_000
        metadata = {
            b"paper_doi": b"10.1016/j.xgen.2024.100698",
            b"structure_portal": b"https://3dgene.igc.ed.ac.uk/",
            b"source_cif": structure["url"].encode(),
            b"topos_metadata": FIG4_URL.encode(),
            b"gene": structure["gene"].encode(),
            b"ensembl_id": structure["ensembl_id"].encode(),
            b"topology": str(structure["topology"]).encode(),
            b"genome_build": b"hg19",
            b"coord_convention": b"0-based start of each consecutive 1000 bp bin",
            b"locus_start": str(locus["origin"]).encode(),
            b"locus_end_exclusive": str(end_exclusive).encode(),
            b"topos_start": str(topos_start).encode(),
            b"topos_end_exclusive": str(topos_start + locus["topos_kbp"] * 1_000).encode(),
            b"promoter_bead_id": str(locus["promoter_id"]).encode(),
            b"gene_start_1based": str(structure["start"]).encode(),
            b"gene_end_1based": str(structure["end"]).encode(),
            b"gene_strand": str(structure["strand"]).encode(),
            b"coordinate_units": (
                b"published LAMMPS simulation units of sigma; physical sigma is "
                b"approximately 20-30 nm and fitted locally, not fixed angstrom units"
            ),
            b"bead_annotations": str(ANNOTATIONS).encode(),
        }
        schema = pa.schema(
            [
                pa.field("x", pa.float64(), nullable=False),
                pa.field("y", pa.float64(), nullable=False),
                pa.field("z", pa.float64(), nullable=False),
                pa.field("chr", pa.string(), nullable=False),
                pa.field("coord", pa.int64(), nullable=False),
                pa.field("bead_id", pa.int64(), nullable=False),
                pa.field("bead_type", pa.string(), nullable=False),
            ],
            metadata=metadata,
        )
        table = pa.Table.from_arrays(
            [
                pa.array([bead[axis] for bead in beads], type=pa.float64())
                for axis in (2, 3, 4)
            ]
            + [
                pa.array([chrom] * len(beads), type=pa.string()),
                pa.array(coords, type=pa.int64()),
                pa.array([bead[0] for bead in beads], type=pa.int64()),
                pa.array([bead[1] for bead in beads], type=pa.string()),
            ],
            schema=schema,
        )
        destination = OUT_DIR / f"{name}.arrow"
        temporary = destination.with_suffix(".arrow.part")
        try:
            with pa.ipc.new_file(temporary, table.schema) as writer:
                writer.write_table(table)
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return {
            "file": destination.name,
            "path": destination,
            "gene": structure["gene"],
            "topology": structure["topology"],
            "rows": len(beads),
            "chr": chrom,
            "first_coord": coords[0],
            "last_coord": coords[-1],
            "promoter_bead": locus["promoter_id"],
            "partner_table_checked": structure["gene"] in {"ZBTB5", "TERF1", "PTPN22"},
            "source_bytes": structure["path"].stat().st_size,
            "arrow_bytes": destination.stat().st_size,
        }

    return ANNOTATIONS, convert_structure, pa


@app.cell
def _(convert_structure, structures):
    conversions = [convert_structure(structure) for structure in structures]
    origins = {}
    for _structure, _result in zip(structures, conversions, strict=True):
        _gene = _structure["gene"]
        _origin = _result["first_coord"]
        if _gene in origins and origins[_gene] != _origin:
            raise ValueError(f"{_gene}: topologies have different locus origins")
        origins[_gene] = _origin
        print(
            f"wrote {_result['file']}: {_result['rows']} rows, "
            f"{_result['chr']}:{_result['first_coord']}-{_result['last_coord']}"
        )
    return conversions, origins


@app.cell
def _(MAX_STRUCTURES, conversions, mo, requested):
    mo.vstack(
        [
            mo.md(
                f"Selected **{len(conversions)}** of **{len(requested)}** requested "
                f"structures (`MAX_STRUCTURES={MAX_STRUCTURES!r}`), containing "
                f"**{sum(row['rows'] for row in conversions):,}** beads in total."
            ),
            mo.ui.table(
                [{key: value for key, value in row.items() if key != "path"} for row in conversions]
            ),
        ]
    )
    return


@app.cell
def _(conversions, mo, pa):
    import numpy as np

    validation = []
    for _result in conversions:
        _path = _result["path"]
        with pa.ipc.open_file(_path) as _reader:
            _table = _reader.read_all()
        _expected_types = {
            "x": pa.float64(),
            "y": pa.float64(),
            "z": pa.float64(),
            "chr": pa.string(),
            "coord": pa.int64(),
            "bead_id": pa.int64(),
            "bead_type": pa.string(),
        }
        if _table.column_names != list(_expected_types):
            raise ValueError(f"{_path.name}: unexpected columns {_table.column_names}")
        for _column, _expected in _expected_types.items():
            if _table.schema.field(_column).type != _expected:
                raise TypeError(f"{_path.name}: wrong type for {_column}")
        if _table.num_rows != _result["rows"]:
            raise ValueError(f"{_path.name}: row count changed after writing")
        _coord = _table["coord"].to_pylist()
        _expected_coord = list(
            range(
                _result["first_coord"],
                _result["first_coord"] + 1_000 * _result["rows"],
                1_000,
            )
        )
        if _coord != _expected_coord or len(set(_table["chr"].to_pylist())) != 1:
            raise ValueError(f"{_path.name}: invalid genomic bins")
        if _table.schema.metadata[b"genome_build"] != b"hg19":
            raise ValueError(f"{_path.name}: assembly metadata missing")

        _ranges = {}
        for _column in ("x", "y", "z"):
            _values = _table[_column].to_numpy(zero_copy_only=False)
            if not np.isfinite(_values).all():
                raise ValueError(f"{_path.name}: non-finite {_column}")
            _ranges[_column] = (float(_values.min()), float(_values.max()))
        validation.append(
            {
                "file": _path.name,
                "rows": _table.num_rows,
                "chr": _result["chr"],
                "coord_start": _coord[0],
                "coord_end": _coord[-1],
                "x_range": f"{_ranges['x'][0]:.3f} … {_ranges['x'][1]:.3f}",
                "y_range": f"{_ranges['y'][0]:.3f} … {_ranges['y'][1]:.3f}",
                "z_range": f"{_ranges['z'][0]:.3f} … {_ranges['z'][1]:.3f}",
            }
        )

    print(f"Validated {len(validation)} Arrow files in out/")
    mo.vstack(
        [
            mo.md(
                f"## Arrow read-back validation\n\nValidated **{len(validation)}** files: "
                "required dtypes, sequential genomic bins, finite coordinates, and hg19 metadata."
            ),
            mo.ui.table(validation),
        ]
    )
    return np, validation


@app.cell
def _(DATA_DIR, OUT_DIR, mo):
    mo.md(
        f"""
        ## Results and caveats

        - Inputs are cached under `{DATA_DIR}`; one Arrow IPC file per selected CIF is in
          `{OUT_DIR}`. `x`, `y`, `z` are float64 simulation-unit values copied as published.
          The paper defines one length unit σ per bead, approximately 20–30 nm only after
          local fitting; they are **not** automatically ångström despite CIF conventions.
        - `chr` and int64 `coord` are populated. Original IDs and color symbols are retained
          as `bead_id` and `bead_type`; source URLs, locus bounds, units and conventions are
          in Arrow schema metadata.
        - These are predicted GM12878 topologies, not experimental structures. The three
          files per gene represent common promoter–partner interaction networks, not three
          sequential time points or three of the raw 600 simulations.
        - The locus-origin reconstruction is an evidence-backed inference, not information
          explicitly stored in CIF. Exact supplementary partner tables check three genes;
          gene/color/topology invariants check all five. Review this before adding genes.
        - To try fewer structures, edit `MAX_STRUCTURES` near the top. Add portal examples
          only after checking their metadata and requiring a unique validated locus solution.
          Requests for arbitrary loci/raw simulation subsets require an email address on the
          portal's Downloads page and are intentionally not automated here.
        """
    )
    return


if __name__ == "__main__":
    app.run()
