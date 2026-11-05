param(
  [string]$SourceDir = "D:\Sherlock\src",
  [string]$TargetDir = "D:\Sherlock\public\src"
)

$files = @("app.js", "artifactStore.js", "auth.js", "chronosImportOverlay.js", "chronosOperationOverlay.js", "config.js", "consoleLayout.js", "dashboardSync.js", "firebaseClient.js", "navigation.js", "styles.css", "tiers.js", "ui.js", "uploader.js", "index.html")

foreach ($file in $files) {
  $src = Join-Path $SourceDir $file
  $dst = Join-Path $TargetDir $file
  if (Test-Path $src) {
    Copy-Item -Path $src -Destination $dst -Force
    $srcHash = (Get-FileHash -Path $src -Algorithm SHA256).Hash
    $dstHash = (Get-FileHash -Path $dst -Algorithm SHA256).Hash
    if ($srcHash -eq $dstHash) {
      Write-Host "OK $file"
    } else {
      Write-Host "MISMATCH $file"
    }
  } else {
    Write-Host "MISSING $src"
  }
}
