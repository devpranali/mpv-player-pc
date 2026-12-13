<#
 Run the prebuilt mpv from dev\mpv with the toonplayer config folder.
   powershell -File toonplayer\dev\run.ps1 "C:\path\video.mp4" [extra mpv args]
 First time: python toonplayer\tools\gen_shaders.py
#>
param([Parameter(ValueFromRemainingArguments = $true)] $Rest)
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$mpv = Join-Path $here "mpv\mpv.exe"
$cfg = Join-Path (Split-Path -Parent $here) "portable_config"
if (-not (Test-Path $mpv)) { Write-Error "mpv.exe not found at $mpv (see README: Development)"; exit 1 }
if (-not (Test-Path (Join-Path $cfg "filters_manifest.json"))) {
    python (Join-Path (Split-Path -Parent $here) "tools\gen_shaders.py")
}
& $mpv "--config-dir=$cfg" @Rest
