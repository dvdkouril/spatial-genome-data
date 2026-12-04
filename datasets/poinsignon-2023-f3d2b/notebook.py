# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "marimo",
#     "numpy",
#     "pyarrow",
#     "pyyaml",
# ]
# ///

import marimo

__generated_with = "0.25.2"
app = marimo.App(width="medium")


@app.cell
def _():
    import json
    import re
    import urllib.request
    from pathlib import Path

    import marimo as mo
    import numpy as np
    import pyarrow as pa
    import yaml

    return Path, json, mo, np, pa, re, urllib, yaml


@app.cell
def _(Path):
    BASE_DIR = Path(__file__).resolve().parent
    DATA_DIR = BASE_DIR / "data"
    OUT_DIR = BASE_DIR / "out"
    DATA_DIR.mkdir(exist_ok=True)
    OUT_DIR.mkdir(exist_ok=True)

    ZENODO_RECORD = 7778554  # version resolved by 10.5281/zenodo.7740302
    WORKFLOW_COMMIT = "4f8bc87ab4619dae52a116da04914bc5ce15ea74"

    # Set to a small integer for a trial run; None converts the whole deposit.
    MAX_STRUCTURES = None

    return BASE_DIR, DATA_DIR, MAX_STRUCTURES, OUT_DIR, WORKFLOW_COMMIT, ZENODO_RECORD


@app.cell
def _(mo):
    mo.md(
        """
        # Poinsignon et al. (2023): fungal 3D genome models

        This notebook converts the 13 whole-genome PDB structures in
        [Zenodo 10.5281/zenodo.7740302](https://doi.org/10.5281/zenodo.7740302)
        to one Arrow IPC file per structure. The accompanying paper is
        **“3D models of fungal chromosomes to enhance visual integration of omics data”**
        ([10.1093/nargab/lqad104](https://doi.org/10.1093/nargab/lqad104)).

        The deposit contains models for *Neurospora crassa* (3),
        *Saccharomyces cerevisiae* (2), and *Schizosaccharomyces pombe* (8).
        Each PDB is one condition/time point, not an ensemble of `MODEL` records.
        """
    )
    return


@app.cell
def _(MAX_STRUCTURES, mo):
    # Filenames do not encode all resolutions, so pair every PDB explicitly with
    # the configuration identified in the paper and 3DGB's examples/paper page.
    STRUCTURES = [
        {"pdb": "NCRAS_WT2.pdb", "config": "config_n_crassa_nc14.yml", "species": "NCRAS"},
        {"pdb": "NCRAS_WT_annotated_H3K27.pdb", "config": "config_n_crassa_WT.yml", "species": "NCRAS"},
        {"pdb": "NCRAS_hp0_annotated_H3K27.pdb", "config": "config_n_crassa_hp1.yml", "species": "NCRAS"},
        {"pdb": "SCERE_M_WT_annotated_HR_CARs.pdb", "config": "config_s_cerevisiae_Const_M.yml", "species": "SCERE"},
        {"pdb": "SCERE_M_mcd1p_depleted_annotated_WT_HR_CARs.pdb", "config": "config_s_cerevisiae_Const_mcd1.yml", "species": "SCERE"},
        {"pdb": "SPOMB_20min.pdb", "config": "config_s_pombe_20min.yml", "species": "SPOMB"},
        {"pdb": "SPOMB_30min.pdb", "config": "config_s_pombe_30min.yml", "species": "SPOMB"},
        {"pdb": "SPOMB_40min.pdb", "config": "config_s_pombe_40min.yml", "species": "SPOMB"},
        {"pdb": "SPOMB_50min.pdb", "config": "config_s_pombe_50min.yml", "species": "SPOMB"},
        {"pdb": "SPOMB_60min.pdb", "config": "config_s_pombe_60min.yml", "species": "SPOMB"},
        {"pdb": "SPOMB_70min.pdb", "config": "config_s_pombe_70min.yml", "species": "SPOMB"},
        {"pdb": "SPOMB_80min.pdb", "config": "config_s_pombe_80min.yml", "species": "SPOMB"},
        {"pdb": "SPOMB_120min.pdb", "config": "config_s_pombe_120min.yml", "species": "SPOMB"},
    ]
    selected_structures = STRUCTURES[:MAX_STRUCTURES]
    mo.md(
        f"**{len(selected_structures)} of {len(STRUCTURES)} structures selected.** "
        "Set `MAX_STRUCTURES` near the top to change this. "
        "The N. crassa WT2 / WT / hp0 files map respectively to the nc14 (10 kb), "
        "WT (50 kb), and hp1 (50 kb) configurations."
    )
    return STRUCTURES, selected_structures


