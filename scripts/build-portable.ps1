param(
  [switch]$Build
)

$ErrorActionPreference = 'Stop'

$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot '..')
$OutputPublic = Join-Path $RepoRoot '.output\public'
$ReleaseRoot = Join-Path $RepoRoot 'release'
$PortableDir = Join-Path $ReleaseRoot 'TypeScene-win-portable'
$AppDir = Join-Path $PortableDir 'app'
$ZipPath = Join-Path $ReleaseRoot 'TypeScene-win-portable.zip'
$IconPath = Join-Path $RepoRoot 'public\favicon.ico'
$SourceCs = Join-Path $PSScriptRoot 'portable\TypeSceneLauncher.cs'
$CscExe = 'C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe'

if ($Build) {
  Write-Host 'Running pnpm run generate...'
  Push-Location $RepoRoot
  $prevBaseUrl = $env:NUXT_APP_BASE_URL
  $prevOrigin = $env:ORIGIN
  try {
    $env:NUXT_APP_BASE_URL = '/'
    $env:ORIGIN = ''
    & pnpm run generate
    if ($LASTEXITCODE -ne 0) {
      throw "pnpm run generate failed with exit code $LASTEXITCODE"
    }
  } finally {
    if ($null -eq $prevBaseUrl) { Remove-Item Env:NUXT_APP_BASE_URL -ErrorAction SilentlyContinue } else { $env:NUXT_APP_BASE_URL = $prevBaseUrl }
    if ($null -eq $prevOrigin) { Remove-Item Env:ORIGIN -ErrorAction SilentlyContinue } else { $env:ORIGIN = $prevOrigin }
    Pop-Location
  }
}

$IndexHtmlPath = Join-Path $OutputPublic 'index.html'
if (-not (Test-Path $IndexHtmlPath)) {
  throw "Static output missing at $OutputPublic. Run pnpm run generate or pass -Build."
}

$IndexHtmlContent = Get-Content -LiteralPath $IndexHtmlPath -Raw -Encoding UTF8
if (-not $IndexHtmlContent.Contains('baseURL:"/"') -or $IndexHtmlContent.Contains('/TypeScene/_nuxt/')) {
  throw "Static output at $IndexHtmlPath does not use root baseURL('/'). Refusing to package a subpath build."
}

$VerifyCssScript = Join-Path $PSScriptRoot 'verify-build-scoped-css.mjs'
if (-not (Test-Path $VerifyCssScript)) {
  throw "Scoped CSS verification script missing at $VerifyCssScript"
}
& node $VerifyCssScript (Join-Path $OutputPublic '_nuxt')
if ($LASTEXITCODE -ne 0) {
  throw "Scoped CSS verification failed with exit code $LASTEXITCODE"
}

if (-not (Test-Path $CscExe)) {
  throw ".NET C# compiler not found at $CscExe"
}

if (-not (Test-Path $IconPath)) {
  throw "Brand icon missing at $IconPath"
}

if (Test-Path $PortableDir) {
  Remove-Item -LiteralPath $PortableDir -Recurse -Force
}
if (Test-Path $ZipPath) {
  Remove-Item -LiteralPath $ZipPath -Force
}

New-Item -ItemType Directory -Path $AppDir -Force | Out-Null

$ExePath = Join-Path $PortableDir 'TypeScene.exe'
Write-Host "Compiling $ExePath ..."
& $CscExe `
  /nologo `
  /optimize+ `
  /target:winexe `
  "/win32icon:$IconPath" `
  /r:System.Windows.Forms.dll `
  /r:System.Drawing.dll `
  "/out:$ExePath" `
  $SourceCs

if ($LASTEXITCODE -ne 0) {
  throw "csc.exe compilation failed with exit code $LASTEXITCODE"
}

Write-Host "Copying static web bundle to $AppDir ..."
Copy-Item -Path (Join-Path $OutputPublic '*') -Destination $AppDir -Recurse -Force

