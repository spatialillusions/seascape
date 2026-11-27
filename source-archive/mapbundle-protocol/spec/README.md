# MapBundle Format Specification

MapBundle is a single-file archive format for tiled data, vector data, and resources needed to visualize the data. The contents of a MapBundle archive can be read directly from a web server without having to download the whole archive.

## Format Version

This document describes MapBundle format version 2.0.

## File Format

MapBundle files use the ZIP archive format with the following requirements:

- **File extension**: `.mapbundle`
- **Compression method**: STORE (no compression, compression level 0)
- **Rationale**: Uncompressed storage enables efficient random access and HTTP range requests

The use of standard ZIP format makes it easy to create and extract contents from a MapBundle file using common archiving tools.

## File Structure

### Required Folders

- **`styles/`** - REQUIRED by default. Contains one or more MapLibre GL JS style JSON files.
  - If a discovered `config.json` defines `options.paths.styles`, styles SHALL be read from that configured folder instead.

### Optional Configuration

- **`config.json`** - Optional TileServer-GL compatible configuration.
  - When present, the reader uses `config.styles`, `config.options.paths`, and `config.data` to discover style files and resolve locations for tiled data references, fonts, and sprites.
  - This allows a MapBundle to reuse the same resource layout conventions as TileServer-GL.

Configuration MAY also be stored in `config/config.json` or beneath a wrapper
folder such as `tileserver/config/config.json`. Readers prefer root-level
`config.json`, then `config/config.json`, then a single nested `config.json`.
Multiple nested configs without a preferred location are ambiguous and SHALL
be rejected. Config lookup and declared style lookup are case-insensitive.

`options.paths.root` is resolved relative to the config's folder (default: that
folder). Other configured paths are resolved relative to this root, normalizing
`.` and `..` segments. Thus `config/config.json` can use `root: ""` and
`styles: "../styles"`, `fonts: "../fonts"`, `mbtiles: "../data"` to access
sibling resource folders. `{styleJsonFolder}` refers to the loaded style's
actual folder inside the archive.

The archive SHOULD contain the TileServer folder's contents directly:
`config/`, `data/`, `fonts/`, and `styles/` at the archive root. A `tileserver/`
wrapper folder is optional and is also supported.

### Recommended Folders

- **`data/`** - Recommended for storing PMTiles archives containing vector or raster tile data, and GeoJSON files for vector data
- **`fonts/`** - Recommended for glyph/font resources in PBF format
- **`sprites/`** - Recommended for sprite images and JSON metadata

Additional folders may be created as needed for other resources.

## Data Sources

### Tiled Data

Tiled data SHOULD be stored in Protomaps PMTiles format within the `data/` folder or another appropriate location. Each PMTiles file can be referenced by MapLibre style JSON sources.

When `config.json` is present, source URLs using `pmtiles://...` and `mbtiles://...` can be resolved and rewritten using:

- `config.options.paths.pmtiles`
- `config.options.paths.mbtiles`
- `config.data[datasetId].pmtiles` and `config.data[datasetId].mbtiles`

### Vector Data

Vector data can be stored as GeoJSON files (e.g., `/data/boundaries.geojson`) within the `data/` folder or another appropriate location. GeoJSON files can be referenced from style sources using the standard MapLibre `type: "geojson"` source definition with a `data` property pointing to the file path.

## Style JSON Files

### Location and Naming

Style JSON files:

- SHALL be stored in `/styles/` by default
- SHALL be loaded from `config.options.paths.styles` when `config.json` is present and that path is defined
- SHOULD use descriptive filenames (e.g., `light.json`, `dark.json`, `satellite.json`)
- Multiple style files are supported in a single MapBundle archive

### Style Name Property

Each style JSON SHOULD include a `name` property for display purposes:

```json
{
  "name": "My Map Style",
  "version": 8,
  ...
}
```

### URLs in Style JSON

Without `config.json`, internal MapBundle resources SHOULD be referenced as absolute paths starting with `/`.

When a TileServer-GL compatible `config.json` is present, style URLs are rewritten using the corresponding config entries:

- `sources[*].url` with `pmtiles://...` or `mbtiles://...` is rewritten using `config.options.paths.pmtiles` or `config.options.paths.mbtiles`.
- `sources[*].url` placeholders such as `pmtiles://{protomaps}` are resolved through `config.data[protomaps].pmtiles` (same rule for `mbtiles`).
- `glyphs` is rewritten using `config.options.paths.fonts`.
- `sprite` (string or array form) is rewritten using `config.options.paths.sprites`.
- For `glyphs` and `sprite`, both absolute and relative local paths are supported.

External resources (for example `http://`, `https://`, and `data:` URLs) are not rewritten.

