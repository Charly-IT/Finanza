# Publie une version de Finanza, à jour partout.
# Usage : powershell -ExecutionPolicy Bypass -File outils\publier.ps1 -Version 0.3.0
# Avant : écris notes\<version>.md (ce qui change, en quelques lignes).
# Le script : met __version__ à jour, refait CHANGELOG.md, lance le garde-fou et les tests, enregistre,
# envoie sur GitHub puis envoie l'étiquette vX.Y.Z. GitHub fabrique l'installateur et le publie dans Releases.
# -Essai : seuls les comptes qui reçoivent les versions d'essai la voient. -PourTous, ensuite, ouvre cette même version à tout le monde.
param([Parameter(Mandatory = $true)][string]$Version, [switch]$Essai, [switch]$PourTous)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
if ($Version -notmatch '^\d+\.\d+\.\d+$') { throw "Version attendue sous la forme 0.3.0" }
if ($PourTous) {
    gh release edit "v$Version" --prerelease=false --latest; if ($LASTEXITCODE) { throw "GitHub" }
    Write-Host "Version $Version ouverte à tout le monde."; exit
}
if (-not (Test-Path "notes\$Version.md")) { throw "Écris d'abord notes\$Version.md" }
if (git tag --list "v$Version") { throw "La version $Version est déjà publiée." }
if ((git branch --show-current) -ne "main") { throw "Passe sur la branche main." }
$py = if (Test-Path ".venv\Scripts\python.exe") { ".venv\Scripts\python.exe" } else { "python" }

# Seules la version et ses notes s'enregistrent ici : le reste doit déjà l'être, sinon un fichier modifié pendant les tests partirait sans avoir été essayé.
function Assert-Propre {
    $autres = git status --porcelain | Where-Object { $_ -notmatch 'src/finanza/__init__\.py$|CHANGELOG\.md$|notes/' }
    if ($autres) { throw "Modifications non enregistrées, rien n'est publié : $($autres -join ' ; ')" }
}
Assert-Propre

$init = "src\finanza\__init__.py"
$txt = [IO.File]::ReadAllText((Join-Path $root $init))
[IO.File]::WriteAllText((Join-Path $root $init), ($txt -replace '__version__ = ".+?"', "__version__ = `"$Version`""))
& $py outils\journal.py; if ($LASTEXITCODE) { throw "CHANGELOG" }
& $py outils\garde.py; if ($LASTEXITCODE) { throw "Garde-fou" }
$tmp = Join-Path ([IO.Path]::GetTempPath()) "finanza-publier-$PID"
& $py -m pytest -q -p no:cacheprovider --basetemp $tmp tests; $code = $LASTEXITCODE
Remove-Item -Recurse -Force $tmp -ErrorAction SilentlyContinue
if ($code) { throw "Tests en échec : rien n'est publié." }

Assert-Propre
git add -A
git diff --cached --quiet
if ($LASTEXITCODE -or $Essai) {                                       # tout peut être déjà enregistré ; « (essai) » se lit dans release.yml
    git commit -q --allow-empty -m "$Version$(if ($Essai) { " (essai)" }) : $((Get-Content "notes\$Version.md" -TotalCount 1 -Encoding UTF8).Trim())"
    if ($LASTEXITCODE) { throw "Commit" }
}
git push -q; if ($LASTEXITCODE) { throw "Push" }
git tag "v$Version"; git push -q origin "v$Version"; if ($LASTEXITCODE) { throw "Étiquette" }
Write-Host "Version $Version envoyée. GitHub fabrique l'installateur (5 min environ) :"
Write-Host "https://github.com/Charly-IT/Finanza/actions"
