import { PMTiles } from "pmtiles";
import { FetchSource } from "./source.js";
import getJsonFromZip from "./zip/get-json-from-file.js";
import SharedPromiseCache from "./shared-promise-cache.js";
import {
  collectStyleFiles,
  findConfigFile,
  getParentFolder,
  joinBundlePath,
  resolveBundleAssetPath,
  resolveConfigPaths,
  resolveFileFromFilelist,
  toMapbundleUrl,
} from "./tileserver-config-utils.js";

class EtagMismatch extends Error {
  constructor(message) {
    super(message);
    this.name = "EtagMismatch";
  }
}

const protocols = [
  { protocol: "pmtiles", extensions: [".pmtiles"], class: PMTiles },
];

export class MapBundle {
  constructor(source, options) {
    // Default coverageCheck enabled; disable with coverageCheck:false
    this.coverageCheck = 1;
    if (options && options.coverageCheck === false) this.coverageCheck = 0;
    // Max dz guard (skip subdivision beyond this): default 8
    this.maxDz =
      options && typeof options.maxDz === "number" ? options.maxDz : 8;
    if (typeof source === "string") {
      const opts = this.coverageCheck
        ? { coverageCheck: this.coverageCheck }
        : undefined;
      this.source = new FetchSource(source, opts);
    } else {
      this.source = source;
      // Propagate default coverageCheck to existing Source instances if undefined
      if (this.source && this.source.coverageCheck === undefined) {
        this.source.coverageCheck = this.coverageCheck;
      }
    }

    this.cache =
      options && options.cache ? options.cache : new SharedPromiseCache();
    this.protocols = {};
    this.tilesInstances = {};
    this.sources = {};

    this.addProtocols(protocols);
    if (options && Array.isArray(options.protocols)) {
      this.addProtocols(options.protocols);
    }
  }

  // Add supported protocols for MapBundle sources (e.g. pmtiles://)
  addProtocols(protocolArray) {
    for (const {
      protocol,
      extensions,
      class: ProtocolClass,
    } of protocolArray) {
      const protocolKey = String(protocol).toLowerCase();
      this.protocols[protocolKey] = { extensions, class: ProtocolClass };
    }
  }

  // Get a file's data from the MapBundle package
  async getFile(file, signal) {
    try {
      const resource = await this.getResource(file, signal);
      return resource.data;
    } catch (e) {
      if (e instanceof EtagMismatch) {
        this.cache.invalidate(this.source);
        const resource = await this.getResource(file, signal);
        return resource.data;
      }
    }
  }

  async getFileAsJson(file, signal) {
    try {
      const data = await this.getFile(file, signal);
      const decoder = new TextDecoder("utf-8");
      return JSON.parse(decoder.decode(data));
    } catch (e) {
      console.warn(`Failed to get JSON from file ${file}:`, e);
      throw e;
    }
  }

  async getFilelist() {
    const filelist = await this.cache.getFilelist(this.source);
    return filelist;
  }

  async getTilesInstance(file) {
    const resolveTilesProtocol = (resolvedTilesFile) => {
      const normalizedFile = String(resolvedTilesFile).toLowerCase();
      for (const protocol in this.protocols) {
        const protocolInfo = this.protocols[protocol];
        if (!protocolInfo || !Array.isArray(protocolInfo.extensions)) {
          continue;
        }
        const matchesExtension = protocolInfo.extensions.some((extension) =>
          normalizedFile.endsWith(String(extension).toLowerCase()),
        );
        if (matchesExtension) {
          return protocolInfo;
        }
      }
      return undefined;
    };

    const fileList = await this.getFilelist();
    const resolvedFile = resolveFileFromFilelist(fileList, file);
    if (!resolvedFile) {
      throw new Error(`Tiles file ${file} not found in MapBundle package`);
    }

    const tilesProtocol = resolveTilesProtocol(resolvedFile);
    if (!tilesProtocol || typeof tilesProtocol.class !== "function") {
      const supportedExtensions = Object.values(this.protocols)
        .flatMap((protocolInfo) =>
          Array.isArray(protocolInfo.extensions) ? protocolInfo.extensions : [],
        )
        .join(", ");
      throw new Error(
        `No tiles protocol registered for file ${resolvedFile}. Supported extensions: ${supportedExtensions || "none"}`,
      );
    }

    if (!this.tilesInstances[resolvedFile]) {
      const fileOffset = fileList[resolvedFile].absoluteOffset;
      const sourceKey = `${this.source.getKey()}/${resolvedFile}`;
      const source = this.source.clone(fileOffset, sourceKey);
      this.tilesInstances[resolvedFile] = new tilesProtocol.class(source);
    }
    return this.tilesInstances[resolvedFile];
  }