$PurgeScript = Join-Path $PSScriptRoot 'purge-private-data.mjs'
if (-not (Test-Path $PurgeScript)) {
  throw "Private data purge script missing at $PurgeScript"
}
Write-Host "Purging private / non-redistributable data from $AppDir ..."
& node $PurgeScript $AppDir
if ($LASTEXITCODE -ne 0) {
  throw "purge-private-data.mjs failed with exit code $LASTEXITCODE"
}

$LicenseSrc = Join-Path $RepoRoot 'LICENSE'
if (Test-Path $LicenseSrc) {
  Copy-Item -LiteralPath $LicenseSrc -Destination (Join-Path $PortableDir 'LICENSE') -Force
}

# 复制 AI Agent 定制说明书与零依赖校验脚本，便携版用户可直接让外部 Agent 热定制词库/场景/设置
foreach ($docFile in @('AGENTS.md', 'CLAUDE.md')) {
  $srcDoc = Join-Path $RepoRoot $docFile
  if (Test-Path $srcDoc) {
    Copy-Item -LiteralPath $srcDoc -Destination (Join-Path $PortableDir $docFile) -Force
  }
}

$AgentDocsSrc = Join-Path $RepoRoot 'docs\agent'
if (Test-Path $AgentDocsSrc) {
  $AgentDocsDst = Join-Path $PortableDir 'docs\agent'
  New-Item -ItemType Directory -Path $AgentDocsDst -Force | Out-Null
  Copy-Item -Path (Join-Path $AgentDocsSrc '*') -Destination $AgentDocsDst -Recurse -Force
}

$ValidatorSrc = Join-Path $RepoRoot 'scripts\validate-custom.mjs'
if (Test-Path $ValidatorSrc) {
  Copy-Item -LiteralPath $ValidatorSrc -Destination (Join-Path $PortableDir 'validate-custom.mjs') -Force
}

$GuideContent = @"
TypeScene（Windows 绿色便携版）
====================================

一、使用方法（无需安装 Node.js 或任何运行库）
1. 将整个压缩包解压到一个固定目录（不要直接在压缩包预览窗口里双击运行）。
2. 双击 TypeScene.exe，软件会自动启动本地静态服务并打开独立桌面窗口。
3. 下次打开默认直接回到你上次练习的模块；点击左上角 t_ 徽标或路径 /?welcome=1 可回到极简欢迎页。
4. 关闭窗口后，程序会在右下角系统托盘保留图标方便秒开；如需彻底退出，右键右下角系统托盘里的 TypeScene 图标 -> 点击「退出 TypeScene」。

二、用你自己的 AI Agent 定制 TypeScene（免编译热生效）
- 根目录自带给 AI Agent 看的说明书 AGENTS.md、CLAUDE.md、docs/agent/ 与校验脚本 validate-custom.mjs。
- 把整个解压目录交给你的 AI Agent（如 Claude Code / Cursor / Codex / Antigravity），直接说出需求（如“帮我配一本专业课词库”“把某件事写成 4 轮情景剧场”“帮我把默认配置改成夜间深炭护眼默写”），让它按 AGENTS.md 修改 app/ 里的 JSON 数据后刷新页面即可生效，无需重新编译。

三、学习数据保存说明
- 词书进度、生词本、情景素材本与护眼主题均保存在本地浏览器的存储空间（IndexedDB / localStorage）中，升级版本或重装前建议在「设置 -> 数据与备份」导出一次本地备份。

四、开源协议与致谢
- TypeScene 基于 zyronon/TypeWords (https://github.com/zyronon/TypeWords) 深度重构。
- 遵循 GNU GPL v3.0 开源协议发布，详见同目录 LICENSE 文件。
"@
[System.IO.File]::WriteAllText((Join-Path $PortableDir '使用说明.txt'), $GuideContent, [System.Text.Encoding]::UTF8)

Write-Host "Compressing $ZipPath ..."
Compress-Archive -Path $PortableDir -DestinationPath $ZipPath -Force

$exeSizeMB = [Math]::Round((Get-Item $ExePath).Length / 1KB, 1)
$zipSizeMB = [Math]::Round((Get-Item $ZipPath).Length / 1MB, 2)
Write-Host "Portable build complete: TypeScene.exe (${exeSizeMB} KB), TypeScene-win-portable.zip (${zipSizeMB} MB)"
