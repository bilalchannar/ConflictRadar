$ErrorActionPreference = "Stop"

Get-ChildItem Env: |
  Where-Object { $_.Name -match "^GIT_CONFIG_" } |
  ForEach-Object { Remove-Item "Env:$($_.Name)" }

$projectRoot = Split-Path -Parent $PSScriptRoot
$mirrorRoot = Join-Path $projectRoot "repositories\github"
$repositories = @(
  [pscustomobject]@{
    Name = "pallets/flask"
    Url = "https://github.com/pallets/flask.git"
    Path = "pallets-flask.git"
  },
  [pscustomobject]@{
    Name = "fastapi/fastapi"
    Url = "https://github.com/fastapi/fastapi.git"
    Path = "fastapi-fastapi.git"
  },
  [pscustomobject]@{
    Name = "encode/httpx"
    Url = "https://github.com/encode/httpx.git"
    Path = "encode-httpx.git"
  },
  [pscustomobject]@{
    Name = "psf/requests"
    Url = "https://github.com/psf/requests.git"
    Path = "psf-requests.git"
  }
)

New-Item -ItemType Directory -Force -Path $mirrorRoot | Out-Null

foreach ($repository in $repositories) {
  $mirrorPath = Join-Path $mirrorRoot $repository.Path

  if (Test-Path $mirrorPath) {
    $origin = (& git "--git-dir=$mirrorPath" remote get-url origin)
    if ($LASTEXITCODE -ne 0 -or $origin.Trim() -ne $repository.Url) {
      throw "Existing mirror for $($repository.Name) has an unexpected origin. It was not changed."
    }
    & git "--git-dir=$mirrorPath" remote update --prune
  }
  else {
    & git clone --mirror $repository.Url $mirrorPath
  }

  if ($LASTEXITCODE -ne 0) {
    throw "Git could not clone or update $($repository.Name)."
  }

  $isBare = (& git "--git-dir=$mirrorPath" rev-parse --is-bare-repository)
  $branchCount = @(& git "--git-dir=$mirrorPath" for-each-ref "--format=%(refname)" refs/heads).Count
  if ($LASTEXITCODE -ne 0 -or $isBare.Trim() -ne "true" -or $branchCount -lt 2) {
    throw "The mirror for $($repository.Name) failed its bare-repository or branch check."
  }

  Write-Output "$($repository.Name): verified bare mirror with $branchCount branches"
}
