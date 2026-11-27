import assert from "node:assert/strict";
import * as fs from "node:fs/promises";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { MapBundle, NodeSource, Protocol } from "../src/index.js";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const bundlePath = path.resolve(__dirname, "../example/oslo-small.mapbundle");
const bundleKey = "oslo-small.mapbundle";

const lonLatToTile = (lon, lat, z) => {
  const n = 2 ** z;
  const latRad = (lat * Math.PI) / 180;
  const x = Math.floor(((lon + 180) / 360) * n);
  const y = Math.floor(
    ((1 - Math.log(Math.tan(latRad) + 1 / Math.cos(latRad)) / Math.PI) / 2) * n,
  );
  return { x, y };
};

const clampToTileRange = (value, z) => {
  const max = 2 ** z - 1;
  if (value < 0) return 0;
  if (value > max) return max;
  return value;
};

const findFirstPmtilesSourceUrl = (styles) => {
  for (const style of styles) {
    if (!style || !style.sources) continue;
    for (const sourceName of Object.keys(style.sources)) {
      const source = style.sources[sourceName];
      if (
        source &&
        typeof source.url === "string" &&
        source.url.startsWith("mapbundle://") &&
        source.url.endsWith("/tilejson.json")
      ) {
        return source.url;
      }
    }
  }
  return undefined;
};

const findExistingTile = async (tilesInstance, header) => {
  const centerLon = (header.minLon + header.maxLon) / 2;
  const centerLat = (header.minLat + header.maxLat) / 2;
  const maxSearchZoom = Math.min(header.maxZoom, header.minZoom + 4);

  for (let z = header.minZoom; z <= maxSearchZoom; z++) {
    const candidates = [];
    const seen = new Set();

    const addCandidate = (x, y) => {
      const cx = clampToTileRange(x, z);
      const cy = clampToTileRange(y, z);
      const key = `${cx}/${cy}`;
      if (seen.has(key)) return;
      seen.add(key);
      candidates.push({ z, x: cx, y: cy });
    };

    const center = lonLatToTile(centerLon, centerLat, z);
    addCandidate(center.x, center.y);

    const corners = [
      lonLatToTile(header.minLon, header.minLat, z),
      lonLatToTile(header.minLon, header.maxLat, z),
      lonLatToTile(header.maxLon, header.minLat, z),
      lonLatToTile(header.maxLon, header.maxLat, z),
    ];
    for (const corner of corners) {
      addCandidate(corner.x, corner.y);
    }

    for (let dx = -2; dx <= 2; dx++) {
      for (let dy = -2; dy <= 2; dy++) {
        addCandidate(center.x + dx, center.y + dy);
      }
    }

    for (const candidate of candidates) {
      const tile = await tilesInstance.getZxy(
        candidate.z,
        candidate.x,
        candidate.y,
      );
      if (tile && tile.data && tile.data.byteLength > 0) {
        return candidate;
      }
    }
  }

  return undefined;
};

const createProtocolFixture = async () => {
  const source = new NodeSource(bundlePath, { fs, key: bundleKey });
  const mapbundle = new MapBundle(source);
  const protocol = new Protocol();
  protocol.add(mapbundle);

  const styles = await mapbundle.getStyles();
  const pmtilesTilejsonUrl = findFirstPmtilesSourceUrl(styles);
  if (!pmtilesTilejsonUrl) {
    throw new Error(
      "No PMTiles source URL found in oslo-small.mapbundle styles",
    );
  }

  return {
    source,
    mapbundle,
    protocol,
    pmtilesTilejsonUrl,
  };
};

test("Protocol.getData returns tilejson.json for a PMTiles source", async () => {
  const fixture = await createProtocolFixture();
  try {
    const response = await fixture.protocol.getData(
      {
        url: fixture.pmtilesTilejsonUrl,
        type: "json",
      },
      new AbortController(),
    );

    assert.ok(response);
    assert.ok(response.data);
    assert.equal(Array.isArray(response.data.tiles), true);
    assert.equal(response.data.tiles.length, 1);
    assert.match(response.data.tiles[0], /\/\{z\}\/\{x\}\/\{y\}$/);
    assert.equal(typeof response.data.minzoom, "number");
    assert.equal(typeof response.data.maxzoom, "number");
    assert.equal(Array.isArray(response.data.bounds), true);
    assert.equal(response.data.bounds.length, 4);
  } finally {
    await fixture.source.close();
  }
});

