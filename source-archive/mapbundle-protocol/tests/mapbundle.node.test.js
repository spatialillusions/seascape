import assert from "node:assert/strict";
import * as fs from "node:fs/promises";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { MapBundle, NodeSource } from "../src/index.js";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const bundlePath = path.resolve(__dirname, "../example/oslo-small.mapbundle");

test("reads oslo-small.mapbundle and returns all styles", async () => {
  const source = new NodeSource(bundlePath, { fs });

  try {
    const mapbundle = new MapBundle(source);
    const styles = await mapbundle.getStyles();

    assert.equal(styles.length, 2);
    assert.deepEqual(
      styles.map((style) => style.name),
      ["Protomaps - Light", "Protomaps - White"],
    );
  } finally {
    await source.close();
  }
});
