/* global globalThis */

/**
 * Wraps a fetch call with a timeout
 */
async function fetchWithTimeout(url, options, timeoutMs = 10000) {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const fetchOptions = Object.assign({}, options, {
      signal: options && options.signal ? options.signal : controller.signal,
    });
    const response = await fetch(url, fetchOptions);
    clearTimeout(timeoutId);
    return response;
  } catch (error) {
    clearTimeout(timeoutId);
    if (error.name === "AbortError") {
      throw new Error(`Request timeout after ${timeoutMs}ms`);
    }
    throw error;
  }
}

/**
 * Interface for retrieving an archive from remote or local storage.
 */
export class Source {
  async getBytes() {
    throw new Error("Not implemented");
  }

  getKey() {
    throw new Error("Not implemented");
  }
}

/**
 * Use the Browser's File API, which is different from the NodeJS file API.
 * see https://developer.mozilla.org/en-US/docs/Web/API/File_API
 */
export class FileSource extends Source {
  constructor(file, options) {
    super();
    this.file = file;
    if (options && options.coverageCheck) {
      this.coverageCheck = options.coverageCheck;
    }
    this.fileOffset = options && options.fileOffset ? options.fileOffset : 0;
    this.key = options && options.key ? options.key : undefined;
    //console.log("Mapbundle FileSource initialized", this.file, this.fileOffset);
  }

  clone(fileOffset, key) {
    //console.log("Cloning FileSource with offset", fileOffset);
    return new FileSource(this.file, {
      coverageCheck: this.coverageCheck,
      fileOffset: fileOffset,
      key: key,
    });
  }

  getKey() {
    if (this.key) return this.key;
    return this.file.name;
  }

  async getSize() {
    return this.file.size;
  }

  // eslint-disable-next-line no-unused-vars
  async getBytes(offset, length, passedSignal, etag) {
    const blob = this.file.slice(
      this.fileOffset + offset,
      this.fileOffset + offset + length,
    );

    // Add timeout protection for arrayBuffer (10 seconds)
    const timeoutMs = 10000;
    const timeoutPromise = new Promise((_, reject) => {
      setTimeout(
        () => reject(new Error("File read timeout after " + timeoutMs + "ms")),
        timeoutMs,
      );
    });

    try {
      const a = await Promise.race([blob.arrayBuffer(), timeoutPromise]);
      return { data: a };
    } catch (error) {
      throw new Error("Failed to read file: " + error.message);
    }
  }
}

/**
 * Uses the browser Fetch API to make tile requests via HTTP.
 *
 * This method does not send conditional request headers If-Match because of CORS.
 * Instead, it detects ETag mismatches via the response ETag or the 416 response code.
 *
 * This also works around browser and storage-specific edge cases.
 */
export class FetchSource extends Source {
  constructor(url, options, customHeaders = new Headers()) {
    super();
    this.url = url;
    this.customHeaders = customHeaders;
    this.mustReload = false;
    // Safe global detection for legacy environments without globalThis
    const g =
      typeof globalThis !== "undefined"
        ? globalThis
        : typeof window !== "undefined"
          ? window
          : typeof self !== "undefined"
            ? self
            : {};
    let userAgent = "";
    if (g && typeof g.navigator !== "undefined") {
      userAgent = g.navigator.userAgent || "";
    }
    const isWindows = userAgent.indexOf("Windows") > -1;
    const isChromiumBased = /Chrome|Chromium|Edg|OPR|Brave/.test(userAgent);
    this.chromeWindowsNoCache = false;
    if (isWindows && isChromiumBased) {
      this.chromeWindowsNoCache = true;
    }
    if (options && options.coverageCheck) {
      this.coverageCheck = options.coverageCheck;
    }
    this.fileOffset = options && options.fileOffset ? options.fileOffset : 0;
  }

  clone(fileOffset, key) {
    return new FetchSource(this.url, {
      coverageCheck: this.coverageCheck,
      fileOffset: fileOffset,
      key: key,
    });
  }

  getKey() {
    if (this.key) return this.key;
    return this.url;
  }

  // eslint-disable-next-line no-unused-vars
  async getSize(passedSignal, etag) {
    if (this.size) return this.size;

    let controller;
    let signal;
    if (passedSignal) {
      signal = passedSignal;
    } else {
      controller = new AbortController();
      signal = controller.signal;
    }

    const requestHeaders = new Headers(this.customHeaders);
    requestHeaders.set("range", `bytes=${0}-${4}`);

    let cache;
    if (this.mustReload) {
      cache = "reload";
    } else if (this.chromeWindowsNoCache) {
      cache = "no-store";
    }

    const resp = await fetchWithTimeout(this.url, {
      signal: signal,
      cache: cache,
      headers: requestHeaders,
    });

    //Making sure that the server supports content-range and getting the file size
    const contentRange = resp.headers.get("Content-Range");
    if (resp.status === 206 && contentRange) {
      const fileSize = contentRange.split("/")[1];
      if (fileSize) {
        this.size = fileSize;
        return fileSize;
      }
    }
    if (resp.status === 206 && !contentRange) {
      // We didn't get a content-range response, getting head instead
      // Getting head is much slower but works. We need to get the size
      // of the file in some way since zip files has the catalog
      // directory at the end.
      const response = await fetchWithTimeout(this.url, {
        method: "HEAD",
      });
      if (response.ok) {
        const fileSize = response.headers.get("Content-Length");
        if (fileSize) {
          this.size = fileSize;
          return fileSize;
        }
      }
      throw new Error("Failed to get file size from server");
    }

    if (resp.status === 200 && !contentRange) {
      if (controller) controller.abort();
      throw new Error(
        "Server returned no content-length header or content-length exceeding request. Check that your storage backend supports HTTP Byte Serving.",
      );
    }

    throw new Error(`Unexpected response status: ${resp.status}`);
  }

