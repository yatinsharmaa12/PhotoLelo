import { build } from "esbuild";
import { copyFile, cp, mkdir, readFile, writeFile } from "node:fs/promises";
import { basename } from "node:path";
const outdir = "../out";
await mkdir(outdir, { recursive: true });
const result = await build({
  entryPoints: ["src/main.jsx"],
  outdir,
  entryNames: "[name]-[hash]",
  metafile: true,
  bundle: true,
  jsx: "automatic",
  minify: true,
  external: ["/fonts/*"],
  define: { "process.env.NODE_ENV": '"production"' },
});
await cp("public", outdir, { recursive: true });
const outputs = Object.keys(result.metafile.outputs);
const script = basename(outputs.find((file) => file.endsWith(".js")));
const stylesheet = basename(outputs.find((file) => file.endsWith(".css")));
// Cached HTML from an earlier release still references these stable URLs.
await copyFile(outdir + "/" + script, outdir + "/main.js");
await copyFile(outdir + "/" + stylesheet, outdir + "/main.css");
const html = await readFile("public/index.html", "utf8");
await writeFile(
  outdir + "/index.html",
  html
    .replace("/main.js", "/" + script)
    .replace("/main.css", "/" + stylesheet),
);
