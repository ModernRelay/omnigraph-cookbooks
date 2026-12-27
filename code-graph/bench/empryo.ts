// Empryo's call graph over one checkout, as the raw TSV tools.py reads.
//
//   bun empryo.ts EMPRYO_SRC CHECKOUT OUT.tsv
//
// EMPRYO_SRC is a checkout of github.com/proxysoul/Empryo with its
// dependencies installed (`bun install --frozen-lockfile --ignore-scripts`).
// Empryo ships no command that prints its graph, so this starts its repo map
// the way its intelligence worker does (initForbidden, new RepoMap, scan) and
// reads the `calls` table its getCallers and getCallees return. The scan
// writes `.soulforge/` into CHECKOUT and may append to its `.gitignore`, so
// give it its own copy.
//
// One line per call: caller file, caller name, caller line, callee file,
// callee name, callee line, 1-based. The callee is named in the file Empryo
// resolved its import to. When Empryo did not link the call to an exported
// symbol there, the line is that of the first symbol of the name in the file,
// from Empryo's own symbols, so a name it matched is not dropped for want of a
// line.
import { Database } from "bun:sqlite";
import { writeFileSync } from "node:fs";
import { join, resolve } from "node:path";

const [src, checkout, out] = process.argv.slice(2).map((p) => resolve(p));
const { initForbidden } = await import(join(src, "src/core/security/forbidden.ts"));
const { RepoMap } = await import(join(src, "src/core/intelligence/repo-map.ts"));

initForbidden(checkout);
const map = new RepoMap(checkout);
map.onError = (message: string) => console.error(`empryo: ${message}`);
const started = performance.now();
await map.scan();
const seconds = (performance.now() - started) / 1000;
const stats = map.getStats();
await map.close();

const db = new Database(join(checkout, ".soulforge", "repomap.db"), { readonly: true });
const rows = db
  .query(
    `SELECT cf.path, s.name, s.line, f.path, c.callee_name,
            COALESCE(s2.line, (SELECT MIN(x.line) FROM symbols x
                               WHERE x.file_id = c.callee_file_id AND x.name = c.callee_name), 0)
     FROM calls c
     JOIN symbols s ON s.id = c.caller_symbol_id
     JOIN files cf ON cf.id = s.file_id
     JOIN files f ON f.id = c.callee_file_id
     LEFT JOIN symbols s2 ON s2.id = c.callee_symbol_id
     ORDER BY cf.path, s.line, f.path, c.callee_name, c.line`,
  )
  .values();
db.close();
writeFileSync(out, rows.map((r) => `${r.join("\t")}\n`).join(""));
console.error(
  `scan ${seconds.toFixed(1)} s: ${stats.files} files, ${stats.symbols} symbols, ${rows.length} calls`,
);
