/* BIMCraft Serbia Kit — background script (Firefox MV2 & Chrome/Edge MV3 compatible) */
"use strict";

const BRIDGE_BASE = "http://127.0.0.1:41735";
const SUPPORTED_EXTS = new Set([
  "bimf", "ifc", "ifczip", "glb", "gltf", "obj",
  "rfa", "rvt", "stl", "ply", "dae", "3mf", "off", "dxf", "zip",
  "blend", "usd", "usdz", "fbx", "3ds", "max", "ies", "ldt",
]);

let activeProduct = {
  brand: "BIMobject",
  product_name: "Asset",
  source_url: "",
  asset_slug: "",
  role_queue: [],
  tab_id: null,
  armed_at: 0,
};

chrome.storage.local.get(["autoSend", "rfaOutputFormat", "bcs_auto_3d", "recent"], (data) => {
  const init = {};
  if (typeof data.autoSend === "undefined") init.autoSend = true;
  if (typeof data.rfaOutputFormat === "undefined") init.rfaOutputFormat = "glb";
  if (typeof data.bcs_auto_3d === "undefined") init.bcs_auto_3d = true;
  if (typeof data.recent === "undefined") init.recent = [];
  if (Object.keys(init).length) chrome.storage.local.set(init);
});

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (!msg || !msg.type) return;
  if (msg.type === "BCS_SET_ACTIVE_PRODUCT" && msg.payload) {
    activeProduct = {
      brand: msg.payload.brand || "BIMobject",
      product_name: msg.payload.product_name || "Asset",
      source_url: msg.payload.source_url || "",
      asset_slug: msg.payload.asset_slug || "",
      role_queue: Array.isArray(msg.payload.role_queue) ? msg.payload.role_queue.slice() : [],
      tab_id: (sender && sender.tab && sender.tab.id) || null,
      armed_at: msg.payload.armed ? Date.now() : activeProduct.armed_at,
    };
    sendResponse({ ok: true });
  } else if (msg.type === "BCS_HEALTH") {
    fetch(`${BRIDGE_BASE}/health`)
      .then((r) => r.json())
      .then((d) => sendResponse({ ok: true, health: d }))
      .catch((e) => sendResponse({ ok: false, error: String(e) }));
    return true;
  }
});

function inferRoleForDownload(ext) {
  const e = String(ext || "").toLowerCase();
  if (Array.isArray(activeProduct.role_queue) && activeProduct.role_queue.length) {
    const idx = activeProduct.role_queue.findIndex((q) => String(q.ext || "").toLowerCase() === e);
    if (idx !== -1) {
      const [hit] = activeProduct.role_queue.splice(idx, 1);
      return hit.role || "bim";
    }
  }
  if (e === "ies" || e === "ldt") return "ies";
  if (["blend", "usd", "usdz", "fbx", "3ds", "max"].includes(e)) return "render_3d";
  return "bim";
}

function recordRecent(entry) {
  chrome.storage.local.get(["recent"], (data) => {
    const list = Array.isArray(data.recent) ? data.recent : [];
    list.unshift(entry);
    chrome.storage.local.set({ recent: list.slice(0, 12) });
  });
}

function notifyActiveTab(ok, message) {
  if (!activeProduct.tab_id || !chrome.tabs || !chrome.tabs.sendMessage) return;
  try {
    chrome.tabs.sendMessage(activeProduct.tab_id, {
      type: "BCS_IMPORT_RESULT",
      ok: Boolean(ok),
      message: String(message || ""),
    });
  } catch (_e) {
    // tab may have navigated away
  }
}

function fileExt(filename) {
  const m = String(filename || "").match(/\.([a-zA-Z0-9]+)$/);
  return m ? m[1].toLowerCase() : "";
}

chrome.downloads.onChanged.addListener((delta) => {
  if (!delta.state || delta.state.current !== "complete") return;

  chrome.storage.local.get(["autoSend", "rfaOutputFormat"], (cfg) => {
    if (cfg.autoSend === false) return;
    const rfaFmt = cfg.rfaOutputFormat === "ifc" ? "ifc" : "glb";

    chrome.downloads.search({ id: delta.id }, (items) => {
      if (!items || !items.length) return;
      const item = items[0];
      const ext = fileExt(item.filename);
      if (!SUPPORTED_EXTS.has(ext)) return;

      // Accept downloads from bimobject.com OR any CDN download triggered while armed/browsing BIMobject!
      const dlUrl = String(item.finalUrl || item.url || "");
      const refUrl = String(item.referrer || "");
      const recentlyArmed = (Date.now() - (activeProduct.armed_at || 0)) < 180000;
      const onBimobject = /bimobject/i.test(dlUrl) || /bimobject/i.test(refUrl) || /bimobject/i.test(activeProduct.source_url);
      if (!onBimobject && !recentlyArmed) return;

      const role = inferRoleForDownload(ext);
      const sendToBimcraft = role === "bim";
      const payload = {
        brand: activeProduct.brand,
        product_name: activeProduct.product_name,
        asset_slug: activeProduct.asset_slug || "",
        source_url: refUrl || activeProduct.source_url,
        format: ext,
        role,
        rfa_output_format: rfaFmt,
        local_path: item.filename,
        send_to_bimcraft: sendToBimcraft,
      };

      fetch(`${BRIDGE_BASE}/api/import`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      })
        .then((r) => r.json())
        .then((res) => {
          const ok = sendToBimcraft ? Boolean(res.ok && res.sent) : Boolean(res.ok);
          const msg = res.message || (ok ? `Saved ${role}: ${payload.product_name} (.${ext})` : (res.error || "Import failed"));
          recordRecent({
            ts: new Date().toLocaleTimeString(),
            name: `${payload.brand} — ${payload.product_name} [${role}] (.${ext})`,
            status: msg,
            ok,
          });
          notifyActiveTab(ok, msg);
        })
        .catch((err) => {
          const msg = `Bridge offline: ${err}`;
          recordRecent({
            ts: new Date().toLocaleTimeString(),
            name: `${payload.brand} — ${payload.product_name} (.${ext})`,
            status: msg,
            ok: false,
          });
          notifyActiveTab(false, msg);
        });
    });
  });
});
