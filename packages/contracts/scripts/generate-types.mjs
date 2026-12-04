import { mkdir, readdir, readFile, rm, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { compileFromFile } from "json-schema-to-typescript";

const packageRoot = fileURLToPath(new URL("..", import.meta.url));
export const schemasDir = join(packageRoot, "schemas");
export const generatedDir = join(packageRoot, "src", "generated");

const toLf = (text) => text.replace(/\r\n/g, "\n");

const BANNER = `/* eslint-disable */
/**
 * Generated from backend JSON Schema by \`npm run contracts:generate\`.
 * Do not edit by hand.
 */`;

export async function generate(outDir = generatedDir) {
  const files = (await readdir(schemasDir))
    .filter((file) => file.endsWith(".schema.json"))
    .sort();

  await rm(outDir, { recursive: true, force: true });
  await mkdir(outDir, { recursive: true });

  const exports = [];
  for (const file of files) {
    const name = file.replace(/\.schema\.json$/, "");
    const schema = JSON.parse(await readFile(join(schemasDir, file), "utf8"));
    const title = schema.title;
    if (!title) {
      throw new Error(`${file} is missing a root title`);
    }

    const typescript = await compileFromFile(join(schemasDir, file), {
      bannerComment: BANNER,
      additionalProperties: false,
      style: { singleQuote: true, semi: true, tabWidth: 2 },
    });
    // Prettier keeps the input's line endings, and a Windows checkout can hand
    // us CRLF schemas. Always emit LF so committed output is byte-stable.
    await writeFile(join(outDir, `${name}.ts`), toLf(typescript), "utf8");
    exports.push({ module: `./${name}`, type: title });
  }

  await writeFile(
    join(outDir, "index.ts"),
    toLf(
      `${BANNER}\n\n${exports
        .map((entry) => `export type { ${entry.type} } from '${entry.module}';`)
        .join("\n")}\n`,
    ),
    "utf8",
  );

  return exports;
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const exports = await generate();
  console.log(`generated ${exports.length} contract modules in ${generatedDir}`);
}
