# maplibre-mapbundle-protocol

Custom MapLibre GL JS protocol for reading MapBundle archives containing PMTiles and style resources.

Works with:

- Local files selected via an `<input type="file">` (no server required)
- Relative or absolute HTTP(S) URLs to remote TilePackages

The protocol streams tiles, glyphs and sprites directly from the archive.

## Install

```bash
npm add maplibre-mapbundle-protocol
```

## Import (ESM)

```js
import {
  Protocol,
  FileSource,
  MapBundle,
} from "maplibre-mapbundle-protocol";
```

## Local File MapBundle

```js
const protocol = new Protocol({ 
  metadata: true,
  debug: true 
});
maplibregl.addProtocol("mapbundle", protocol.package);

async function initFromFile(file) {
  const pkg = new MapBundle(new FileSource(file));
  protocol.add(pkg); // register so sprite/glyph URLs resolve
  const styles = await pkg.getStyles();
  new maplibregl.Map({ container: "map", style: styles[0] });
}
```

On HTTP(S) you can instead point a style source to a relative URL:

```js
url: "mapbundle://./data/archive.mapbundle";
```

## Vector Style Rewriting

`TilePackage#getStyles()` for replaces any `url` with a `tiles` array (`mapbundle://<key>/{z}/{x}/{y}`), and sets `sprite` & `glyphs` to protocol endpoints. This avoids extra TileJSON requests that fail under `file://`.

## API Summary

- `new MapBundle(source, { coverageCheck, protocols, cache })` – `source` is URL string or `FileSource`. `coverageCheck` defaults to `true` enabling coverage map. `protocols` allows registering additional tile archive protocols at initialization.
- `MapBundle#getHeader()` – name, zooms, bounds, tile type.
- `MapBundle#getStyles()` – gets all styles from the package.
- `MapBundle#getFilelist()` – gets the file list from the archive.
- `MapBundle#getFile(file, signal)` – gets a specific file's data from the archive.
- `MapBundle#getFileAsJson(file, signal)` – gets a specific file from the archive and parses it as JSON.
- `MapBundle#addProtocols(protocolArray)` – registers additional tile archive protocols after initialization.
- `MapBundle#getSourceInstance(file)` – returns an archive-backed source instance for the named file, useful when wiring the data into an external protocol/runtime such as PMTiles.
- `Protocol.add(pkg)` – register local file-backed packages for glyph/sprite resolution.
- `Protocol` options:
  - `metadata` (boolean, default: false) – load metadata section for attribution and inspection
  - `errorOnMissingTile` (boolean, default: false) – raise error when tile is missing instead of returning empty array
  - `debug` (boolean, default: false) – enable debug logging for tile fetches and events

## Additional Tile Protocols

`MapBundle` includes built-in support for `.pmtiles`, and can be extended to support additional tile archive formats such as `.mbtiles` or `.tif` using protocol adapters.

### Registering Additional Protocols

You can register additional protocols either:

1. At initialization:

```js
const pkg = new MapBundle(source, {
  protocols: [
    {
      protocol: "mbtiles",
      extensions: [".mbtiles"],
      class: MBTilesAdapter,
    },
  ],
});
```

2. After initialization:

```js
pkg.addProtocols([
  {
    protocol: "mbtiles",
    extensions: [".mbtiles"],
    class: MBTilesAdapter,
  },
]);
```

Extension matching is case-insensitive and is used to pick the adapter for tile archive files.

### Required Adapter Interface

Each protocol adapter class should implement:

- `constructor(source)`
- `async getHeader()` returning at least:
  - `minZoom`
  - `maxZoom`
  - `minLon`, `minLat`, `maxLon`, `maxLat`
  - `tileType` (required number)
    - Must be a numeric tile type code.
    - Prefer PMTiles-compatible values where possible (for example: `1` = MVT, `2` = PNG, `3` = JPEG, `4` = WEBP, `5` = AVIF).
    - `1` is treated as vector MVT by this library.
    - Any non-`1` value is treated as non-vector in missing-tile fallback behavior.
- `async getZxy(z, x, y, signal)` returning either:
  - `undefined` / `null` when tile does not exist, or
  - an object with:
    - `data` (`ArrayBuffer` or `Uint8Array`-compatible)
    - optional `cacheControl`
    - optional `expires`

### Style URL Rewriting with config.json

When `config.json` is present and a style source uses `protocol://...` URLs, MapBundle rewrites URLs for registered protocols using:

- `config.options.paths[protocol]`
- `config.data[id][protocol]` for placeholder forms like `protocol://{dataset}`

This lets TileServer-GL style metadata work with multiple archive types once matching protocol adapters are registered.

### TileServer Folder Layouts

The loader looks for `config.json` at the archive root first, then
`config/config.json`, then a single nested `config.json` (for example,
`tileserver/config/config.json`). Multiple nested configs without either
preferred location are rejected as ambiguous. Config and declared style file
lookup is case-insensitive.

`options.paths.root` is relative to the config's folder; the other configured
paths are relative to that root. Both `.` and `..` segments are resolved. For
example, archive the TileServer folder's contents directly, without including
the `tileserver/` folder itself:

```text
config/config.json
data/RBT.mbtiles
fonts/...
styles/RBT-LIGHT/style.json
styles/RBT-LIGHT/sprite.json
styles/RBT-LIGHT/sprite.png
```

The corresponding `config/config.json` can contain:

```json
{
  "options": {
    "paths": {
      "root": "",
      "styles": "../styles",
      "fonts": "../fonts",
      "mbtiles": "../data"
    }
  },
  "data": {
    "RBT": { "mbtiles": "RBT.mbtiles" }
  },
  "styles": {
    "RBT-LIGHT": { "style": "RBT-LIGHT/style.json" }
  }
}
```

Declared styles and `mbtiles://{RBT}` resolve to the files above.
`{styleJsonFolder}/sprite` resolves beside the loaded style. An MBTiles
adapter must still be registered; only PMTiles support is built in. The data
files must be included at the locations declared by the config.

Including a `tileserver/` wrapper folder is also supported; the same config
paths resolve relative to `tileserver/config/` instead.

## Debug Logging

Enable `debug:true` in `Protocol` for tile fetch + instance events. Coverage ascent & subdivision messages use `[mapbundle coverage]` and `[mapbundle subdivide]` prefixes.

## Demo

The `example/` directory demonstrates local file selection, remote/relative URL input, style selector dropdown for switching between available styles, and auto-load of a demo archive.

## Sample Data

There is a small example file in the example folder.

## Acknowledgement

Inspired by concepts from PMTiles protocol (Protomaps LLC).

## Support

If this project helps you, consider supporting: [https://buymeacoffee.com/spatialillusion](https://buymeacoffee.com/spatialillusion)