  setHeaders(customHeaders) {
    this.customHeaders = customHeaders;
  }

  async getBytes(offset, length, passedSignal, etag) {
    let controller;
    let signal;
    if (passedSignal) {
      signal = passedSignal;
    } else {
      controller = new AbortController();
      signal = controller.signal;
    }

    const requestHeaders = new Headers(this.customHeaders);
    requestHeaders.set(
      "range",
      `bytes=${this.fileOffset + offset}-${
        this.fileOffset + offset + length - 1
      }`,
    );

    let cache;
    if (this.mustReload) {
      cache = "reload";
    } else if (this.chromeWindowsNoCache) {
      cache = "no-store";
    }

    let resp = await fetchWithTimeout(this.url, {
      signal: signal,
      cache: cache,
      headers: requestHeaders,
    });

    if (offset === 0 && resp.status === 416) {
      const contentRange = resp.headers.get("Content-Range");
      if (!contentRange || !contentRange.startsWith("bytes */")) {
        throw new Error("Missing content-length on 416 response");
      }
      const actualLength = +contentRange.substr(8);
      resp = await fetchWithTimeout(this.url, {
        signal: signal,
        cache: "reload",
        headers: { range: `bytes=0-${actualLength - 1}` },
      });
    }

    let newEtag = resp.headers.get("Etag");
    if (newEtag && newEtag.startsWith("W/")) {
      newEtag = null;
    }

    if (resp.status === 416 || (etag && newEtag && newEtag !== etag)) {
      this.mustReload = true;
      throw new Error(
        `Server returned non-matching ETag ${etag} after one retry. Check browser extensions and servers for issues that may affect correct ETag headers.`,
      );
    }

    if (resp.status >= 300) {
      throw new Error(`Bad response code: ${resp.status}`);
    }

    const contentLength = resp.headers.get("Content-Length");
    if (resp.status === 200 && (!contentLength || +contentLength > length)) {
      if (controller) controller.abort();
      throw new Error(
        "Server returned no content-length header or content-length exceeding request. Check that your storage backend supports HTTP Byte Serving.",
      );
    }
    const a = await resp.arrayBuffer();
    return {
      data: a,
      etag: newEtag || undefined,
      cacheControl: resp.headers.get("Cache-Control") || undefined,
      expires: resp.headers.get("Expires") || undefined,
    };
  }
}

/**
 * Use Node's filesystem API to read bytes directly from local files.
 */
export class NodeSource extends Source {
  constructor(filePath, options) {
    super();
    if (typeof filePath !== "string") {
      throw new TypeError("NodeSource requires a file path string");
    }
    this.filePath = filePath;
    if (options && options.coverageCheck) {
      this.coverageCheck = options.coverageCheck;
    }
    this.key = options && options.key ? options.key : filePath;
    this.fileOffset = options && options.fileOffset ? options.fileOffset : 0;
    this.fs = options && options.fs ? options.fs : null;
    this.fileHandle = null;
    this.size = undefined;
  }

  clone(fileOffset, key) {
    return new NodeSource(this.filePath, {
      coverageCheck: this.coverageCheck,
      fileOffset: fileOffset,
      key: key,
      fs: this.fs,
    });
  }

  getKey() {
    return this.key;
  }

  getFsModule() {
    if (this.fs) {
      return this.fs;
    }
    throw new Error(
      'NodeSource requires options.fs (use: import * as fs from "node:fs/promises")',
    );
  }

  async getFileHandle() {
    if (this.fileHandle) {
      return this.fileHandle;
    }
    const fs = this.getFsModule();
    this.fileHandle = await fs.open(this.filePath, "r");
    return this.fileHandle;
  }

  async close() {
    if (this.fileHandle) {
      await this.fileHandle.close();
      this.fileHandle = null;
    }
  }

  async getSize() {
    if (typeof this.size === "number") {
      return this.size;
    }
    const fileHandle = await this.getFileHandle();
    const stat = await fileHandle.stat();
    this.size = stat.size;
    return this.size;
  }

  // eslint-disable-next-line no-unused-vars
  async getBytes(offset, length, passedSignal, etag) {
    if (!Number.isInteger(offset) || offset < 0) {
      throw new RangeError("offset must be a non-negative integer");
    }
    if (!Number.isInteger(length) || length < 0) {
      throw new RangeError("length must be a non-negative integer");
    }
    if (passedSignal && passedSignal.aborted) {
      throw new Error("The operation was aborted");
    }

    const fileHandle = await this.getFileHandle();
    const buffer = new Uint8Array(length);
    const readResult = await fileHandle.read(
      buffer,
      0,
      length,
      this.fileOffset + offset,
    );
    const view = buffer.subarray(0, readResult.bytesRead);
    return {
      data: view.buffer.slice(
        view.byteOffset,
        view.byteOffset + view.byteLength,
      ),
    };
  }
}
