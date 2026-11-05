param(
    [string]$zipPath,
    [string]$outDir
)

Add-Type -AssemblyName System.IO.Compression.FileSystem
try {
    $zip = [System.IO.Compression.ZipFile]::OpenRead($zipPath)
    
    # Try single conversations.json first
    $entry = $zip.Entries | Where-Object { $_.Name -eq 'conversations.json' } | Select-Object -First 1
    if ($entry) {
        $sr = New-Object System.IO.StreamReader($entry.Open())
        $content = $sr.ReadToEnd()
        $sr.Close()
        $content | Out-File -FilePath "$outDir\conversations.json" -Encoding UTF8 -NoNewline
        Write-Host "EXTRACTED_SINGLE:$($content.Length)"
    } else {
        # Try split files: conversations-000.json, conversations-001.json, etc.
        $splitEntries = $zip.Entries | Where-Object { $_.Name -like 'conversations-*.json' } | Sort-Object FullName
        if ($splitEntries) {
            $all = @()
            foreach ($se in $splitEntries) {
                $sr = New-Object System.IO.StreamReader($se.Open())
                $json = $sr.ReadToEnd()
                $sr.Close()
                $parsed = $json | ConvertFrom-Json
                if ($parsed -is [array]) { $all += $parsed }
                Write-Host "SPLIT_FILE:$($se.Name) entries:$($parsed.Count)"
            }
            $all | ConvertTo-Json -Depth 100 | Out-File -FilePath "$outDir\conversations.json" -Encoding UTF8
            Write-Host "EXTRACTED_SPLIT:$($all.Count)"
        } else {
            Write-Host "NOT_FOUND"
            $zip.Entries | Select-Object -First 30 -ExpandProperty FullName
        }
    }
    $zip.Dispose()
} catch {
    Write-Host "ERROR:$($_.Exception.Message)"
}
