import assert from "node:assert/strict";
import test from "node:test";

import { MapBundle } from "../src/index.js";
import {
  findConfigFile,
  joinBundlePath,
  resolveConfigPaths,
} from "../src/tileserver-config-utils.js";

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

class MockMbtiles {
  constructor(source) {
    this.source = source;
  }
}

const createStylesFixture = (files) => {
  const filelist = {};
  const contents = new Map();
  for (const [file, value] of Object.entries(files)) {
    const data = new TextEncoder().encode(JSON.stringify(value));
    const absoluteOffset = contents.size;
    filelist[file] = { absoluteOffset, size: data.byteLength };
    contents.set(absoluteOffset, data);
  }
  const source = {
    ...createMockSource(),
    async getBytes(offset) {
      return { data: contents.get(offset) };
    },
  };
  return new MapBundle(source, {
    protocols: [
      { protocol: "mbtiles", extensions: [".mbtiles"], class: MockMbtiles },
    ],
    cache: {
      async getFilelist() {
        return filelist;
      },
      async getResource(source, file) {
        return source.getBytes(filelist[file].absoluteOffset);
      },
    },
  });
};

test("getStyles resolves the rbt-local tileserver layout", async () => {
  const mapbundle = createStylesFixture({
    "config/config.json": {
      options: {
        paths: {
          root: "",
          styles: "../styles",
          fonts: "../fonts",
          mbtiles: "../data",
        },
      },
      data: {
        RBT: { mbtiles: "RBT.mbtiles" },
        TERRAIN: { mbtiles: "TERRAIN.mbtiles" },
      },
      styles: { "RBT-LIGHT": { style: "RBT-LIGHT/style.json" } },
    },
    "styles/RBT-LIGHT/style.json": {
      version: 8,
      name: "RBT-LIGHT",
      sources: {
        RBT: { type: "vector", url: "mbtiles://{RBT}" },
        TERRAIN: { type: "raster-dem", url: "mbtiles://{TERRAIN}" },
      },
      sprite: "{styleJsonFolder}/sprite",
      glyphs: "{fontstack}/{range}.pbf",
      layers: [],
    },
    "styles/RBT-LIGHT/sprite.json": {},
    "styles/RBT-LIGHT/iconset-maki-light.json": {},
    "data/RBT.mbtiles": {},
    "data/TERRAIN.mbtiles": {},
    "fonts/Test/0-255.pbf": {},
  });

  const styles = await mapbundle.getStyles();
  assert.equal(styles.length, 1);
  assert.equal(styles[0].name, "RBT-LIGHT");
  assert.equal(
    styles[0].sources.RBT.url,
    "mapbundle://mock.mapbundle/data/RBT.mbtiles/tilejson.json",
  );
  assert.equal(
    styles[0].sources.TERRAIN.url,
    "mapbundle://mock.mapbundle/data/TERRAIN.mbtiles/tilejson.json",
  );
  assert.equal(
    styles[0].sprite,
    "mapbundle://mock.mapbundle/styles/RBT-LIGHT/sprite",
  );
  assert.equal(
    styles[0].glyphs,
    "mapbundle://mock.mapbundle/fonts/{fontstack}/{range}.pbf",
  );
  const instance = await mapbundle.getTilesInstance("data/RBT.mbtiles");
  assert.ok(instance instanceof MockMbtiles);
});

