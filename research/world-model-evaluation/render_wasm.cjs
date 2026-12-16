const fs = require("node:fs");
const path = require("node:path");
const { createRequire } = require("node:module");

async function main() {
  const [modules, source] = process.argv.slice(2);
  const fromBackend = createRequire(path.join(modules, "entry.cjs"));
  const { instance } = fromBackend("@viz-js/viz");
  const { Resvg } = fromBackend("@resvg/resvg-js");
  const viz = await instance();
  const dot = fs.readFileSync(source, "utf8");
  const svg = viz.renderString(dot, { format: "svg", engine: "dot" });
  const layout = viz.renderString(dot, { format: "json", engine: "dot" });
  const png = new Resvg(svg, { fitTo: { mode: "zoom", value: 2.5 } }).render().asPng();
  const basename = source.slice(0, -4);
  fs.writeFileSync(basename + ".svg", svg);
  fs.writeFileSync(basename + ".png", png);
  process.stdout.write(layout);
}

main().catch(err => { console.error(err.message); process.exitCode = 1; });
