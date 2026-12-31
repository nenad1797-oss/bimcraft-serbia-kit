<#
.SYNOPSIS
  One-click setup for the unified bimcraft-serbia-kit + Bimolex monorepo.
  - Installs BIMCraft Serbia PyAddins, ribbon buttons, serbia_kit_root.txt & Serbia.bimt template
  - Auto-installs RvtIO.Cli (MIT .rfa converter) via dotnet tool (installing .NET 8 SDK via winget if missing)
  - Junctions Bimolex addon into Blender 5.x scripts\addons\bimolex (and auto-enables it)
  - Builds shareable bimolex\blender\bimolex.zip (excluding __pycache__)
  - Prints next steps for companion addons (hdri-split, OpenScatter), browser addon & AssetLibrary sync
#>
param(
    [string]$BlenderVersion = ""
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "=== bimcraft-serbia-kit + Bimolex SETUP ===" -ForegroundColor Cyan

# 1. BIMCraft PyAddins + Serbia Kit ribbon buttons + Serbia.bimt template
$InstallPy = Join-Path $RepoRoot "scripts\install_pyaddins.py"
if (Test-Path $InstallPy) {
    python $InstallPy --with-buttons --register-template
    if ($LASTEXITCODE -ne 0) {
        throw "install_pyaddins.py failed (exit code $LASTEXITCODE)"
    }
    Write-Host "[OK] Installed BIMCraft PyAddins, 'Serbia Kit' ribbon buttons, and Serbia.bimt template" -ForegroundColor Green
}

# 1b. Auto-install RvtIO.Cli (MIT .rfa/.rvt converter) if missing
$RvtioCmd = Get-Command rvtio -ErrorAction SilentlyContinue
$RvtioPath = if ($RvtioCmd) { $RvtioCmd.Source } else { Join-Path $env:USERPROFILE ".dotnet\tools\rvtio.exe" }
if (Test-Path $RvtioPath) {
    $RvtioVer = (& $RvtioPath --version 2>$null | Select-Object -First 1)
    Write-Host "[OK] RvtIO converter ready ($RvtioVer) -> $RvtioPath" -ForegroundColor Green
} else {
    $DotnetCmd = Get-Command dotnet -ErrorAction SilentlyContinue
    $DotnetExe = if ($DotnetCmd) { $DotnetCmd.Source } elseif (Test-Path "C:\Program Files\dotnet\dotnet.exe") { "C:\Program Files\dotnet\dotnet.exe" } else { $null }
    if (-not $DotnetExe) {
        $Winget = Get-Command winget -ErrorAction SilentlyContinue
        if ($Winget) {
            Write-Host "[..] Installing .NET 8 SDK via winget for RvtIO.Cli..." -ForegroundColor Yellow
            & $Winget.Source install -e --id Microsoft.DotNet.SDK.8 --silent --accept-package-agreements --accept-source-agreements
            if (Test-Path "C:\Program Files\dotnet\dotnet.exe") { $DotnetExe = "C:\Program Files\dotnet\dotnet.exe" }
        }
    }
    if ($DotnetExe) {
        Write-Host "[..] Installing RvtIO.Cli (MIT .rfa converter)..." -ForegroundColor Yellow
        & $DotnetExe tool install --global RvtIO.Cli
        $RvtioFallback = Join-Path $env:USERPROFILE ".dotnet\tools\rvtio.exe"
        if (Test-Path $RvtioFallback) {
            $RvtioVer = (& $RvtioFallback --version 2>$null | Select-Object -First 1)
            Write-Host "[OK] Installed RvtIO converter ($RvtioVer) -> $RvtioFallback" -ForegroundColor Green
        } else {
            Write-Warning "RvtIO.Cli install did not produce $RvtioFallback. Run 'dotnet tool install --global RvtIO.Cli' manually."
        }
    } else {
        Write-Warning ".NET SDK not found and winget unavailable; skipping RvtIO.Cli auto-install (IFC/GLB/OBJ imports still work)."
    }
}

# 2. Ensure assets_bimobject\ root exists
$BimObjDir = Join-Path $RepoRoot "assets_bimobject"
New-Item -ItemType Directory -Force -Path $BimObjDir | Out-Null
Write-Host "[OK] Dual-format BIMobject folder ready -> $BimObjDir" -ForegroundColor Green

# 3. Blender addon junction (auto-detect latest Blender 5.x if not specified)
$BlenderBase = Join-Path $env:APPDATA "Blender Foundation\Blender"
if (-not $BlenderVersion -and (Test-Path $BlenderBase)) {
    $vers = Get-ChildItem $BlenderBase -Directory | Where-Object { $_.Name -match '^\d+\.\d+$' } | Sort-Object { [version]$_.Name } -Descending
    if ($vers) { $BlenderVersion = $vers[0].Name }
}
if (-not $BlenderVersion) { $BlenderVersion = "5.3" }

$AddonSrc = Join-Path $RepoRoot "bimolex\blender\bimolex"
$AddonsDir = Join-Path $BlenderBase "$BlenderVersion\scripts\addons"
$AddonDst = Join-Path $AddonsDir "bimolex"

New-Item -ItemType Directory -Force -Path $AddonsDir | Out-Null
if (Test-Path $AddonDst) {
    $item = Get-Item $AddonDst -Force
    if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
        [IO.Directory]::Delete($AddonDst)
    } else {
        Remove-Item $AddonDst -Recurse -Force
    }
}
New-Item -ItemType Junction -Path $AddonDst -Target $AddonSrc | Out-Null
Write-Host "[OK] Linked Blender $BlenderVersion addon: $AddonDst -> $AddonSrc" -ForegroundColor Green

