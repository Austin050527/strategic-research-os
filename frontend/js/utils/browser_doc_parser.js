/* Native Browser Document Parser v5.6 — Zero-Bloat Word (.docx) + PDF (.pdf) + TXT/MD (UTF-8/GB18030) */
(function () {
  const SROS = (window.SROS = window.SROS || {});

  async function inflateRaw(u8, format) {
    if (typeof DecompressionStream === "undefined") {
      throw new Error("当前浏览器不支持原生 DecompressionStream，请升级 Chrome/Edge 或使用本地版");
    }
    const ds = new DecompressionStream(format || "deflate-raw");
    const writer = ds.writable.getWriter();
    writer.write(u8);
    writer.close();
    const out = await new Response(ds.readable).arrayBuffer();
    return new Uint8Array(out);
  }

  /* ---- 1. Pure Native Word (.docx) Parser (ZIP Central Directory + DecompressionStream + DOMParser) ---- */
  async function parseDocxBuffer(arrayBuffer) {
    const u8 = new Uint8Array(arrayBuffer);
    const dv = new DataView(arrayBuffer);

    // Find End of Central Directory (PK\x05\x06) scanning backwards from end
    let eocd = -1;
    const minOff = Math.max(0, u8.length - 65557);
    for (let i = u8.length - 22; i >= minOff; i--) {
      if (dv.getUint32(i, true) === 0x06054b50) {
        eocd = i;
        break;
      }
    }
    if (eocd < 0) throw new Error("该 .docx 文件不是有效的 Office Open XML 压缩包");

    const cdCount = dv.getUint16(eocd + 10, true);
    const cdOffset = dv.getUint32(eocd + 16, true);
    const dec = new TextDecoder("utf-8");

    const xmlParts = [];
    let ptr = cdOffset;
    for (let i = 0; i < cdCount && ptr + 46 <= u8.length; i++) {
      if (dv.getUint32(ptr, true) !== 0x02014b50) break;
      const method = dv.getUint16(ptr + 10, true);
      const compSize = dv.getUint32(ptr + 20, true);
      const nameLen = dv.getUint16(ptr + 28, true);
      const extraLen = dv.getUint16(ptr + 30, true);
      const commentLen = dv.getUint16(ptr + 32, true);
      const localOff = dv.getUint32(ptr + 42, true);
      const entryName = dec.decode(u8.subarray(ptr + 46, ptr + 46 + nameLen));
      ptr += 46 + nameLen + extraLen + commentLen;

      if (entryName === "word/document.xml" || entryName === "word/footnotes.xml") {
        if (dv.getUint32(localOff, true) !== 0x04034b50) continue;
        const lNameLen = dv.getUint16(localOff + 26, true);
        const lExtraLen = dv.getUint16(localOff + 28, true);
        const dataStart = localOff + 30 + lNameLen + lExtraLen;
        const rawSlice = u8.subarray(dataStart, dataStart + compSize);
        let plainBytes;
        if (method === 0) plainBytes = rawSlice;
        else if (method === 8) plainBytes = await inflateRaw(rawSlice, "deflate-raw");
        else continue;
        xmlParts.push({ name: entryName, xml: dec.decode(plainBytes) });
      }
    }

    if (!xmlParts.length) throw new Error("未在 Word 文档中找到 word/document.xml 正文内容");

    const paragraphs = [];
    const domParser = new DOMParser();
    for (const part of xmlParts) {
      const doc = domParser.parseFromString(part.xml, "application/xml");
      const pNodes = doc.getElementsByTagNameNS("*", "p");
      for (let i = 0; i < pNodes.length; i++) {
        const pEl = pNodes[i];
        const buf = [];
        const walk = (node) => {
          if (!node) return;
          const ln = node.localName || node.nodeName || "";
          if (ln === "t" && node.textContent) buf.push(node.textContent);
          else if (ln === "tab") buf.push("\t");
          else if (ln === "br" || ln === "cr") buf.push("\n");
          else if (node.childNodes) {
            for (let c = 0; c < node.childNodes.length; c++) walk(node.childNodes[c]);
          }
        };
        walk(pEl);
        const line = buf.join("").trim();
        if (line) paragraphs.push(line);
      }
    }
    return paragraphs.join("\n").trim();
  }

  /* ---- 2. Dual-Engine PDF Parser (Lazy pdf.js online + Pure-JS FlateDecode fallback offline) ---- */
  let _pdfjsPromise = null;
  function loadPdfJsOnline() {
    if (window.pdfjsLib) return Promise.resolve(window.pdfjsLib);
    if (_pdfjsPromise) return _pdfjsPromise;
    const sources = [
      {
        lib: "https://cdn.jsdelivr.net/npm/pdfjs-dist@3.11.174/build/pdf.min.js",
        worker: "https://cdn.jsdelivr.net/npm/pdfjs-dist@3.11.174/build/pdf.worker.min.js",
        cmaps: "https://cdn.jsdelivr.net/npm/pdfjs-dist@3.11.174/cmaps/",
      },
      {
        lib: "https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.min.js",
        worker: "https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.worker.min.js",
        cmaps: "https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/cmaps/",
      },
    ];
    _pdfjsPromise = (async () => {
      for (const src of sources) {
        try {
          await new Promise((resolve, reject) => {
            const sc = document.createElement("script");
            sc.src = src.lib;
            sc.async = true;
            const timer = setTimeout(() => reject(new Error("pdf.js timeout")), 8000);
            sc.onload = () => { clearTimeout(timer); resolve(); };
            sc.onerror = () => { clearTimeout(timer); reject(new Error("pdf.js load error")); };
            document.head.appendChild(sc);
          });
          if (window.pdfjsLib) {
            window.pdfjsLib.GlobalWorkerOptions.workerSrc = src.worker;
            window.pdfjsLib.__srosCmaps = src.cmaps;
            return window.pdfjsLib;
          }
        } catch (_) { /* try next CDN */ }
      }
      _pdfjsPromise = null;
      return null;
    })();
    return _pdfjsPromise;
  }

  function decodePdfLiteralString(raw) {
    return raw
      .replace(/\\n/g, "\n").replace(/\\r/g, "\r").replace(/\\t/g, "\t")
      .replace(/\\\(/g, "(").replace(/\\\)/g, ")").replace(/\\\\/g, "\\")
      .replace(/\\([0-7]{1,3})/g, (_, oct) => String.fromCharCode(parseInt(oct, 8)));
  }

  function decodePdfHexString(hex) {
    const clean = hex.replace(/\s+/g, "");
    if (clean.length < 2) return "";
    const bytes = new Uint8Array(Math.floor(clean.length / 2));
    for (let i = 0; i < bytes.length; i++) bytes[i] = parseInt(clean.slice(i * 2, i * 2 + 2), 16);
    if (bytes.length >= 2 && bytes[0] === 0xfe && bytes[1] === 0xff) {
      let s = "";
      for (let i = 2; i + 1 < bytes.length; i += 2) s += String.fromCharCode((bytes[i] << 8) | bytes[i + 1]);
      return s;
    }
    if (bytes.length % 2 === 0 && bytes.some((b, idx) => idx % 2 === 0 && b >= 0x4e && b <= 0x9f)) {
      let s = "";
      for (let i = 0; i + 1 < bytes.length; i += 2) {
        const cp = (bytes[i] << 8) | bytes[i + 1];
        if (cp >= 32) s += String.fromCharCode(cp);
      }
      return s;
    }
    try { return new TextDecoder("utf-8", { fatal: false }).decode(bytes); } catch (_) { return ""; }
  }

  async function parsePdfFallbackOffline(arrayBuffer) {
    const u8 = new Uint8Array(arrayBuffer);
    const latin = new TextDecoder("latin1").decode(u8);
    const chunks = [];
    const streamRe = /stream\r?\n([\s\S]*?)\r?\nendstream/g;
    let m;
    let count = 0;
    while ((m = streamRe.exec(latin)) !== null && count < 120) {
      count++;
      const startIdx = m.index + m[0].indexOf("\n") + 1;
      const bodyLen = m[1].length;
      const rawBytes = u8.subarray(startIdx, startIdx + bodyLen);
      let decoded = m[1];
      // Attempt zlib inflate if FlateDecode stream
      if (rawBytes.length >= 2 && (rawBytes[0] === 0x78 || rawBytes[0] === 0x58)) {
        try {
          const inf = await inflateRaw(rawBytes, "deflate");
          decoded = new TextDecoder("latin1").decode(inf);
        } catch (_) { /* keep raw */ }
      }
      // Extract BT...ET text operators
      const btRe = /BT([\s\S]*?)ET/g;
      let bm;
      while ((bm = btRe.exec(decoded)) !== null) {
        const block = bm[1];
        const parts = [];
        const opRe = /\(([^()\\]*(?:\\.[^()\\]*)*)\)\s*Tj|\[([\s\S]*?)\]\s*TJ|<([0-9A-Fa-f\s]+)>\s*Tj/g;
        let om;
        while ((om = opRe.exec(block)) !== null) {
          if (om[1]) parts.push(decodePdfLiteralString(om[1]));
          else if (om[2]) {
            const inner = om[2];
            const iRe = /\(([^()\\]*(?:\\.[^()\\]*)*)\)|<([0-9A-Fa-f\s]+)>/g;
            let im;
            while ((im = iRe.exec(inner)) !== null) {
              if (im[1]) parts.push(decodePdfLiteralString(im[1]));
              else if (im[2]) parts.push(decodePdfHexString(im[2]));
            }
          } else if (om[3]) parts.push(decodePdfHexString(om[3]));
        }
        const joined = parts.join("").replace(/[\x00-\x08\x0b\x0c\x0e-\x1f]/g, " ").trim();
        if (joined.length >= 3) chunks.push(joined);
      }
    }
    return chunks.join("\n").trim();
  }

  async function parsePdfBuffer(arrayBuffer) {
    // 1. Try full pdf.js (best CJK CMap & multi-column support when online)
    if (navigator.onLine !== false) {
      const pdfjs = await loadPdfJsOnline();
      if (pdfjs) {
        try {
          const loadingTask = pdfjs.getDocument({
            data: new Uint8Array(arrayBuffer.slice(0)),
            cMapUrl: pdfjs.__srosCmaps,
            cMapPacked: true,
          });
          const pdf = await loadingTask.promise;
          const maxPages = Math.min(pdf.numPages || 1, 50);
          const pages = [];
          for (let p = 1; p <= maxPages; p++) {
            const page = await pdf.getPage(p);
            const tc = await page.getTextContent();
            const line = (tc.items || []).map((it) => it.str || "").join(" ").replace(/\s+/g, " ").trim();
            if (line) pages.push(line);
          }
          const full = pages.join("\n\n").trim();
          if (full.length >= 10) {
            return { text: full, page_count: pdf.numPages || maxPages, engine: "pdfjs" };
          }
        } catch (_) { /* fall through to offline stream parser */ }
      }
    }
    // 2. Offline zero-dependency PDF FlateDecode text extractor
    const fallbackText = await parsePdfFallbackOffline(arrayBuffer);
    return { text: fallbackText, page_count: 0, engine: "native_offline_pdf" };
  }

  /* ---- 3. TXT / Markdown / JSON / CSV Parser with UTF-8 -> GB18030 Auto-Fallback ---- */
  function parseTextBuffer(arrayBuffer) {
    const u8 = new Uint8Array(arrayBuffer);
    let txt = new TextDecoder("utf-8", { fatal: false }).decode(u8);
    const badChars = (txt.match(/\uFFFD/g) || []).length;
    if (badChars >= 2) {
      try {
        const gb = new TextDecoder("gb18030", { fatal: false }).decode(u8);
        if ((gb.match(/\uFFFD/g) || []).length < badChars) txt = gb;
      } catch (_) {}
    }
    return txt.replace(/^\uFEFF/, "").trim();
  }

  /* ---- Unified Public API ---- */
  SROS.parseBrowserFile = async function parseBrowserFile(file) {
    const name = file.name || "upload.txt";
    const ext = (name.split(".").pop() || "txt").toLowerCase();
    const buf = await file.arrayBuffer();
    let text = "";
    let warning = "";
    let pageCount = 0;

    if (ext === "docx") {
      text = await parseDocxBuffer(buf);
      if (!text) warning = "该 Word（.docx）文档未提取到文字（可能仅含图片），请检查文件内容或改贴文本。";
    } else if (ext === "doc") {
      throw new Error("旧版二进制 .doc 格式请先另存为 .docx（Word 文档）或 .pdf 后直接上传。");
    } else if (ext === "pdf") {
      const pr = await parsePdfBuffer(buf);
      text = pr.text || "";
      pageCount = pr.page_count || 0;
      if (!text || text.length < 15) {
        warning = "该 PDF 未提取到可选中文字（可能是纯扫描图片版，或离线环境下使用了特殊 CID 字体）；建议在联网状态/本地版上传，或复制正文粘贴。";
      }
    } else if (["txt", "md", "markdown", "json", "csv"].includes(ext)) {
      text = parseTextBuffer(buf);
      if (!text) warning = "文件内容为空，请检查后重试。";
    } else {
      text = parseTextBuffer(buf);
    }

    return {
      ok: Boolean(text && text.trim().length > 0),
      name,
      doc_format: ext,
      text: (text || "").slice(0, 16000),
      char_count: (text || "").length,
      page_count: pageCount,
      warning,
    };
  };
})();