**Internal MapBundle Resources:**
```json
{
  "glyphs": "/fonts/{fontstack}/{range}.pbf",
  "sprite": "/sprites/v4/light",
  "sources": {
    "protomaps": {
      "type": "vector",
      "url": "/data/tiles.pmtiles"
    },
    "boundaries": {
      "type": "geojson",
      "data": "/data/boundaries.geojson"
    }
  }
}
```

The `mapbundle://` protocol scheme is added automatically by the MapBundle reader when resources are recognized as internal archive assets. This keeps TileServer-GL style metadata compatible while still producing MapBundle-resolved resource URLs at runtime.

**External Resources:**

URLs with explicit external schemes (such as `http://`, `https://`, or `data:`) are assumed to reference external resources and will not be modified by the MapBundle reader. This allows you to mix local MapBundle resources with external tile sources, fonts, or other resources hosted outside the MapBundle:

```json
{
  "sources": {
    "local-data": {
      "type": "vector",
      "url": "/data/tiles.pmtiles"
    },
    "external-tiles": {
      "type": "raster",
      "url": "https://example.com/tiles/{z}/{x}/{y}.png",
      "tileSize": 256
    }
  }
}
```

### TileServer-GL config.json Example

Example root-level `config.json`:

```json
{
  "options": {
    "paths": {
      "styles": "styles",
      "pmtiles": "data",
      "mbtiles": "data",
      "fonts": "fonts",
      "sprites": "sprites"
    }
  },
  "data": {
    "protomaps": {
      "pmtiles": "protomaps.pmtiles"
    }
  }
}
```

Example style entries:

```json
{
  "glyphs": "{fontstack}/{range}.pbf",
  "sprite": "rbt/sprite",
  "sources": {
    "protomaps": {
      "type": "vector",
      "url": "pmtiles://{protomaps}"
    }
  }
}
```

At load time, these are rewritten to `mapbundle://...` URLs using `config.options.paths` and `config.data`.

### TileServer-GL Portability

MapBundles MAY include a TileServer-GL compatible `config.json` at the archive root or in a nested configuration folder as described above.

When `config.json` is present, readers SHOULD use it as the primary source of truth for discovering style files and resolving resource paths inside the bundle. In practice this means:

- Discover style files from `config.styles[*].style` when available.
- Resolve source archives and placeholder IDs (for example `pmtiles://{dataset}`) through `config.options.paths` and `config.data`.
- Resolve glyph and sprite paths using the corresponding configured paths.

This compatibility makes it straightforward to move projects between a TileServer-GL folder structure and a `.mapbundle` archive with minimal or no style rewrites.

## Example Structure

A typical MapBundle archive structure:

```
my-map.mapbundle (ZIP archive with STORE compression)
├── styles/
│   ├── light.json
│   ├── dark.json
│   └── satellite.json
├── data/
│   ├── tiles.pmtiles
│   └── boundaries.geojson
├── fonts/
│   ├── Noto Sans Regular/
│   │   ├── 0-255.pbf
│   │   └── 256-511.pbf
│   └── Noto Sans Bold/
│       └── ...
└── sprites/
    ├── light.json
    ├── light.png
    ├── light@2x.json
    └── light@2x.png
```

## Creating MapBundle Files

To create a MapBundle file, use any ZIP utility with compression disabled:

```bash
# Using zip command (Unix/Linux/macOS)
zip -0 -r my-map.mapbundle styles/ data/ fonts/ sprites/

# Using 7-Zip (Windows/Unix/Linux/macOS) - Recommended for large files
7z a -tzip -mx0 my-map.mapbundle styles/ data/ fonts/ sprites/

# Using PowerShell (Windows) - Not recommended for large files
# Note: Compress-Archive does not support ZIP64 and will fail with files larger than 2GB
Compress-Archive -Path styles/,data/,fonts/,sprites/ -DestinationPath my-map.mapbundle -CompressionLevel NoCompression
```

**Note:** For MapBundle files larger than 2GB, use `zip` or `7-Zip` instead of PowerShell's `Compress-Archive`, as it does not support the ZIP64 extensions required for large archives.

## Compatibility

### MapLibre GL JS

MapBundle archives can be read locally or remotely from any HTTP server that supports range requests using the `maplibre-mapbundle-protocol` library. This enables efficient access to MapBundle contents without downloading the entire archive.

### Other Mapping Engines

Other mapping engines that support raster or vector tiles can support MapBundles if protocols for them are created, similar to the `maplibre-mapbundle-protocol`.

### Extracted Contents

The contents of a MapBundle can be easily extracted and used with standard tile servers such as MapLibre Martin, or tileserver-gl-js.