  async getResourceAttempt(file, signal) {
    const filelist = await this.cache.getFilelist(this.source);
    if (file.indexOf(",") !== -1) {
      // Support for multiple files separated by comma (e.g. tilejson + data)
      const files = file.split("/");
      for (const f in files) {
        files[f] = files[f].split(",")[0];
      }
      file = files.join("/");
    }
    const resolvedFile = resolveFileFromFilelist(filelist, file);
    if (!resolvedFile) {
      console.error(`File ${file} not found in MapBundle package`);
      return undefined;
    }

    const resource = await this.cache.getResource(
      this.source,
      resolvedFile,
      filelist,
      signal,
    );
    return {
      data: resource.data,
      cacheControl: resource.cacheControl,
      expires: resource.expires,
    };
  }

  async getResource(file, signal) {
    try {
      return await this.getResourceAttempt(file, signal);
    } catch (e) {
      if (e instanceof EtagMismatch) {
        this.cache.invalidate(this.source);
        return await this.getResourceAttempt(file, signal);
      }
      throw e;
    }
  }

  getSource() {
    return this.source;
  }

  // This allows us to pass a mapbundle resource to any custom protocol handler (e.g. maplibre-gl-js-protocol)
  // without that handler needing to know about the MapBundle class or its caching logic
  async getSourceInstance(file) {
    const fileList = await this.getFilelist();
    const resolvedFile = resolveFileFromFilelist(fileList, file);
    if (!resolvedFile) {
      throw new Error(`File ${file} not found in MapBundle package`);
    }

    if (!this.sources[resolvedFile]) {
      const fileOffset = fileList[resolvedFile].absoluteOffset;
      const sourceKey = `${this.source.getKey()}/${resolvedFile}`;
      this.sources[resolvedFile] = this.source.clone(fileOffset, sourceKey);
    }
    return this.sources[resolvedFile];
  }