@app.cell
def _(mo):
    mo.md(
        """
        ## Download PDBs and parameters

        Zenodo's fixed version record supplies the URLs and expected byte sizes.
        Existing files are reused. The GIF animations and raw-data spreadsheet are
        not needed for coordinate conversion and are not downloaded.
        """
    )
    return


@app.cell
def _(Path, urllib):
    def download_file(url, destination, expected_size):
        destination = Path(destination)
        if destination.exists():
            actual_size = destination.stat().st_size
            if actual_size != expected_size:
                raise ValueError(
                    f"Cached {destination} has {actual_size} bytes; expected {expected_size}"
                )
            print(f"Using cached {destination.name} ({actual_size:,} bytes)")
            return destination
        if expected_size > 5 * 1024**3:
            raise ValueError(f"Refusing to download a file larger than 5 GiB: {url}")

        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_name(destination.name + ".part")
        request = urllib.request.Request(
            url, headers={"User-Agent": "spatial-genome-data-converter/1.0"}
        )
        try:
            with urllib.request.urlopen(request, timeout=180) as response:
                content_length = response.headers.get("Content-Length")
                if content_length is not None and int(content_length) > 5 * 1024**3:
                    raise ValueError(f"Refusing to download a file larger than 5 GiB: {url}")
                with temporary.open("wb") as output:
                    while chunk := response.read(1024 * 1024):
                        output.write(chunk)
            if temporary.stat().st_size != expected_size:
                raise ValueError(
                    f"Downloaded {temporary.stat().st_size} bytes for {destination.name}; "
                    f"expected {expected_size}"
                )
            temporary.replace(destination)
            print(f"Downloaded {destination.name} ({expected_size:,} bytes)")
        finally:
            temporary.unlink(missing_ok=True)
        return destination

    return (download_file,)


