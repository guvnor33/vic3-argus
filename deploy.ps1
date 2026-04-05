# deploy.ps1
# Copies the mod from the development directory to the Victoria 3 mod folder,
# and re-encodes all .txt and .yml files with UTF-8 BOM (required by the game).
#
# Run from any directory:
#   powershell -ExecutionPolicy Bypass -File G:\claude\vic3-argus\deploy.ps1

$source = "G:\claude\vic3-argus\mod"
$dest   = "F:\Users\dave\Documents\Paradox Interactive\Victoria 3\mod\vic3_argus"

# Create destination if it doesn't exist yet.
if (-not (Test-Path $dest)) {
    New-Item -ItemType Directory -Path $dest -Force | Out-Null
    Write-Host "Created: $dest"
}

# Copy all mod files.
Write-Host "Copying mod files..."
Copy-Item -Path "$source\*" -Destination $dest -Recurse -Force
Write-Host "  Done."

# Re-encode every .txt and .yml with UTF-8 BOM.
# The game rejects files saved as plain UTF-8 (no BOM).
Write-Host "Re-encoding files with UTF-8 BOM..."
$utf8bom = New-Object System.Text.UTF8Encoding $true
Get-ChildItem -Path $dest -Recurse -Include "*.txt", "*.yml" | ForEach-Object {
    $content = Get-Content $_.FullName -Raw -Encoding UTF8
    [System.IO.File]::WriteAllText($_.FullName, $content, $utf8bom)
    Write-Host "  $($_.FullName.Replace($dest, ''))"
}

Write-Host ""
Write-Host "Deploy complete. Restart the game to pick up journal entry / on_actions changes."
