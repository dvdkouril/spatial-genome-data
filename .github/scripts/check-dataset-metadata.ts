// Every dataset folder changed since <base> needs a metadata.json whose source
// block records the license: url, license (null when none is stated) and
// license_from (where the license was found, or why there is none).
//   node check-dataset-metadata.ts <base commit>
import { execFileSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";

type Source = { url?: unknown; license?: unknown; license_from?: unknown };

const base = process.argv[2];
const changed = execFileSync("git", ["diff", "--name-only", base, "HEAD", "--", "datasets/"], { encoding: "utf8" });
const folders = [...new Set(changed.split("\n").filter(Boolean).map((path) => path.split("/")[1]))];

function problems(folder: string): string[] {
  const file = `datasets/${folder}/metadata.json`;
  if (!existsSync(file)) return ["no metadata.json"];
  let metadata: { source?: Source };
  try {
    metadata = JSON.parse(readFileSync(file, "utf8"));
  } catch {
    return ["metadata.json is not valid JSON"];
  }
  const source = metadata.source;
  if (typeof source !== "object" || source === null) return ["no source"];
  const missing: string[] = [];
  if (typeof source.url !== "string") missing.push("no source.url");
  if (!("license" in source)) missing.push("no source.license");
  if (typeof source.license_from !== "string" || source.license_from === "") missing.push("no source.license_from");
  return missing;
}

let failed = false;
for (const folder of folders) {
  if (!existsSync(`datasets/${folder}`)) continue; // removed by the pull request
  const found = problems(folder);
  if (found.length > 0) {
    // Shown on the pull request next to the file.
    console.log(`::error file=datasets/${folder}/metadata.json::${folder}: ${found.join(", ")}`);
    failed = true;
  } else {
    const { license, license_from }: Source = JSON.parse(readFileSync(`datasets/${folder}/metadata.json`, "utf8")).source;
    console.log(`${folder}: license ${license ?? "none stated"} (${license_from})`);
  }
}
process.exit(failed ? 1 : 0);
