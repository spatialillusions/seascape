const EXTERNAL_URL_PATTERN = /^[a-z][a-z0-9+.-]*:\/\//i;

const normalizePathPart = (pathPart) => {
  if (typeof pathPart !== "string") return "";
  const segments = [];
  for (const segment of pathPart.replace(/\\/g, "/").split("/")) {
    if (!segment || segment === ".") continue;
    if (
      segment === ".." &&
      segments.length &&
      segments[segments.length - 1] !== ".."
    ) {
      segments.pop();
    } else {
      segments.push(segment);
    }
  }
  return segments.join("/");
};

export const joinBundlePath = (...parts) => {
  const normalizedParts = parts
    .map((part) => normalizePathPart(part))
    .filter(Boolean);
  return normalizePathPart(normalizedParts.join("/"));
};

export const toMapbundleUrl = (sourceKey, bundlePath) => {
  const normalizedPath = normalizePathPart(bundlePath);
  return `mapbundle://${sourceKey}/${normalizedPath}`;
};

export const getParentFolder = (filePath) => {
  const normalizedPath = normalizePathPart(filePath);
  const splitAt = normalizedPath.lastIndexOf("/");
  if (splitAt === -1) return "";
  return normalizedPath.slice(0, splitAt);
};

export const resolveBundleAssetPath = (
  resourcePath,
  { configuredPath, styleFolder, preferStyleFolderForRelative = false } = {},
) => {
  if (!resourcePath || typeof resourcePath !== "string") {
    return undefined;
  }

  if (
    resourcePath.startsWith("mapbundle://") ||
    resourcePath.startsWith("data:") ||
    EXTERNAL_URL_PATTERN.test(resourcePath)
  ) {
    return undefined;
  }

  const normalizedConfiguredPath = normalizePathPart(configuredPath);
  const normalizedStyleFolder = normalizePathPart(styleFolder);

  let resolvedPath = resourcePath
    .replace(/\{styleJsonFolder\}/g, normalizedStyleFolder)
    .replace(/\\/g, "/");
  const hadLeadingSlash = resolvedPath.startsWith("/");
  resolvedPath = normalizePathPart(resolvedPath);
  if (!resolvedPath) {
    return undefined;
  }

  if (hadLeadingSlash) {
    return resolvedPath;
  }

  if (
    resourcePath.indexOf("{styleJsonFolder}") !== -1 &&
    normalizedStyleFolder
  ) {
    return resolvedPath;
  }

  if (normalizedConfiguredPath) {
    if (
      resolvedPath === normalizedConfiguredPath ||
      resolvedPath.startsWith(`${normalizedConfiguredPath}/`)
    ) {
      return resolvedPath;
    }
    return joinBundlePath(normalizedConfiguredPath, resolvedPath);
  }

  if (preferStyleFolderForRelative && normalizedStyleFolder) {
    if (
      resolvedPath === normalizedStyleFolder ||
      resolvedPath.startsWith(`${normalizedStyleFolder}/`)
    ) {
      return resolvedPath;
    }
    return joinBundlePath(normalizedStyleFolder, resolvedPath);
  }

  return resolvedPath;
};

export const collectStyleFiles = (filelist, config, styleFolder) => {
  const normalizedStyleFolder = normalizePathPart(styleFolder || "styles");
  const stylePrefix = normalizedStyleFolder ? `${normalizedStyleFolder}/` : "";
  const styleFiles = [];

  if (config && config.styles && typeof config.styles === "object") {
    for (const styleId in config.styles) {
      const entry = config.styles[styleId];
      if (!entry || typeof entry.style !== "string") {
        continue;
      }

      const declaredStyle = normalizePathPart(entry.style);
      if (!declaredStyle) {
        continue;
      }

      const candidates =
        normalizedStyleFolder &&
        declaredStyle !== normalizedStyleFolder &&
        !declaredStyle.startsWith(`${normalizedStyleFolder}/`)
          ? [
              joinBundlePath(normalizedStyleFolder, declaredStyle),
              declaredStyle,
            ]
          : [declaredStyle];

      const resolvedStyleFile = candidates
        .map((candidate) => resolveFileFromFilelist(filelist, candidate))
        .find(Boolean);
      if (!resolvedStyleFile) {
        console.warn(
          `[mapbundle style] style file for config.styles.${styleId} not found in package`,
        );
        continue;
      }

      if (!styleFiles.includes(resolvedStyleFile)) {
        styleFiles.push(resolvedStyleFile);
      }
    }

    if (styleFiles.length) {
      return styleFiles;
    }
  }

  for (const file in filelist) {
    const normalizedFile = normalizePathPart(file);
    if (!normalizedFile.endsWith(".json")) {
      continue;
    }
    if (stylePrefix && !normalizedFile.startsWith(stylePrefix)) {
      continue;
    }

    const fileName = normalizedFile.slice(normalizedFile.lastIndexOf("/") + 1);
    if (fileName === "sprite.json" || /^sprite@\dx\.json$/.test(fileName)) {
      continue;
    }

    styleFiles.push(normalizedFile);
  }

  return styleFiles;
};

export const resolveFileFromFilelist = (filelist, filePath) => {
  const normalizedPath = normalizePathPart(filePath);
  if (!normalizedPath) {
    return undefined;
  }

  if (filelist[normalizedPath]) {
    return normalizedPath;
  }

  const target = normalizedPath.toLowerCase();
  for (const candidate in filelist) {
    if (candidate.toLowerCase() === target) {
      return candidate;
    }
  }

  return undefined;
};

export const findConfigFile = (filelist) => {
  const preferred =
    resolveFileFromFilelist(filelist, "config.json") ||
    resolveFileFromFilelist(filelist, "config/config.json");
  if (preferred) return preferred;

  const candidates = Object.keys(filelist).filter((file) =>
    /(^|\/)config\.json$/i.test(file.replace(/\\/g, "/")),
  );
  if (candidates.length > 1) {
    throw new Error(
      `Multiple nested config.json files found in MapBundle: ${candidates.join(", ")}`,
    );
  }
  return candidates[0];
};

export const resolveConfigPaths = (config, configFile) => {
  const paths = (config.options && config.options.paths) || {};
  const root = joinBundlePath(getParentFolder(configFile), paths.root);
  const resolvedPaths = Object.assign({}, paths, { root });
  for (const [key, value] of Object.entries(paths)) {
    if (key !== "root" && typeof value === "string") {
      resolvedPaths[key] = joinBundlePath(root, value);
    }
  }
  if (resolvedPaths.styles === undefined) {
    resolvedPaths.styles = joinBundlePath(root, "styles");
  }
  return Object.assign({}, config, {
    options: Object.assign({}, config.options, { paths: resolvedPaths }),
  });
};
