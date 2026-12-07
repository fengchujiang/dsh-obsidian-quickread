# Build cordis-plugin bundles: lib/index.js (host, ESM) + lib/client.js (browser factory).
#
# Why esbuild.exe CLI instead of the JS API: the JS API spawns an esbuild service
# process and talks over stdio pipes - inside the DeepSeek Harness file sandbox
# (pwsh restricted mode) that spawn is denied with EPERM (documented sandbox
# boundary: no piped stdio between programs). The CLI writes to files and works
# everywhere. Output wire format matches dsh-memory-evolve build.mjs (verified).
#
# client.js wrapping: esbuild CLI takes --banner:js literally (no file loading),
# so we build the body to a temp file and prepend/append banner/footer with
# .NET file IO (UTF-8, no BOM - the loader expects the file to start with
# window.__ModuleLoader__). ASCII-only in this script on purpose (PS 5.1 reads
# BOM-less UTF-8 as ANSI).
#Requires -Version 5.1
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$Esbuild = Join-Path $Root 'node_modules\@esbuild\win32-x64\esbuild.exe'
if (-not (Test-Path $Esbuild)) {
  Write-Error ("esbuild.exe not found: " + $Esbuild + " (run 'pnpm install' in cordis-plugin first)")
}
New-Item -ItemType Directory -Force -Path (Join-Path $Root 'lib') | Out-Null

$HostEntry = Join-Path $Root 'src/host/index.ts'
$HostOut = Join-Path $Root 'lib/index.js'
$ClientEntry = Join-Path $Root 'src/client/index.tsx'
$ClientOut = Join-Path $Root 'lib/client.js'
$ClientBody = Join-Path $Root 'lib/client.body.js'
$BannerJs = Join-Path $Root 'scripts/client-banner.js'
$FooterJs = Join-Path $Root 'scripts/client-footer.js'

Write-Host '==> build lib/index.js (host, ESM/node20)'
& $Esbuild $HostEntry --bundle --format=esm --platform=node --target=node20 "--outfile=$HostOut"
# esbuild 把进度写到 stderr，PowerShell 会记为 NativeCommandError；以产物存在判定成败。
if (-not (Test-Path $HostOut)) { Write-Error 'host bundle not produced'; exit 1 }
Write-Host ("    -> " + $HostOut)

Write-Host '==> build lib/client.js body (cjs bundle, no banner)'
& $Esbuild $ClientEntry `
  --bundle --format=cjs --platform=browser --target=es2022 --jsx=automatic `
  --loader:.css=text `
  --external:react --external:react/jsx-runtime --external:react-dom --external:react-dom/client `
  --external:cordis --external:@deepseek-ai/dsh-client-ui-slots `
  --external:@deepseek-ai/dsh-client-web-react --external:@deepseek-ai/dsh-client-ui-primitives `
  --external:@deepseek-ai/dsh-client-schema-form --external:@deepseek-ai/dsh-client-runtime/client `
  "--outfile=$ClientBody"
if (-not (Test-Path $ClientBody)) { Write-Error 'client body not produced'; exit 1 }
Write-Host ("    -> " + $ClientBody)

Write-Host '==> wrap banner/footer into lib/client.js'
$banner = [System.IO.File]::ReadAllText($BannerJs)
$body = [System.IO.File]::ReadAllText($ClientBody)
$footer = [System.IO.File]::ReadAllText($FooterJs)
[System.IO.File]::WriteAllText($ClientOut, $banner + $body + $footer)
Remove-Item $ClientBody -Force

Write-Host 'OK: lib/index.js + lib/client.js'
