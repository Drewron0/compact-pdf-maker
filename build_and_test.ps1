param(
    [switch]$Release,
    [string]$Tag = ""
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

Write-Host "==> 1. Syntax check..." -ForegroundColor Cyan
python -m py_compile main.py core/layout_config.py core/annotations.py core/pdf_processor.py gui/theme.py gui/app.py gui/controls_panel.py gui/preview_panel.py gui/review_panel.py gui/slide_editor.py gui/image_to_pdf_dialog.py gui/camera_dialog.py gui/sections_dialog.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "==> 2. Running pytest..." -ForegroundColor Cyan
python -m pytest -q
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "==> 3. Building portable package in dist/..." -ForegroundColor Cyan
$DistDir = Join-Path $Root "dist"
$StageDir = Join-Path $DistDir "compact-pdf"
if (Test-Path $StageDir) { Remove-Item $StageDir -Recurse -Force }
New-Item -ItemType Directory -Path $StageDir -Force | Out-Null

Copy-Item "main.py", "requirements.txt", "README.md" -Destination $StageDir
Copy-Item "core", "gui" -Destination $StageDir -Recurse

# Clean __pycache__ from staged bundle
Get-ChildItem -Path $StageDir -Directory -Recurse -Filter "__pycache__" | Remove-Item -Recurse -Force

# Add a quick launcher script for Windows
@"
@echo off
cd /d "%~dp0"
python main.py
"@ | Set-Content -Path (Join-Path $StageDir "run.bat") -Encoding ASCII

$ZipPath = Join-Path $DistDir "compact-pdf-portable.zip"
if (Test-Path $ZipPath) { Remove-Item $ZipPath -Force }
Compress-Archive -Path "$StageDir\*" -DestinationPath $ZipPath

# Optional PyInstaller build if installed
$HasPyInstaller = python -c "import importlib.util; print(1 if importlib.util.find_spec('PyInstaller') else 0)" 2>$null
if ($HasPyInstaller -eq "1") {
    Write-Host "==> 3b. PyInstaller detected, building executable..." -ForegroundColor Cyan
    python -m PyInstaller --noconfirm --windowed --onedir --name compact-pdf main.py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

Write-Host "==> Build & tests passed! Artifact: $ZipPath" -ForegroundColor Green

if ($Release) {
    if (-not $Tag) {
        $Tag = "v" + (Get-Date -Format "yyyy.MM.dd-HHmm")
    }
    Write-Host "==> 4. Creating GitHub release $Tag..." -ForegroundColor Cyan
    gh release create $Tag $ZipPath --title "Compact PDF $Tag" --notes "Automated build and test release."
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    Write-Host "==> Released $Tag to GitHub!" -ForegroundColor Green
}