test("Protocol.getData returns a single vector tile from oslo-small.mapbundle", async () => {
  const fixture = await createProtocolFixture();
  try {
    const tilejsonResponse = await fixture.protocol.getData(
      {
        url: fixture.pmtilesTilejsonUrl,
        type: "json",
      },
      new AbortController(),
    );

    const tilesPattern = tilejsonResponse.data.tiles[0];
    const pmtilesFile = fixture.pmtilesTilejsonUrl
      .slice(
        fixture.pmtilesTilejsonUrl.indexOf(".mapbundle") +
          ".mapbundle".length +
          1,
      )
      .replace("/tilejson.json", "");

    const tilesInstance = await fixture.mapbundle.getTilesInstance(pmtilesFile);
    const header = await tilesInstance.getHeader();
    const existingTile = await findExistingTile(tilesInstance, header);

    assert.ok(
      existingTile,
      "Expected to find at least one existing tile in PMTiles",
    );

    const tileUrl = tilesPattern
      .replace("{z}", String(existingTile.z))
      .replace("{x}", String(existingTile.x))
      .replace("{y}", String(existingTile.y));

    const tileResponse = await fixture.protocol.getData(
      {
        url: tileUrl,
        type: "arrayBuffer",
      },
      new AbortController(),
    );

    assert.ok(tileResponse);
    assert.ok(tileResponse.data instanceof Uint8Array);
    assert.ok(tileResponse.data.byteLength > 0);
  } finally {
    await fixture.source.close();
  }
});

test("Protocol.getData tilejson output does not depend on .pmtiles extension", async () => {
  const protocol = new Protocol();
  const mockMapBundle = {
    source: {
      getKey() {
        return "mock.mapbundle";
      },
    },
    async getTilesInstance(file) {
      assert.equal(file, "data/sample.mbtiles");
      return {
        async getHeader() {
          return {
            minZoom: 1,
            maxZoom: 5,
            minLon: -10,
            minLat: -10,
            maxLon: 10,
            maxLat: 10,
          };
        },
      };
    },
  };

  protocol.add(mockMapBundle);

  const response = await protocol.getData(
    {
      url: "mapbundle://mock.mapbundle/data/sample.mbtiles/tilejson.json",
      type: "json",
    },
    new AbortController(),
  );

  assert.ok(response);
  assert.ok(response.data);
  assert.equal(response.data.tiles.length, 1);
  assert.equal(
    response.data.tiles[0],
    "mapbundle://mock.mapbundle/data/sample.mbtiles/{z}/{x}/{y}",
  );
});

test("Protocol.getData uses adapter TileJSON when header metadata is incomplete", async () => {
  const protocol = new Protocol();
  const mockMapBundle = {
    source: {
      getKey() {
        return "mock.mapbundle";
      },
    },
    async getTilesInstance(file) {
      assert.equal(file, "data/sample.mbtiles");
      return {
        async getHeader() {
          return { tileType: 2 };
        },
        async getTileJson(baseTilesUrl) {
          assert.equal(
            baseTilesUrl,
            "mapbundle://mock.mapbundle/data/sample.mbtiles",
          );
          return {
            tiles: [`${baseTilesUrl}/{z}/{x}/{y}`],
            minzoom: 3,
            maxzoom: 12,
            bounds: [19, 54, 23, 56],
          };
        },
      };
    },
  };

  protocol.add(mockMapBundle);

  const response = await protocol.getData(
    {
      url: "mapbundle://mock.mapbundle/data/sample.mbtiles/tilejson.json",
      type: "json",
    },
    new AbortController(),
  );

  assert.deepEqual(response.data, {
    tiles: ["mapbundle://mock.mapbundle/data/sample.mbtiles/{z}/{x}/{y}"],
    minzoom: 3,
    maxzoom: 12,
    bounds: [19, 54, 23, 56],
  });
});
