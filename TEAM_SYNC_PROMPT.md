# Team Sync Prompt (for Teammates with Antigravity)

Copy-paste the prompt below into your teammate's Antigravity to get a **100% identical** BIMCraft Serbia + Bimolex + HDRI Split + OpenScatter + calibrated `AssetLibrary` setup — **without re-sending the 50+ GB library.**

---

## Copy-Paste Prompt for Teammate's Antigravity

> Set up my PC to match the team's `bimcraft-serbia-kit` + `Bimolex` + `HDRI Split` environment end-to-end:
>
> 1. **Check & update BIMCraft:** Check whether BIMCraft is installed and compare my version against the latest release of `https://github.com/IPedrax/BIMCraft` (update it if outdated, and confirm `bimcraft-cli` is reachable).
> 2. **Install `bimcraft-serbia-kit` + `Bimolex` + `RvtIO.Cli`:** Clone `https://github.com/nenad1797-oss/bimcraft-serbia-kit` into my Projects folder and run `.\SETUP-ONCE.ps1` from the repo root. This installs all 7 Serbian PyAddins, `serbia_kit_root.txt`, the **Serbia Kit** ribbon buttons (`buttons.json`), registers **`Serbia.bimt`** as template #1 (`templates.json`), auto-installs **`RvtIO.Cli`** (MIT `.rfa` converter, including `.NET 8 SDK` via `winget` if missing), links & enables the **`bimolex`** Blender 5.x addon, creates `assets_bimobject\`, and builds a clean `bimolex\blender\bimolex.zip`.
> 3. **Install companion `hdri-split` extension:** Clone `https://github.com/nenad1797-oss/hdri-split` alongside it and run `.\install.ps1` so Bimolex drives native `HYBRID` HDRI worlds cleanly in Blender 5.x.
> 4. **Install `OptimiZoran` (scene & VRAM optimizer):** Download the latest `OptimiZoran-v*.zip` release from `https://github.com/nenad1797-oss/OptimiZoran/releases` and install/enable it via `blender --command extension install-file -r user_default -e <zip>` (or clone `https://github.com/nenad1797-oss/OptimiZoran` into `%APPDATA%\Blender Foundation\Blender\<ver>\extensions\user_default\optimizoran` and enable it in Preferences). If my GPU is an Intel Arc B580 (12 GB VRAM), set OptimiZoran's manual VRAM budget to `12` GB if auto-detect is NVIDIA-only.
> 5. **Configure & verify Cycles for Intel Arc B580 (`oneAPI`):**
>    - In Blender Cycles preferences, set `compute_device_type = 'ONEAPI'`, refresh devices (`get_devices()`), enable the **Intel Arc B580** GPU device (disable CPU), enable **Embree on GPU** (`use_oneapi_embree = True` if available), set denoiser to **OpenImageDenoise** with `denoising_use_gpu = True` (and `RGB_ALBEDO_NORMAL` input passes), and save preferences (`bpy.ops.wm.save_userpref()`).
>    - Verify the Intel Arc graphics driver exposes the `ONEAPI` device cleanly, then run a quick 1-frame headless Cycles GPU smoke render (`scene.cycles.device = 'GPU'`) to confirm it renders on the B580 without errors or CPU fallback.
> 6. **Verify OpenScatter & Engon in Blender 5.x:**
>    - Check if **OpenScatter** (`bl_ext.user_default.openscatter`) is installed; if missing, download and install the latest Blender 4.2+/5.x release from `https://github.com/joseph-wardle/openscatter` and enable it.
>    - Verify **Engon** (`bl_ext.user_default.engon`) is enabled and has all 4 Polygoniq packs registered (`materialiq_full`, `botaniq_full`, `interniq_full`, `traffiq_full`).
> 7. **Sync my `AssetLibrary` (Archi Glass Krupaja + reversible albedo calibration):**
>    - Auto-locate my Blender `AssetLibrary` folder (check Blender preferences / `engon` pack paths / `Documents\Blender\AssetLibrary`).
>    - Run the dry run first and show me the table:
>      ```powershell
>      blender -b --python tools\patch_asset_library.py -- --lib "<MY_ASSET_LIBRARY>" --install-archi-glass --dry-run
>      ```
>    - Then apply it with `--apply` (installs **`Archi Glass Krupaja`** and saves `_bimolex_albedo_backup.json` inside my library so `--revert` can undo everything losslessly).
> 8. **Verify & launch:**
>    - Run `blender -b --python-exit-code 1 --python bimolex\tests\test_bimolex.py` and confirm `ALL BIMOLEX TESTS PASSED!`.
>    - Run `blender -b --factory-startup --python-exit-code 1 --python "<HDRI_SPLIT_DIR>\tests\test_hdri_split.py"` and confirm `ALL HDRI SPLIT TESTS PASSED`.
>    - Start the silent local bridge (`python asset-bridge\server.py`) and verify `http://127.0.0.1:41735/health` responds OK.
>    - Print the exact path to `browser-addon\manifest.json` so I can load it in **Firefox** (`about:debugging#/runtime/this-firefox` → **Load Temporary Add-on...** → pick `browser-addon\manifest.json`; it's already pre-configured for Firefox out of the box, keep **`+ Auto-3D`** ON). *(For Chrome/Edge/Brave, rename `manifest.chrome.json` to `manifest.json` first.)*

---

## Manual Quick Version (No Agent Needed)

```powershell
git clone https://github.com/nenad1797-oss/bimcraft-serbia-kit.git
git clone https://github.com/nenad1797-oss/hdri-split.git

cd bimcraft-serbia-kit
.\SETUP-ONCE.ps1
..\hdri-split\install.ps1
# Also install OptimiZoran-v*.zip from https://github.com/nenad1797-oss/OptimiZoran/releases
# (Edit > Preferences > Get Extensions > Install from Disk, or blender --command extension install-file -r user_default -e OptimiZoran-v*.zip)

blender -b --python tools\patch_asset_library.py -- --lib "$HOME\Documents\Blender\AssetLibrary" --install-archi-glass --apply
python asset-bridge\server.py
```

To undo all albedo calibrations cleanly at any time:
```powershell
blender -b --python tools\patch_asset_library.py -- --lib "$HOME\Documents\Blender\AssetLibrary" --revert
```