# Auto-enable Bimolex in Blender preferences when blender.exe is found
$BlenderExe = $null
$Candidates = @(
    "C:\Program Files\Blender Foundation\Blender $BlenderVersion\blender.exe",
    (Join-Path $env:LOCALAPPDATA "Programs\Blender Foundation\Blender $BlenderVersion\blender.exe")
)
foreach ($c in $Candidates) {
    if (Test-Path $c) { $BlenderExe = $c; break }
}
if (-not $BlenderExe) {
    $cmd = Get-Command blender -ErrorAction SilentlyContinue
    if ($cmd) { $BlenderExe = $cmd.Source }
}
if ($BlenderExe) {
    $expr = "import bpy, addon_utils; addon_utils.modules_refresh(); bpy.ops.preferences.addon_enable(module='bimolex'); bpy.ops.wm.save_userpref(); print('ENABLED: bimolex', addon_utils.check('bimolex'))"
    & $BlenderExe --background --python-expr $expr
    if ($LASTEXITCODE -ne 0) {
        Write-Warning "Could not auto-enable 'bimolex' in Blender $BlenderVersion (exit code $LASTEXITCODE). Enable it manually in Preferences > Add-ons."
    } else {
        Write-Host "[OK] Enabled 'bimolex' in Blender $BlenderVersion preferences" -ForegroundColor Green
    }
} else {
    Write-Warning "Blender executable not found. Enable 'Bimolex' manually in Preferences > Add-ons."
}

# 4. Shareable bimolex.zip (excluding __pycache__ / *.pyc)
$ZipPath = Join-Path $RepoRoot "bimolex\blender\bimolex.zip"
$ZipCode = "import zipfile, pathlib; src = pathlib.Path(r'$AddonSrc'); dst = pathlib.Path(r'$ZipPath'); " +
           "zf = zipfile.ZipFile(dst, 'w', zipfile.ZIP_DEFLATED); " +
           "[zf.write(fp, fp.relative_to(src.parent).as_posix()) for fp in sorted(src.rglob('*')) if fp.is_file() and '__pycache__' not in fp.parts and fp.suffix != '.pyc']; " +
           "zf.close(); print(f'[OK] Built shareable addon zip -> {dst} ({dst.stat().st_size/1024:.1f} KB)')"
python -c $ZipCode

Write-Host ""
Write-Host "Next steps:" -ForegroundColor Yellow
Write-Host "  1. Companion Blender extensions: install 'hdri-split' (https://github.com/nenad1797-oss/hdri-split) and 'OpenScatter' (https://github.com/joseph-wardle/openscatter)."
Write-Host "  2. Browser addon: load '$RepoRoot\browser-addon' unpacked in Chrome/Edge/Firefox (+ Auto-3D is ON by default)."
Write-Host "  3. Local bridge:  auto-starts silently when you click 'RS Asset Browser' in BIMCraft (or run '$RepoRoot\asset-bridge\server.py')."
Write-Host "  4. Library sync:  see TEAM_SYNC_PROMPT.md to run tools\patch_asset_library.py --install-archi-glass --apply on your AssetLibrary."