test("getStyles resolves wrapped configs, root paths and sprite arrays", async () => {
  const mapbundle = createStylesFixture({
    "tileserver/Config/CONFIG.JSON": {
      options: {
        paths: {
          root: "..",
          styles: "./styles",
          sprites: "./sprites",
          fonts: "fonts",
          pmtiles: "data",
        },
      },
      styles: { light: { style: "light/style.json" } },
      data: { base: { pmtiles: "./BASE.pmtiles" } },
    },
    "tileserver/Styles/Light/Style.JSON": {
      version: 8,
      sources: { base: { type: "vector", url: "pmtiles://{base}" } },
      sprite: [{ id: "base", url: "icons/sprite" }],
      glyphs: "{fontstack}/{range}.pbf",
      layers: [],
    },
    "tileserver/data/BASE.pmtiles": {},
  });

  const [style] = await mapbundle.getStyles();
  assert.ok(style);
  assert.equal(
    style.sources.base.url,
    "mapbundle://mock.mapbundle/tileserver/data/BASE.pmtiles/tilejson.json",
  );
  assert.equal(
    style.sprite[0].url,
    "mapbundle://mock.mapbundle/tileserver/sprites/icons/sprite",
  );
  assert.equal(
    style.glyphs,
    "mapbundle://mock.mapbundle/tileserver/fonts/{fontstack}/{range}.pbf",
  );
});

test("config discovery prefers root, then config/config.json, and rejects ambiguity", () => {
  const filelist = {
    "CONFIG.JSON": {},
    "config/config.json": {},
    "other/config.json": {},
  };
  assert.equal(findConfigFile(filelist), "CONFIG.JSON");
  delete filelist["CONFIG.JSON"];
  assert.equal(findConfigFile(filelist), "config/config.json");
  delete filelist["config/config.json"];
  assert.equal(findConfigFile(filelist), "other/config.json");
  filelist["another/config.json"] = {};
  assert.throws(() => findConfigFile(filelist), /Multiple nested config.json/);
  assert.equal(findConfigFile({}), undefined);
});

test("bundle paths normalize parent segments and preserve root config defaults", () => {
  assert.equal(
    joinBundlePath("config", "../styles", "./light/style.json"),
    "styles/light/style.json",
  );
  assert.equal(
    joinBundlePath("tileserver\\config", "..\\data"),
    "tileserver/data",
  );
  assert.deepEqual(resolveConfigPaths({}, "config.json").options.paths, {
    root: "",
    styles: "styles",
  });
});

test("constructor registers options.protocols in addition to defaults", async () => {
  const cache = {
    async getFilelist() {
      return {
        "data/SAMPLE.MBTILES": { absoluteOffset: 11 },
      };
    },
  };

  const mapbundle = new MapBundle(createMockSource(), {
    cache,
    protocols: [
      { protocol: "mbtiles", extensions: [".mbtiles"], class: MockMbtiles },
    ],
  });

  assert.ok(mapbundle.protocols.pmtiles);
  assert.ok(mapbundle.protocols.mbtiles);

  const instance = await mapbundle.getTilesInstance("data/sample.mbtiles");
  assert.ok(instance instanceof MockMbtiles);
  assert.equal(instance.source.fileOffset, 11);
});

test("getTilesInstance uses registered protocol class based on file extension", async () => {
  const cache = {
    async getFilelist() {
      return {
        "data/SAMPLE.MBTILES": { absoluteOffset: 7 },
      };
    },
  };

  const mapbundle = new MapBundle(createMockSource(), { cache });
  mapbundle.addProtocols([
    { protocol: "mbtiles", extensions: [".mbtiles"], class: MockMbtiles },
  ]);

  const instance = await mapbundle.getTilesInstance("data/sample.mbtiles");
  const secondCall = await mapbundle.getTilesInstance("data/SAMPLE.MBTILES");

  assert.ok(instance instanceof MockMbtiles);
  assert.equal(instance, secondCall);
  assert.equal(instance.source.fileOffset, 7);
  assert.equal(instance.source.key, "mock.mapbundle/data/SAMPLE.MBTILES");
});

test("getTilesInstance throws when no protocol is registered for extension", async () => {
  const cache = {
    async getFilelist() {
      return {
        "data/sample.tif": { absoluteOffset: 9 },
      };
    },
  };

  const mapbundle = new MapBundle(createMockSource(), { cache });

  await assert.rejects(
    mapbundle.getTilesInstance("data/sample.tif"),
    /No tiles protocol registered for file data\/sample\.tif/,
  );
});
