param(
    [string]$Python = 'python',
    [string]$DistPath = (Join-Path $PSScriptRoot 'dist/conta-certa')
)

$ErrorActionPreference = 'Stop'
$buildPath = Join-Path $PSScriptRoot 'build'
$entryPoint = Join-Path $PSScriptRoot 'iniciar.py'
$localDependencies = Join-Path $PSScriptRoot '.deps'

$originalPythonPath = $env:PYTHONPATH
$originalPyInstallerConfig = $env:PYINSTALLER_CONFIG_DIR
$originalPath = $env:PATH
$pythonExe = (Get-Command -Name $Python -CommandType Application -ErrorAction Stop).Source
try {
    if (Test-Path -LiteralPath $localDependencies -PathType Container) {
        $env:PYTHONPATH = @($localDependencies, $originalPythonPath).Where({ $_ }) -join [IO.Path]::PathSeparator
    }
    $env:PYINSTALLER_CONFIG_DIR = Join-Path $buildPath 'cache'
    # Analisar somente DLLs do Python e do Windows. O PATH do terminal pode
    # incluir copias de ICU incompatíveis com a distribuicao do Qt.
    $env:PATH = @((Split-Path -Parent $pythonExe), (Join-Path $env:SystemRoot 'System32'), $env:SystemRoot) -join [IO.Path]::PathSeparator

    & $pythonExe -m PyInstaller --clean --noconfirm --onedir --windowed --exclude-module numpy --name ControleFinanceiro `
        --icon "$(Join-Path $PSScriptRoot 'controle_financeiro/assets/conta-certa.ico')" `
        --add-data "$(Join-Path $PSScriptRoot 'controle_financeiro/assets'):controle_financeiro/assets" `
        --distpath $distPath --workpath $buildPath --specpath $buildPath $entryPoint
    if ($LASTEXITCODE -ne 0) {
        throw "O PyInstaller encerrou com codigo $LASTEXITCODE."
    }
} finally {
    $env:PYTHONPATH = $originalPythonPath
    $env:PYINSTALLER_CONFIG_DIR = $originalPyInstallerConfig
    $env:PATH = $originalPath
}