@app.cell
def _(DATA_DIR, ZENODO_RECORD, download_file, json, selected_structures, urllib):
    request = urllib.request.Request(
        f"https://zenodo.org/api/records/{ZENODO_RECORD}",
        headers={"User-Agent": "spatial-genome-data-converter/1.0"},
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        zenodo_record = json.load(response)
    zenodo_files = {entry["key"]: entry for entry in zenodo_record["files"]}

    for _item in selected_structures:
        for _role in ("pdb", "config"):
            _filename = _item[_role]
            _entry = zenodo_files[_filename]
            download_file(_entry["links"]["self"], DATA_DIR / _filename, _entry["size"])

    return zenodo_record


@app.cell
def _(mo):
    mo.md(
        """
        ## Reference chromosomes and bin positions

        The workflow's own chromosome-only FASTAs provide the reference lengths:
        N. crassa nc14, S. cerevisiae R64/S288C, and S. pombe ASM294v2.19.
        They total about 66 MB and are pinned to a 3DGB commit for reproducibility.

        **Atom order alone is not a genomic position.** The source workflow's
        [`convert_to_g3d.py`](https://github.com/data-fun/3d-genome-builder/blob/4f8bc87ab4619dae52a116da04914bc5ce15ea74/scripts/convert_to_g3d.py)
        uses `atom_serial - 1` as an index into the concatenated
        full-resolution chromosome bins. Serial gaps are bins removed during cleanup;
        chromosome offsets also produce gaps between chains. We follow that rule and
        subtract the cumulative full-bin count for each chromosome. Consequently,
        `coord` is the zero-based genomic bin start in bp and missing bins remain
        missing rather than being silently renumbered.
        """
    )
    return


@app.cell
def _(DATA_DIR, WORKFLOW_COMMIT, download_file, selected_structures):
    GENOMES = {
        "NCRAS": {
            "filename": "NCRAS_genome_chromosomes_only.fasta",
            "size": 41035941,
            "assembly": "nc14",
        },
        "SCERE": {
            "filename": "SCERE_genome_chromosomes_only.fasta",
            "size": 12223465,
            "assembly": "R64/S288C",
        },
        "SPOMB": {
            "filename": "SPOMB_genome_chromosomes_only.fasta",
            "size": 12729186,
            "assembly": "ASM294v2.19",
        },
    }
    for _species in sorted({item["species"] for item in selected_structures}):
        _genome = GENOMES[_species]
        _url = (
            "https://raw.githubusercontent.com/data-fun/3d-genome-builder/"
            f"{WORKFLOW_COMMIT}/examples/paper/{_genome['filename']}"
        )
        download_file(_url, DATA_DIR / _genome["filename"], _genome["size"])

    return (GENOMES,)


@app.cell
def _(DATA_DIR, GENOMES, selected_structures, yaml):
    def fasta_lengths(path):
        lengths = []
        current_length = None
        with path.open() as fasta:
            for line in fasta:
                if line.startswith(">"):
                    if current_length is not None:
                        lengths.append(current_length)
                    current_length = 0
                else:
                    if current_length is None:
                        raise ValueError(f"Sequence data before FASTA header in {path}")
                    current_length += len(line.strip())
        if current_length is not None:
            lengths.append(current_length)
        if not lengths or any(length == 0 for length in lengths):
            raise ValueError(f"No complete chromosome sequences found in {path}")
        return lengths

    references = {}
    for _item in selected_structures:
        _species = _item["species"]
        if _species not in references:
            _genome = GENOMES[_species]
            _lengths = fasta_lengths(DATA_DIR / _genome["filename"])
            references[_species] = _lengths
            print(
                f"{_species} ({_genome['assembly']}): {len(_lengths)} chromosomes, "
                f"{sum(_lengths):,} bp"
            )

    resolutions = {}
    for _item in selected_structures:
        _config = yaml.safe_load((DATA_DIR / _item["config"]).read_text())
        _configured = _config["pastis_resolutions"]
        if len(_configured) != 1:
            raise ValueError(f"Expected one PASTIS resolution in {_item['config']}")
        resolutions[_item["pdb"]] = int(_configured[0])

    return fasta_lengths, references, resolutions


@app.cell
def _(mo):
    mo.md(
        """
        ## Parse and write Arrow IPC

        PDB ATOM fields supply `x`, `y`, `z` unchanged. `C01`–`Cnn` residue names
        (also chain A onward) supply chromosome ordinals, exported as `chr1`–`chrN`.
        For each atom, the genomic start is `(atom_serial - 1 - chromosome_offset) *
        resolution`. Assertions check chain/residue consistency, unique increasing
        serials, contiguous chromosomes, and final-bin bounds. Outputs contain only
        `x`, `y`, `z` (float64), `chr` (string), and `coord` (int64).
        """
    )
    return


@app.cell
def _(np, pa, re):
    def pdb_to_arrow(pdb_path, output_path, resolution, chromosome_lengths):
        bin_counts = [(length + resolution - 1) // resolution for length in chromosome_lengths]
        offsets = np.cumsum([0] + bin_counts[:-1])
        x, y, z, chromosomes, coordinates = [], [], [], [], []
        seen_serials = set()
        chromosome_order = []
        previous_serial = 0

        with pdb_path.open() as pdb:
            for line_number, line in enumerate(pdb, start=1):
                if line.startswith("MODEL"):
                    raise ValueError(f"Unexpected multi-model PDB record in {pdb_path}")
                if not line.startswith("ATOM"):
                    continue

                serial = int(line[6:11])
                match = re.fullmatch(r"C(\d+)", line[17:20].strip())
                if match is None:
                    raise ValueError(f"Unexpected residue name at {pdb_path}:{line_number}")
                chromosome_index = int(match.group(1)) - 1
                if not 0 <= chromosome_index < len(chromosome_lengths):
                    raise ValueError(f"Unknown chromosome at {pdb_path}:{line_number}")
                if int(line[22:26]) != chromosome_index + 1:
                    raise ValueError(f"Residue number mismatch at {pdb_path}:{line_number}")
                if line[21] != chr(ord("A") + chromosome_index):
                    raise ValueError(f"Chain/residue mismatch at {pdb_path}:{line_number}")
                if serial in seen_serials or serial <= previous_serial:
                    raise ValueError(f"Non-unique or unordered serial at {pdb_path}:{line_number}")
                seen_serials.add(serial)
                previous_serial = serial

                if not chromosome_order or chromosome_order[-1] != chromosome_index:
                    if chromosome_index in chromosome_order:
                        raise ValueError(f"Non-contiguous chromosome in {pdb_path}")
                    chromosome_order.append(chromosome_index)

                bin_index = serial - 1 - int(offsets[chromosome_index])
                if not 0 <= bin_index < bin_counts[chromosome_index]:
                    raise ValueError(f"Out-of-range genomic bin at {pdb_path}:{line_number}")
                coordinate = bin_index * resolution
                if coordinate >= chromosome_lengths[chromosome_index]:
                    raise ValueError(f"Invalid final genomic bin at {pdb_path}:{line_number}")

                x.append(float(line[30:38]))
                y.append(float(line[38:46]))
                z.append(float(line[46:54]))
                chromosomes.append(f"chr{chromosome_index + 1}")
                coordinates.append(coordinate)

        if not x or chromosome_order != list(range(len(chromosome_lengths))):
            raise ValueError(f"Missing chromosomes or coordinates in {pdb_path}")

        schema = pa.schema(
            [
                ("x", pa.float64()),
                ("y", pa.float64()),
                ("z", pa.float64()),
                ("chr", pa.string()),
                ("coord", pa.int64()),
            ]
        )
        table = pa.Table.from_arrays(
            [
                pa.array(np.asarray(x, dtype=np.float64)),
                pa.array(np.asarray(y, dtype=np.float64)),
                pa.array(np.asarray(z, dtype=np.float64)),
                pa.array(chromosomes, type=pa.string()),
                pa.array(np.asarray(coordinates, dtype=np.int64)),
            ],
            schema=schema,
        )
        with pa.ipc.new_file(output_path, table.schema) as writer:
            writer.write_table(table)
        return table, sum(bin_counts)

    return (pdb_to_arrow,)


@app.cell
def _(DATA_DIR, OUT_DIR, Path, mo, np, pa, pdb_to_arrow, references, resolutions, selected_structures):
    expected_schema = pa.schema(
        [
            ("x", pa.float64()),
            ("y", pa.float64()),
            ("z", pa.float64()),
            ("chr", pa.string()),
            ("coord", pa.int64()),
        ]
    )
    output_files = []
    summary_rows = []
    preview_rows = []

    for _item in selected_structures:
        output_path = OUT_DIR / f"{Path(_item['pdb']).stem}.arrow"
        source_table, full_bin_count = pdb_to_arrow(
            DATA_DIR / _item["pdb"],
            output_path,
            resolutions[_item["pdb"]],
            references[_item["species"]],
        )

        # Read each finished IPC file back and verify both schema and contents.
        with pa.memory_map(str(output_path)) as source:
            table = pa.ipc.open_file(source).read_all()
        assert table.schema.equals(expected_schema)
        assert table.equals(source_table)
        assert table.num_rows > 0
        for axis in ("x", "y", "z"):
            assert np.isfinite(table[axis].to_numpy()).all()
        assert all(value is not None for value in table["chr"].to_pylist())
        assert all(value is not None and value >= 0 for value in table["coord"].to_pylist())

        output_files.append(output_path)
        coordinate_values = table["coord"].to_numpy()
        row = {
            "structure": output_path.stem,
            "resolution_bp": resolutions[_item["pdb"]],
            "beads": table.num_rows,
            "chromosomes": len(set(table["chr"].to_pylist())),
            "removed_bins": full_bin_count - table.num_rows,
        }
        for axis in ("x", "y", "z"):
            values = table[axis].to_numpy()
            row[f"{axis}_range"] = f"{values.min():.3f} to {values.max():.3f}"
        row["coord_range_bp"] = f"{coordinate_values.min():,} to {coordinate_values.max():,}"
        summary_rows.append(row)

        for index in range(min(3, table.num_rows)):
            preview = {"structure": output_path.stem}
            preview.update({name: table[name][index].as_py() for name in table.column_names})
            preview_rows.append(preview)
        print(
            f"Wrote {output_path.name}: {table.num_rows:,} beads, "
            f"{row['chromosomes']} chromosomes, {resolutions[_item['pdb']]:,} bp bins"
        )

    print(f"\nConverted {len(output_files)} structures into {OUT_DIR}")
    mo.ui.table(summary_rows, selection=None)
    return output_files, preview_rows, summary_rows


@app.cell
def _(mo, preview_rows):
    mo.md("### First rows of each output (check that chromosome starts are not forced to zero)")
    mo.ui.table(preview_rows, selection=None)
    return


@app.cell
def _(mo):
    mo.md(
        """
        ## Caveats

        * Coordinates are the published PDB numeric values. Although PDB fields are
          nominally in ångström, PASTIS does not provide a calibrated physical scale;
          no unit conversion or centering is applied.
        * The source cleanup removed poorly inferred and outlier beads. Their genomic
          bins remain absent. Some chromosomes start after bin zero and some end before
          the last reference bin; this is intentional.
        * PDB B-factors contain visualization constants or ChIP-seq/CAR annotations,
          not genomic positions, and are not exported.
        * The `hp0` output name preserves the deposit's filename; the paper describes
          this sample as the HP1-deficient **hpo** mutant.
        """
    )
    return


if __name__ == "__main__":
    app.run()
