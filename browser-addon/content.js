/* BIMCraft Serbia Kit — content script for bimobject.com (v1.3.0)
 * Strictly operates INSIDE BIMobject's "Select files and download" panel.
 * Zero injection on search grids or product pages (zero clutter, zero phantom formats).
 * Each real file row gets one color-coded BIMCraft button:
 *   1 click unchecks other files, checks ONLY that file, clicks Download,
 *   and sends it straight through the silent bridge into BIMCraft.
 */
(function () {
  "use strict";

  const FORMATS = Array.isArray(window.BCS_FORMATS) ? window.BCS_FORMATS : [];
  const RENDER3D_PRIORITY = Array.isArray(window.BCS_RENDER3D_PRIORITY)
    ? window.BCS_RENDER3D_PRIORITY
    : ["blend", "usd", "usdz", "fbx", "obj", "3ds", "max", "glb", "gltf"];
  const LIGHT_EXTS = new Set(Array.isArray(window.BCS_COMPANION_LIGHT_EXTS) ? window.BCS_COMPANION_LIGHT_EXTS : ["ies", "ldt"]);
  const FORMAT_BY_KEY = Object.create(null);
  for (const f of FORMATS) FORMAT_BY_KEY[f.key] = f;

  let auto3dEnabled = true;
  if (typeof chrome !== "undefined" && chrome.storage && chrome.storage.local) {
    chrome.storage.local.get(["bcs_auto_3d"], (d) => {
      if (typeof d.bcs_auto_3d === "boolean") auto3dEnabled = d.bcs_auto_3d;
    });
  }

  const EXT_MAP = {
    bimf: "bimf",
    ifc: "ifc",
    ifczip: "ifczip",
    glb: "glb",
    gltf: "gltf",
    obj: "obj",
    stl: "stl",
    dae: "dae",
    ply: "ply",
    "3mf": "3mf",
    blend: "blend",
    rfa: "rfa",
    rvt: "rvt",
    zip: "zip",
    dxf: "dxf",
    skp: "skp",
    dwg: "dwg",
    "3ds": "max",
    max: "max",
    gsm: "gsm",
    "3dm": "3dm",
    fbx: "fbx",
    vwx: "vwx",
    allplan: "allplan",
    dgn: "dgn",
    stp: "step",
    step: "step",
    sat: "sat",
  };

  const EXT_RE = /\.(bimf|ifc|ifczip|glb|gltf|obj|stl|dae|ply|3mf|blend|usd|usdz|ies|ldt|rfa|rvt|zip|dxf|skp|dwg|3ds|max|gsm|3dm|fbx|vwx|allplan|dgn|stp|step|sat)\b/i;

  const ICON_SVG = [
    '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">',
    '<path d="M12 2.5 20.5 7.2v9.6L12 21.5 3.5 16.8V7.2L12 2.5z"/>',
    '<path d="M12 12v9.5"/>',
    '<path d="M20.5 7.2 12 12 3.5 7.2"/>',
    "</svg>",
  ].join("");

  let toastTimer = null;
  let mutationTimer = null;
  let clickPollTimer = null;

  // ---------- toast ----------

  function showToast(text, kind, durationMs) {
    const ms = typeof durationMs === "number" ? durationMs : 4500;
    const tone = kind === "ok" ? "bcs-toast-ok" : (kind === "warn" ? "bcs-toast-warn" : "bcs-toast-info");

    let toast = document.getElementById("bcs-toast");
    if (!toast) {
      toast = document.createElement("div");
      toast.id = "bcs-toast";
      toast.setAttribute("role", "status");
      toast.setAttribute("aria-live", "polite");

      const msgSpan = document.createElement("span");
      msgSpan.className = "bcs-toast-msg";
      const closeBtn = document.createElement("button");
      closeBtn.type = "button";
      closeBtn.className = "bcs-toast-close";
      closeBtn.textContent = "×";
      closeBtn.setAttribute("aria-label", "Dismiss notification");
      closeBtn.addEventListener("click", () => hideToast());

      toast.appendChild(msgSpan);
      toast.appendChild(closeBtn);
      (document.body || document.documentElement).appendChild(toast);
    }

    toast.className = `bcs-toast-show ${tone}`;
    const msgEl = toast.querySelector(".bcs-toast-msg");
    if (msgEl) msgEl.textContent = String(text || "");

    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(() => hideToast(), ms);
  }

  function hideToast() {
    if (toastTimer) {
      clearTimeout(toastTimer);
      toastTimer = null;
    }
    const toast = document.getElementById("bcs-toast");
    if (toast) toast.classList.remove("bcs-toast-show");
  }

  // ---------- panel & checkbox helpers ----------

  function isVisible(el) {
    if (!el || !el.isConnected) return false;
    const rect = el.getBoundingClientRect();
    if (rect.width === 0 || rect.height === 0) return false;
    const style = window.getComputedStyle(el);
    return style.display !== "none" && style.visibility !== "hidden" && style.opacity !== "0";
  }

  function findDownloadPanel() {
    const onDownloadRoute = /\/download\b/i.test(window.location.pathname);

    // 1. Prefer the FULL right-side drawer root containing "Select files and download" (header + checkboxes + bottom footer)
    const headings = document.querySelectorAll("h1, h2, h3, h4, [role='heading']");
    for (const h of headings) {
      if (!isVisible(h)) continue;
      const t = (h.textContent || "").replace(/\s+/g, " ").trim();
      if (/^select files and download$/i.test(t)) {
        const overlayRoot = h.closest('.cdk-overlay-pane, mat-dialog-container, [role="dialog"], [class*="drawer" i], [class*="modal" i]');
        if (overlayRoot && overlayRoot.querySelector('input[type="checkbox"], [role="checkbox"]')) {
          return overlayRoot;
        }
        let best = h.parentElement || document.body;
        let cur = h.parentElement;
        while (cur && cur !== document.body && cur !== document.documentElement) {
          const rect = cur.getBoundingClientRect();
          if (rect.width < window.innerWidth * 0.85) {
            if (cur.querySelector('input[type="checkbox"], [role="checkbox"]')) {
              best = cur;
            }
            cur = cur.parentElement;
          } else {
            break;
          }
        }
        return best;
      }
    }

    if (!onDownloadRoute) return null;

    // 2. Fallback on /download/ routes
    const fallbackSelectors = [
      ".cdk-overlay-container .cdk-overlay-pane",
      "mat-dialog-container",
      '[role="dialog"]',
      '[class*="drawer" i]',
      '[class*="modal" i]',
      "main",
    ];
    for (const sel of fallbackSelectors) {
      const el = document.querySelector(sel);
      if (el && isVisible(el) && el.querySelector('input[type="checkbox"], [role="checkbox"]')) {
        return el;
      }
    }
    return null;
  }

  function isFileCheckbox(cb) {
    if (!cb || cb.closest("#bcs-toast, .bcs-row-btn")) return false;
    if (cb.getAttribute("role") === "switch") return false;
    const labelText = (
      (cb.closest("label") && cb.closest("label").textContent) ||
      (cb.parentElement && cb.parentElement.textContent) ||
      ""
    ).replace(/\s+/g, " ").trim();
    if (/^select\s+all\b/i.test(labelText)) return false;
    if (/only native file formats/i.test(labelText)) return false;
    return true;
  }

  function isChecked(cb) {
    if (cb.matches("input[type='checkbox']")) return Boolean(cb.checked);
    return cb.getAttribute("aria-checked") === "true";
  }

  function setCheckbox(cb, wantChecked) {
    const want = Boolean(wantChecked);
    if (isChecked(cb) === want) return;
    cb.click();
    if (isChecked(cb) === want) return;
    const lbl = cb.closest("label");
    if (lbl) {
      lbl.click();
      if (isChecked(cb) === want) return;
    }
    if (cb.matches("input[type='checkbox']")) {
      cb.checked = want;
      cb.dispatchEvent(new Event("input", { bubbles: true }));
      cb.dispatchEvent(new Event("change", { bubbles: true }));
    }
  }

  function findFileCardForCheckbox(cb, panel) {
    let cur = cb.parentElement;
    for (let depth = 0; depth < 6 && cur && cur !== panel && cur !== document.body; depth += 1) {
      const cbCount = cur.querySelectorAll('input[type="checkbox"], [role="checkbox"]').length;
      if (cbCount > 1) return null;
      const txt = (cur.innerText || cur.textContent || "").trim();
      if (EXT_RE.test(txt)) return cur;
      cur = cur.parentElement;
    }
    return null;
  }

  function detectFormatInText(text, isFilename) {
    const s = String(text || "");
    if (!s) return null;
    for (const f of FORMATS) {
      if (f.key === "zip" || f.key === "ifczip" || !f.detectRe) continue;
      if (isFilename && f.key === "rfa" && !/\brfa\b|\brevit\b/i.test(s)) continue;
      if (f.detectRe.test(s)) return f;
    }
    return null;
  }

  function resolveZippedFormat(cleanLines, filename, matchedExt) {
    if (matchedExt === "ifczip") return FORMAT_BY_KEY["ifc"] || FORMAT_BY_KEY["ifczip"];
    const nameNoExt = String(filename || "").replace(/\.zip\s*$/i, "");
    let headerLine = "";
    for (const line of cleanLines) {
      if (line === filename) continue;
      if (/^\.?(?:zip|ifczip)$/i.test(line)) continue;
      headerLine = line;
      break;
    }

    const headerFmt = headerLine ? detectFormatInText(headerLine, false) : null;
    if (headerFmt) {
      if (headerFmt.key === "dwg" && /(?:^|[\s([,/._-])dxf(?:$|[\s)\],/._-])/i.test(nameNoExt)) {
        return FORMAT_BY_KEY["dxf"] || headerFmt;
      }
      if (headerFmt.key === "rfa" && /(?:^|[\s([,/._-])rvt(?:$|[\s)\],/._-])/i.test(nameNoExt)) {
        return FORMAT_BY_KEY["rvt"] || headerFmt;
      }
      return headerFmt;
    }

    if (
      headerLine &&
      /materials?\s*&?\s*textures?|textures?|documentation|brochure|manual|catalog/i.test(headerLine)
    ) {
      return FORMAT_BY_KEY["zip"];
    }

    const nameFmt = detectFormatInText(nameNoExt, true);
    if (nameFmt) return nameFmt;
    return FORMAT_BY_KEY["zip"];
  }

  function extractFileInfo(card) {
    const rawLines = (card.innerText || card.textContent || "").split(/\r?\n/);
    const cleanLines = [];
    let filename = "";
    let matchedExt = "";

    for (const line of rawLines) {
      const clean = line.replace(/\s+/g, " ").trim();
      if (!clean) continue;
      cleanLines.push(clean);
      const m = clean.match(EXT_RE);
      if (m) {
        matchedExt = m[1].toLowerCase();
        // Prefer full filename line (e.g. "Alameda - sofá chaise longue.rfa") over bare ".rfa" pill
        if (clean.length > matchedExt.length + 2 && !filename) {
          filename = clean;
        }
      }
    }

    if (!matchedExt) return null;
    if (!filename) filename = `file.${matchedExt}`;

    const isZipped = matchedExt === "zip" || matchedExt === "ifczip";
    const isLight = LIGHT_EXTS.has(matchedExt);
    const isTextures = isZipped && /materials?\s*&?\s*textures?|textures?/i.test(cleanLines.join(" "));
    let fmt = isZipped
      ? resolveZippedFormat(cleanLines, filename, matchedExt)
      : (EXT_MAP[matchedExt] ? FORMAT_BY_KEY[EXT_MAP[matchedExt]] : null);
    if (!fmt && (matchedExt === "usd" || matchedExt === "usdz")) {
      fmt = { key: matchedExt, label: matchedExt.toUpperCase(), tier: "green-2", prio: 10, clickable: false, tip: "3D render format (saved into render_3d/ for Blender)" };
    }
    if (!fmt && isLight) {
      fmt = { key: matchedExt, label: matchedExt.toUpperCase(), tier: "green-2", prio: 10, clickable: false, tip: "Photometric light profile (saved into ies/)" };
    }
    if (!fmt) return null;

    const stem = filename.replace(EXT_RE, "").trim() || filename;
    return { filename, stem, ext: matchedExt, fmt, isZipped, isLight, isTextures };
  }

  function extractBrandFromUrl() {
    try {
      const m = window.location.pathname.match(/^\/(?:[a-z]{2}(?:-[a-z]{2})?\/)?([^/]+)\/product\//i);
      if (m && m[1] && m[1].toLowerCase() !== "en") {
        const b = decodeURIComponent(m[1]).replace(/[-_]+/g, " ").trim();
        return b.charAt(0).toUpperCase() + b.slice(1);
      }
    } catch (_e) {
      // ignore
    }
    return "BIMobject";
  }

  function extractPanelProductTitle(panel) {
    const headings = panel.querySelectorAll("h1, h2, h3, [class*='title' i]");
    for (const h of headings) {
      const t = (h.textContent || "").replace(/\s+/g, " ").trim();
      if (!t || /^select files and download$/i.test(t) || /^all files$/i.test(t) || t.length > 90) continue;
      return t;
    }
    return document.title.split("|")[0].trim() || "Asset";
  }

  function makeAssetSlug(brand, productName) {
    const clean = (s) => String(s || "").replace(/[^a-zA-Z0-9_-]+/g, "_").replace(/^_+|_+$/g, "").slice(0, 60);
    return `${clean(brand || "Generic")}_${clean(productName || "Asset")}`;
  }

  function findCompanionRows(panel, targetCheckbox, primaryInfo) {
    const rows = [];
    const cbs = panel.querySelectorAll('input[type="checkbox"], [role="checkbox"]');
    let best3d = null;
    let best3dRank = 999;
    const iesRows = [];
    const texRows = [];

    for (const cb of cbs) {
      if (!isFileCheckbox(cb) || cb === targetCheckbox) continue;
      const card = findFileCardForCheckbox(cb, panel);
      const info = card ? extractFileInfo(card) : null;
      if (!info) continue;
      if (info.isLight) {
        iesRows.push({ cb, info, role: "ies" });
        continue;
      }
      if (info.isTextures) {
        texRows.push({ cb, info, role: "textures" });
        continue;
      }
      const candKey = info.isZipped ? info.fmt.key : info.ext;
      const normKey = candKey === "max" ? "3ds" : candKey;
      const rank = RENDER3D_PRIORITY.indexOf(normKey);
      if (rank !== -1 && rank < best3dRank) {
        best3dRank = rank;
        best3d = { cb, info, role: "render_3d" };
      }
    }
    if (best3d) rows.push(best3d);
    for (const it of iesRows) rows.push(it);
    for (const it of texRows) rows.push(it);
    return rows;
  }

  function armBackground(brand, productName, preferredFormat, assetSlug, role, roleQueue) {
    if (typeof chrome === "undefined" || !chrome.runtime || !chrome.runtime.sendMessage) return;
    chrome.runtime.sendMessage({
      type: "BCS_SET_ACTIVE_PRODUCT",
      payload: {
        brand: brand || "BIMobject",
        product_name: productName || "Asset",
        source_url: window.location.href,
        preferred_format: preferredFormat || "",
        asset_slug: assetSlug || makeAssetSlug(brand, productName),
        role: role || "bim",
        role_queue: Array.isArray(roleQueue) ? roleQueue : [],
        armed: true,
      },
    });
  }

  function findPanelDownloadButton(panel) {
    // STRICTLY search inside the drawer (or its overlay pane) — NEVER fall back to document!
    const overlayPane = panel.closest('.cdk-overlay-pane, mat-dialog-container, [role="dialog"]');
    const root = overlayPane || panel;
    const buttons = root.querySelectorAll("button, a[role='button']");
    let best = null;
    let bestBottom = -1;
    for (const btn of buttons) {
      if (btn.closest("#bcs-toast, .bcs-row-btn, header, nav")) continue;
      if (btn.disabled || btn.getAttribute("aria-disabled") === "true") continue;
      if (!isVisible(btn)) continue;
      const txt = (btn.textContent || "").replace(/\s+/g, " ").trim();
      if (!txt || txt.length > 36) continue;
      if (/select\s+all|view\s+3d|preview/i.test(txt)) continue;
      if (!/\bdownload\b/i.test(txt)) continue;
      const bottom = btn.getBoundingClientRect().bottom;
      if (bottom >= bestBottom) {
        bestBottom = bottom;
        best = btn;
      }
    }
    return best;
  }

  function buttonLabel(fmt) {
    if (fmt.tier === "red") return `${fmt.label} ✕`;
    if (fmt.tier === "yellow-1" || fmt.tier === "yellow-2") return `⚡ ${fmt.label}`;
    if (fmt.tier === "orange") return fmt.label;
    return `${fmt.label} →`;
  }

  function handleRowButtonClick(panel, targetCheckbox, info, btn) {
    const fmt = info.fmt;
    if (!fmt.clickable) {
      showToast(`${fmt.label} is not supported in BIMCraft — pick a green or yellow file.`, "warn", 4500);
      return;
    }

    const brand = extractBrandFromUrl();
    const productName = extractPanelProductTitle(panel) || info.stem;
    const assetSlug = makeAssetSlug(brand, productName);
    const companions = auto3dEnabled ? findCompanionRows(panel, targetCheckbox, info) : [];
    const roleQueue = [{ role: "bim", ext: info.ext }];
    for (const c of companions) {
      roleQueue.push({ role: c.role, ext: c.info.ext });
    }
    armBackground(brand, productName, fmt.key, assetSlug, "bim", roleQueue);

    // Check target BIM file (+ best companion 3D / IES / textures when + Auto-3D is ON)
    const wanted = new Set([targetCheckbox, ...companions.map((c) => c.cb)]);
    const allCbs = panel.querySelectorAll('input[type="checkbox"], [role="checkbox"]');
    for (const cb of allCbs) {
      if (!isFileCheckbox(cb)) continue;
      setCheckbox(cb, wanted.has(cb));
    }

    btn.classList.add("bcs-row-btn-busy");
    setTimeout(() => btn.classList.remove("bcs-row-btn-busy"), 2000);

    if (clickPollTimer) {
      clearInterval(clickPollTimer);
      clickPollTimer = null;
    }

    const compDesc = companions.length
      ? " + " + companions.map((c) => `.${c.info.ext.toUpperCase()}`).join(" & ")
      : "";

    // Wait briefly for BIMobject's bottom Download button to become enabled, then click it
    const startedAt = Date.now();
    clickPollTimer = setInterval(() => {
      const dlBtn = findPanelDownloadButton(panel);
      if (dlBtn) {
        clearInterval(clickPollTimer);
        clickPollTimer = null;
        dlBtn.click();
        showToast(`Sent ${fmt.label} to BIMCraft${compDesc ? " + saved " + compDesc.slice(3) + " for Blender" : ""}…`, "ok", 5000);
        return;
      }
      if (Date.now() - startedAt >= 1500) {
        clearInterval(clickPollTimer);
        clickPollTimer = null;
        showToast(`Selected ${info.filename}${compDesc} — click Download at the bottom`, "info", 5000);
      }
    }, 80);
  }

  function bindManualDownloadButton(panel) {
    const overlayPane = panel.closest('.cdk-overlay-pane, mat-dialog-container, [role="dialog"]');
    const root = overlayPane || panel;
    const buttons = root.querySelectorAll("button, a[role='button']");
    for (const btn of buttons) {
      if (btn.dataset.bcsManualBound === "1") continue;
      if (btn.closest("#bcs-toast, .bcs-row-btn, header, nav")) continue;
      const txt = (btn.textContent || "").replace(/\s+/g, " ").trim();
      if (!txt || txt.length > 36) continue;
      if (/select\s+all|view\s+3d|preview/i.test(txt)) continue;
      if (!/\bdownload\b/i.test(txt)) continue;

      btn.dataset.bcsManualBound = "1";
      btn.addEventListener(
        "click",
        () => {
          const brand = extractBrandFromUrl();
          let productName = extractPanelProductTitle(panel);
          let preferred = "";
          const cbs = panel.querySelectorAll('input[type="checkbox"], [role="checkbox"]');
          const checkedInfos = [];
          for (const cb of cbs) {
            if (!isFileCheckbox(cb) || !isChecked(cb)) continue;
            const card = findFileCardForCheckbox(cb, panel);
            const info = card ? extractFileInfo(card) : null;
            if (info) checkedInfos.push(info);
          }
          if (checkedInfos.length === 1) {
            productName = checkedInfos[0].stem || productName;
            preferred = checkedInfos[0].fmt.key;
          }
          armBackground(brand, productName, preferred);
        },
        true
      );
    }
  }

  function injectAuto3dToggle(panel) {
    if (panel.querySelector(".bcs-auto3d-bar")) return;
    const bar = document.createElement("div");
    bar.className = "bcs-auto3d-bar";
    bar.innerHTML =
      '<label class="bcs-auto3d-label"><input type="checkbox" class="bcs-auto3d-cb" /><span>+ Auto-3D</span></label>' +
      '<span class="bcs-auto3d-hint">Also grab best 3D + IES into assets_bimobject/</span>';
    const cb = bar.querySelector(".bcs-auto3d-cb");
    cb.checked = auto3dEnabled;
    cb.addEventListener("change", () => {
      auto3dEnabled = Boolean(cb.checked);
      if (typeof chrome !== "undefined" && chrome.storage && chrome.storage.local) {
        chrome.storage.local.set({ bcs_auto_3d: auto3dEnabled });
      }
      showToast(auto3dEnabled ? "+ Auto-3D enabled (grabs 3D + IES companion files)" : "+ Auto-3D disabled (BIM file only)", "info", 2800);
    });
    const heading = panel.querySelector("h1, h2, h3, h4, [role='heading']");
    if (heading && heading.parentElement) {
      heading.insertAdjacentElement("afterend", bar);
    } else {
      panel.insertBefore(bar, panel.firstChild);
    }
  }

  function decorateDownloadPanel() {
    const panel = findDownloadPanel();
    if (!panel) return;

    injectAuto3dToggle(panel);
    bindManualDownloadButton(panel);

    const checkboxes = panel.querySelectorAll('input[type="checkbox"], [role="checkbox"]');
    for (const cb of checkboxes) {
      if (!isFileCheckbox(cb)) continue;
      const card = findFileCardForCheckbox(cb, panel);
      if (!card || card.dataset.bcsFileRow === "1") continue;

      const info = extractFileInfo(card);
      if (!info) continue;

      card.dataset.bcsFileRow = "1";
      card.classList.add("bcs-file-card");

      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `bcs-row-btn bcs-tier-${info.fmt.tier}`;
      const zipSuffix = info.isZipped && info.fmt.key !== "zip" ? " (auto-unzipped .zip)" : "";
      btn.title = `${info.filename} — ${info.fmt.tip}${zipSuffix}`;
      btn.setAttribute("aria-label", `${info.fmt.label}: ${info.fmt.tip}`);
      btn.innerHTML = `${ICON_SVG}<span>${buttonLabel(info.fmt)}</span>`;

      const stopAndRun = (e) => {
        e.preventDefault();
        e.stopPropagation();
        if (typeof e.stopImmediatePropagation === "function") e.stopImmediatePropagation();
      };
      btn.addEventListener("mousedown", stopAndRun, true);
      btn.addEventListener("pointerdown", stopAndRun, true);
      btn.addEventListener(
        "click",
        (e) => {
          stopAndRun(e);
          handleRowButtonClick(panel, cb, info, btn);
        },
        true
      );

      card.appendChild(btn);
    }
  }

  // ---------- background messages ----------

  if (typeof chrome !== "undefined" && chrome.runtime && chrome.runtime.onMessage) {
    chrome.runtime.onMessage.addListener((msg) => {
      if (!msg || msg.type !== "BCS_IMPORT_RESULT") return;
      const text = msg.message || (msg.ok ? "Imported to BIMCraft!" : "Import failed.");
      showToast(text, msg.ok ? "ok" : "warn", msg.ok ? 5000 : 6500);
    });
  }

  function scheduleScan() {
    if (mutationTimer) clearTimeout(mutationTimer);
    mutationTimer = setTimeout(() => {
      mutationTimer = null;
      decorateDownloadPanel();
    }, 150);
  }

  decorateDownloadPanel();

  const observer = new MutationObserver(() => scheduleScan());
  if (document.body) {
    observer.observe(document.body, { childList: true, subtree: true });
  }

  let lastHref = window.location.href;
  setInterval(() => {
    if (window.location.href !== lastHref) {
      lastHref = window.location.href;
      scheduleScan();
    }
  }, 800);
})();
