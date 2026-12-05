# Gopi et al. 2025 — in silico nanoscope

- **Paper:** Soundhararajan Gopi et al., “*In silico* nanoscope to study the interplay of genome organization and transcription regulation,” *Nucleic Acids Research* 53(6), 2025. [doi:10.1093/nar/gkaf189](https://doi.org/10.1093/nar/gkaf189)
- **Data:** [doi:10.5281/zenodo.13958906](https://doi.org/10.5281/zenodo.13958906)
- **System:** Mouse embryonic stem cells; the 200 kb *Nanog* locus, mm10 `chr6:122600000–122800000`.
- **Method:** Multiscale, experiment-informed coarse-grained molecular modeling and molecular dynamics, integrating genomic contacts, protein-localization data, and structural data.

## Data and download

`notebook.py` downloads `Insilico_Nanoscope.zip` (1,163,865,555 bytes, about 1.164 GB; MD5 `54e71d795a3a7a8e5e6244a56bf2251e`) into `data/`. An existing download is reused after size and checksum verification.

The conversion targets all six reduced mmCIF representations in `200kb_Nanog_CG_models/`: clusters 1, 1* (`Cluster1_`), 2, 3, 4, and 5. Each reduced file is about 1.09 MB uncompressed. They are streamed directly from the ZIP; the archive's much larger full-resolution models are not unpacked.

Each reduced model has 10,000 DNA pseudoatoms in chain A at 20 bp resolution, plus 525 pre-initiation-complex centers of mass in other chains. Coordinates are in Ångström. The DNA B-factor field contains H3K27Ac signal but is not copied to the basic Arrow structure schema.

## Output

One Arrow IPC file per model is written to `out/`:

- `cluster1.arrow`, `cluster1_star.arrow`, `cluster2.arrow`
- `cluster3.arrow`, `cluster4.arrow`, `cluster5.arrow`

Each file has 10,000 rows and exactly these columns:

| Column | Type | Meaning |
|---|---|---|
| `x`, `y`, `z` | float64 | Published coordinates, in Ångström (not rescaled) |
| `chr` | string | `chr6` |
| `coord` | int64 | 0-based genomic start of the 20 bp bead, in bp |

The six outputs total about 2.4 MB. Source, units, assembly, and mapping details are also stored as Arrow schema metadata.

## Run

From this directory:

```sh
uv run notebook.py
```

Or edit interactively:

```sh
uvx marimo edit --sandbox notebook.py
```

Dependencies are declared in the notebook's PEP 723 header. `MAX_STRUCTURES = None` near the top converts all six models; set it to a small integer for a trial. Downloads go to `data/`, results to `out/`, both resolved relative to the notebook. Existing outputs are replaced on rerun. The final notebook cells read the files back and validate their schemas, coordinates, and genomic positions.

## Caveats

- **Genomic mapping:** `coord` is inferred as `122600000 + 20 * DNA_record_index`, so starts run from 122600000 to 122799980 and intervals are half-open. The supplied mmCIF indices in every model instead end `…9997, 9998, 10000` (9999 is absent). Record order avoids putting the last bead outside the 200 kb interval. The deposit does not independently document strand orientation, so the assumption that record order runs toward increasing genomic coordinate should be reviewed.
- **Scope:** Only genomic DNA pseudoatoms are converted. PIC centers of mass are excluded because they are not genomic bins. The large atomistic/residue-level models, coarse simulation trajectories, and small fiber/protein modules are not converted; their mixed molecular contents or reduced coordinates do not share this direct 20 bp mapping.
