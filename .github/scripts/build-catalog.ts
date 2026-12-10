// The dataset catalog for the landing page: every datasets/<folder> with a
// metadata.json, and whether its structures are on the data bucket (its
// manifest.json exists there) or only its notebook is available, and why.
//   node build-catalog.ts <output file>
// Run from the repository root; reads the public manifests and conversions.csv.
import { existsSync, readdirSync, readFileSync, writeFileSync } from "node:fs";

const DATA = "https://pub-5c3f8ce35c924114a178c6e929fc3ac7.r2.dev"; // the converted structures
const CONVERSIONS = "https://pub-af0e26b4990647828ce49fa2a4961a70.r2.dev/conversions.csv"; // the conversion job's log
const REPO = "https://github.com/dvdkouril/spatial-genome-data";

// The same allow-list as agent/bin/convert-datasets.sh.
const REDISTRIBUTABLE = /^(CC0-1\.0|CC-BY(-SA)?(-[0-9.]+)?|MIT|GPL-[23]\.0-(only|or-later)|LicenseRef-NCBI-no-restrictions)$/;

type Source = { url?: string; license?: string | null; license_from?: string };
type Metadata = { id?: string; paper?: Record<string, unknown>; source?: Source };
type Manifest = { converted_at?: string; structures: { name: string; url: string; bytes: number }[] };
type Conversion = { folder: string; status: string; converted_at: string; note: string };

// Why the structures aren't available:
//   license    no redistributable license recorded: we can't host them
//   too_large  bigger than the conversion job uploads
//   failed     the notebook didn't produce structures
//   pending    not converted yet
type Status = "available" | "license" | "too_large" | "failed" | "pending";

// RFC 4180 CSV: quoted fields may contain commas, newlines and "" for a quote.
function parseCsv(text: string): string[][] {
  const rows: string[][] = [];
  let row: string[] = [], field = "", quoted = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) {
      if (c === '"' && text[i + 1] === '"') { field += '"'; i++; }
      else if (c === '"') quoted = false;
      else field += c;
    } else if (c === '"') quoted = true;
    else if (c === ",") { row.push(field); field = ""; }
    else if (c === "\n") { row.push(field); rows.push(row); row = []; field = ""; }
    else if (c !== "\r") field += c;
  }
  if (field || row.length) { row.push(field); rows.push(row); }
  return rows;
}

// The latest row of each folder in conversions.csv.
async function conversions(): Promise<Map<string, Conversion>> {
  const latest = new Map<string, Conversion>();
  const res = await fetch(CONVERSIONS);
  if (!res.ok) {
    console.warn(`conversions.csv: HTTP ${res.status}, reasons left out`);
    return latest;
  }
  const [header, ...rows] = parseCsv(await res.text());
  for (const values of rows) {
    const row = Object.fromEntries(header.map((h, i) => [h, values[i] ?? ""])) as Conversion;
    const seen = latest.get(row.folder);
    if (!seen || row.converted_at >= seen.converted_at) latest.set(row.folder, row);
  }
  return latest;
}

async function manifest(folder: string): Promise<Manifest | null> {
  const res = await fetch(`${DATA}/datasets/${folder}/manifest.json`);
  if (res.status === 404) return null;
  if (!res.ok) throw new Error(`${folder}: manifest.json HTTP ${res.status}`);
  return res.json();
}

function unavailable(source: Source | undefined, conversion: Conversion | undefined): { status: Status; reason: string } {
  const license = source?.license ?? null;
  const permitted = (license && REDISTRIBUTABLE.test(license)) || source?.license_from === "permission from authors";
  if (!permitted) return { status: "license", reason: "no redistributable license" };
  if (conversion?.status === "failed" && conversion.note.startsWith("too large")) {
    // e.g. "too large to upload: 1000 structures, 1.4 GB (limit 1 GB)"
    const size = conversion.note.match(/([\d.]+ GB)/)?.[1];
    return { status: "too_large", reason: size ? `too large to host (${size})` : "too large to host" };
  }
  if (conversion?.status === "failed") return { status: "failed", reason: "conversion failed" };
  return { status: "pending", reason: "not converted yet" };
}

const output = process.argv[2];
const folders = readdirSync("datasets").filter((f) => existsSync(`datasets/${f}/metadata.json`)).sort();
const log = await conversions();

const datasets = await Promise.all(
  folders.map(async (folder) => {
    const metadata: Metadata = JSON.parse(readFileSync(`datasets/${folder}/metadata.json`, "utf8"));
    const found = await manifest(folder);
    const common = {
      id: folder,
      paper: metadata.paper ?? null,
      source: metadata.source ?? null,
      notebook: existsSync(`datasets/${folder}/notebook.py`) ? `${REPO}/blob/main/datasets/${folder}/notebook.py` : null,
      folder: `${REPO}/tree/main/datasets/${folder}`,
    };
    if (found) {
      return {
        ...common,
        status: "available" as Status,
        structures: found.structures.length,
        bytes: found.structures.reduce((sum, s) => sum + s.bytes, 0),
        converted_at: found.converted_at ?? null,
        manifest: `${DATA}/datasets/${folder}/manifest.json`,
      };
    }
    return { ...common, ...unavailable(metadata.source, log.get(folder)) };
  }),
);

writeFileSync(output, JSON.stringify({ generatedAt: new Date().toISOString(), datasets }, null, 2) + "\n");
const counts = Object.groupBy(datasets, (d) => d.status);
console.log(`${datasets.length} datasets: ${Object.entries(counts).map(([s, l]) => `${l!.length} ${s}`).join(", ")}`);