  async getStylesAttempt() {
    let config = {};
    //console.log("Loading styles from MapBundle");
    const filelist = await this.cache.getFilelist(this.source);
    //console.log("Got filelist:", filelist);
    const sourceKey = this.source.getKey();

    let styleFolder = "styles";

    const configFile = findConfigFile(filelist);
    if (configFile) {
      // The MapBundle has a config.json file, which might be a tileserver-gl config file.
      config = resolveConfigPaths(
        await this.getFileAsJson(configFile),
        configFile,
      );
      styleFolder =
        config.options && config.options.paths && config.options.paths.styles
          ? config.options.paths.styles
          : "styles";
    }

    const styleFiles = collectStyleFiles(filelist, config, styleFolder);

    const styles = [];
    for (const file of styleFiles) {
      try {
        //console.log("Loading style file:", file);
        const style = await getJsonFromZip(file, filelist, this.source);
        //console.log("Loaded style:", style);
        const styleFileFolder = getParentFolder(file);
        const glyphsPath =
          config.options && config.options.paths
            ? config.options.paths.fonts
            : undefined;
        const spritesPath =
          config.options && config.options.paths
            ? config.options.paths.sprites
            : undefined;
        // Update style URLs to use mapbundle:// protocol
        if (style.sources && typeof style.sources === "object") {
          for (const source in style.sources) {
            const sourceDefinition = style.sources[source];
            if (!sourceDefinition || typeof sourceDefinition !== "object") {
              continue;
            }

            // Update source URLs
            if (
              sourceDefinition.url &&
              typeof sourceDefinition.url === "string" &&
              sourceDefinition.url.startsWith("/")
            ) {
              sourceDefinition.url = toMapbundleUrl(
                sourceKey,
                sourceDefinition.url,
              );
            }

            // Handle protocol:// URLs in style sources, replacing them with mapbundle:// URLs
            if (
              sourceDefinition.url &&
              typeof sourceDefinition.url === "string"
            ) {
              const protocolMatch = sourceDefinition.url.match(
                /^([a-z][a-z0-9+.-]*):\/\/(.+)$/i,
              );
              const archiveProtocol =
                protocolMatch && protocolMatch[1]
                  ? protocolMatch[1].toLowerCase()
                  : undefined;
              if (
                protocolMatch &&
                archiveProtocol &&
                this.protocols[archiveProtocol] &&
                config.options &&
                config.options.paths &&
                config.options.paths[archiveProtocol]
              ) {
                const archivePath = config.options.paths[archiveProtocol];
                let archiveFile = protocolMatch[2];
                const archiveIdMatch = archiveFile.match(/^\{([^}]+)\}$/);

                // Support TileServer-GL style placeholders like protocol://{dataset}
                // by looking up config.data[id][protocol].
                if (archiveIdMatch) {
                  const archiveId = archiveIdMatch[1];
                  if (
                    config.data &&
                    config.data[archiveId] &&
                    config.data[archiveId][archiveProtocol]
                  ) {
                    archiveFile = config.data[archiveId][archiveProtocol];
                  } else {
                    console.warn(
                      `[mapbundle style] missing ${archiveProtocol} mapping for source id ${archiveId} in config.data`,
                    );
                  }
                }

                const configuredArchiveFile = joinBundlePath(
                  archivePath,
                  archiveFile,
                );
                const resolvedArchiveFile =
                  resolveFileFromFilelist(filelist, configuredArchiveFile) ||
                  configuredArchiveFile;

                sourceDefinition.url = toMapbundleUrl(
                  sourceKey,
                  joinBundlePath(resolvedArchiveFile, "tilejson.json"),
                );
                /*
                console.log(
                  `Updated source URL:`,
                  sourceDefinition.url,
                );
                */
              }
            }

            // If it is a geojson source with 'data' property, update that too
            if (
              sourceDefinition.data &&
              typeof sourceDefinition.data === "string"
            ) {
              const geojsonPath = resolveBundleAssetPath(
                sourceDefinition.data,
                {
                  styleFolder: styleFileFolder,
                  preferStyleFolderForRelative: true,
                },
              );
              if (geojsonPath) {
                sourceDefinition.data = toMapbundleUrl(sourceKey, geojsonPath);
              }
            }
          }
        }

        if (style.glyphs && typeof style.glyphs === "string") {
          const glyphsUrl = resolveBundleAssetPath(style.glyphs, {
            configuredPath: glyphsPath,
          });
          if (glyphsUrl) {
            style.glyphs = toMapbundleUrl(sourceKey, glyphsUrl);
            /*
              console.log(
                `[mapbundle style] updated glyphs URL: ${style.glyphs}`,
              );
              */
          }
        }
        if (style.sprite) {
          if (typeof style.sprite === "string") {
            const spriteUrl = resolveBundleAssetPath(style.sprite, {
              configuredPath: spritesPath,
              styleFolder: styleFileFolder,
              preferStyleFolderForRelative: true,
            });
            if (spriteUrl) {
              style.sprite = toMapbundleUrl(sourceKey, spriteUrl);
              /*
                console.log(
                  `[mapbundle style] updated sprite URL: ${style.sprite}`,
                );
                */
            }
          } else if (Array.isArray(style.sprite)) {
            style.sprite = style.sprite.map((sprite) => {
              if (sprite.url && typeof sprite.url === "string") {
                const spriteUrl = resolveBundleAssetPath(sprite.url, {
                  configuredPath: spritesPath,
                  styleFolder: styleFileFolder,
                  preferStyleFolderForRelative: true,
                });
                if (spriteUrl) {
                  const updatedSprite = Object.assign({}, sprite, {
                    url: toMapbundleUrl(sourceKey, spriteUrl),
                  });
                  /*
                    console.log(
                      `[mapbundle style] updated sprite URL: ${updatedSprite.url}`,
                    );
                    */
                  return updatedSprite;
                }
              }
              return sprite;
            });
          }
        }
        styles.push(style);
      } catch (e) {
        console.warn(`[mapbundle style] failed to load style file ${file}:`, e);
      }
    }
    return styles;
  }

  async getStyles() {
    try {
      return await this.getStylesAttempt();
    } catch (e) {
      if (e instanceof EtagMismatch) {
        this.cache.invalidate(this.source);
        return await this.getStylesAttempt();
      }
      throw e;
    }
  }
}
