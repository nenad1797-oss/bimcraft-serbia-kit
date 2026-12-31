/* BIMCraft Serbia Kit — popup controller (v1.3.0) */
"use strict";

const statusEl = document.getElementById("bridgeStatus");
const rvtioEl = document.getElementById("rvtioStatus");
const trimeshEl = document.getElementById("trimeshStatus");
const autoEl = document.getElementById("autoSend");
const fmtEl = document.getElementById("rfaOutputFormat");
const recentEl = document.getElementById("recentList");

chrome.storage.local.get(["autoSend", "rfaOutputFormat", "recent"], (data) => {
  autoEl.checked = data.autoSend !== false;
  fmtEl.value = data.rfaOutputFormat === "ifc" ? "ifc" : "glb";
  const list = Array.isArray(data.recent) ? data.recent : [];
  recentEl.innerHTML = list.length
    ? list.map((it) => `<div class="row"><strong>${it.name}</strong>${it.ts} · ${it.status}</div>`).join("")
    : `<div class="row">No transfers yet.</div>`;
});

autoEl.addEventListener("change", () => {
  chrome.storage.local.set({ autoSend: autoEl.checked });
});

fmtEl.addEventListener("change", () => {
  chrome.storage.local.set({ rfaOutputFormat: fmtEl.value });
});

chrome.runtime.sendMessage({ type: "BCS_HEALTH" }, (resp) => {
  if (resp && resp.ok && resp.health) {
    statusEl.className = "pill ok";
    statusEl.textContent = "Bridge online";
    const convs = resp.health.converters || [];
    const rvtio = convs.find((c) => c.name === "rvtio");
    const trimesh = convs.find((c) => c.name === "trimesh");

    if (rvtio && rvtio.available) {
      rvtioEl.className = "pill ok";
      rvtioEl.textContent = "RvtIO: ready";
    } else {
      rvtioEl.className = "pill err";
      rvtioEl.textContent = "RvtIO: missing";
    }

    if (trimesh && trimesh.available) {
      trimeshEl.className = "pill ok";
      trimeshEl.textContent = "trimesh: ready";
    } else {
      trimeshEl.className = "pill err";
      trimeshEl.textContent = "trimesh: missing";
    }
  } else {
    statusEl.className = "pill err";
    statusEl.textContent = "Bridge offline";
    rvtioEl.className = "pill err";
    rvtioEl.textContent = "RvtIO: unknown";
    trimeshEl.className = "pill err";
    trimeshEl.textContent = "trimesh: unknown";
  }
});
