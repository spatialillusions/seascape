import assert from "node:assert/strict";
import test from "node:test";

import { MapBundle } from "../src/index.js";

const createMockSource = () => ({
  coverageCheck: 1,
  getKey() {
    return "mock.mapbundle";
  },
  clone(fileOffset, key) {
    return {
      fileOffset,
      key,
      getKey() {
        return key;
      },
      async getSize() {
        return 0;
      },
      async getBytes() {
        return { data: new ArrayBuffer(0) };
      },
    };
  },
});

test("getResourceAttempt resolves file names case-insensitively", async () => {
  let requestedFile = "";
  const cache = {
    async getFilelist() {
      return {
        "data/PHYSICAL.pmtiles": { absoluteOffset: 100 },
      };
    },
    async getResource(source, file) {
      requestedFile = file;
      return {
        data: new ArrayBuffer(1),
        cacheControl: undefined,
        expires: undefined,
      };
    },
  };

  const mapbundle = new MapBundle(createMockSource(), { cache });
  const resource = await mapbundle.getResourceAttempt("data/physical.pmtiles");

  assert.equal(requestedFile, "data/PHYSICAL.pmtiles");
  assert.ok(resource);
  assert.ok(resource.data instanceof ArrayBuffer);
});

test("getSourceInstance resolves file names case-insensitively", async () => {
  const cache = {
    async getFilelist() {
      return {
        "data/CULTURAL.pmtiles": { absoluteOffset: 42 },
      };
    },
  };

  const mapbundle = new MapBundle(createMockSource(), { cache });
  const source = await mapbundle.getSourceInstance("data/cultural.pmtiles");

  assert.equal(source.fileOffset, 42);
  assert.equal(source.key, "mock.mapbundle/data/CULTURAL.pmtiles");
});
