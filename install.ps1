[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)]
    [ValidateSet("codex","claude","antigravity","cursor","generic","all")]
    [string]$Target,
    [ValidateSet("local","gdrive")][string]$Backend,
    [string]$HomeDir,
    [string]$Workspace,
    [string]$AgentConfigHome,
    [string]$Vault,
    [string]$GDriveRootId,
    [switch]$BootstrapGDrive
)
$ErrorActionPreference = "Stop"
foreach ($name in @("Workspace","AgentConfigHome","HomeDir","Vault","GDriveRootId")) {
    if ($PSBoundParameters.ContainsKey($name) -and [string]::IsNullOrWhiteSpace($PSBoundParameters[$name])) {
        throw "-$name must not be blank."
    }
}
$cli = Join-Path $PSScriptRoot "scripts\brain_os.py"
$py = $null
foreach ($candidate in @("python", "py", "python3")) {
    $command = Get-Command $candidate -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($command -and $command.Source -notmatch '\\Microsoft\\WindowsApps\\') {
        & $command.Source -c "import sys; sys.exit(0 if sys.version_info >= (3,9) else 1)"
        if ($LASTEXITCODE -eq 0) { $py = $command.Source; break }
    }
}
if (!$py) { throw "Install Python 3.9 or newer and add it to PATH." }
$base = @("-B",$cli)
if ($HomeDir) { $base += @("--home",$HomeDir) }
$options = @("install","--target",$Target)
if ($Backend) { $options += @("--backend",$Backend) }
if ($Workspace) { $options += @("--workspace",$Workspace) }
if ($AgentConfigHome) { $options += @("--agent-config-home",$AgentConfigHome) }
if ($Vault) { $options += @("--vault",$Vault) }
if ($GDriveRootId) { $options += @("--gdrive-root-id",$GDriveRootId) }
if ($BootstrapGDrive) { $options += "--bootstrap-gdrive" }
& $py @base @options
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$health = @("doctor")
if ($Workspace) { $health += @("--workspace",$Workspace) }
& $py @base @health
exit $LASTEXITCODE
