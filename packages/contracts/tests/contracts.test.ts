import { mkdtemp, readFile, readdir, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { afterAll, describe, expect, it } from "vitest";

import { generate, generatedDir, schemasDir } from "../scripts/generate-types.mjs";

describe("generated contracts", () => {
  let scratch = "";

  afterAll(async () => {
    if (scratch) {
      await rm(scratch, { recursive: true, force: true });
    }
  });

  it("keeps committed TypeScript in sync with the JSON Schemas", async () => {
    scratch = await mkdtemp(join(tmpdir(), "aps-contracts-"));
    await generate(scratch);

    const expected = (await readdir(scratch)).sort();
    const committed = (await readdir(generatedDir)).sort();
    expect(committed).toEqual(expected);

    for (const file of expected) {
      const [fresh, current] = await Promise.all([
        readFile(join(scratch, file), "utf8"),
        readFile(join(generatedDir, file), "utf8"),
      ]);
      expect(
        current.replace(/\r\n/g, "\n"),
        `${file} is stale; run npm run contracts:generate`,
      ).toBe(fresh.replace(/\r\n/g, "\n"));
    }
  });

  it("exports a type for every schema", async () => {
    const schemas = (await readdir(schemasDir)).filter((file) =>
      file.endsWith(".schema.json"),
    );
    const index = await readFile(join(generatedDir, "index.ts"), "utf8");

    expect(schemas.length).toBeGreaterThan(0);
    for (const file of schemas) {
      const schema = JSON.parse(await readFile(join(schemasDir, file), "utf8"));
      expect(index).toContain(`export type { ${schema.title} }`);
    }
  });
});
