[CmdletBinding()]
param(
    [string]$Base,
    [string]$Origem,
    [string]$DiretorioInstalacao = (Join-Path $env:LOCALAPPDATA 'Programs\ControleFinanceiro'),
    [string]$DiretorioMenuIniciar = [Environment]::GetFolderPath('Programs', 'DoNotVerify'),
    [string]$DiretorioInicializacao = [Environment]::GetFolderPath('Startup', 'DoNotVerify')
)

$ErrorActionPreference = 'Stop'
if (!$PSBoundParameters.ContainsKey('Origem')) { $Origem = Join-Path $PSScriptRoot 'dist\painel-financeiro\ControleFinanceiro' }
$nomeExe = 'ControleFinanceiro.exe'
$nomeAtalho = 'Controle Financeiro Pessoal.lnk'

function Caminho-Absoluto([string]$Caminho) {
    if ([string]::IsNullOrWhiteSpace($Caminho)) { throw 'Informe um caminho do Windows.' }
    return $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Caminho)
}

function Esta-Dentro([string]$Caminho, [string]$Diretorio) {
    $prefixo = $Diretorio.TrimEnd('\') + '\'
    return $Caminho.StartsWith($prefixo, [StringComparison]::OrdinalIgnoreCase)
}

function Confirmar-Subdiretorio([string]$Caminho, [string]$Raiz) {
    $raizReal = (Get-Item -LiteralPath $Raiz).FullName
    $caminhoReal = (Get-Item -LiteralPath $Caminho).FullName
    if (!(Esta-Dentro $caminhoReal $raizReal)) { throw 'O destino saiu da pasta de versões.' }
    foreach ($item in @($raizReal, $caminhoReal)) {
        if ((Get-Item -LiteralPath $item).Attributes -band [IO.FileAttributes]::ReparsePoint) {
            throw 'A pasta de versões e suas versões devem ser diretórios locais comuns.'
        }
    }
}

function Ler-Pacote([string]$Pasta) {
    $raiz = (Get-Item -LiteralPath $Pasta).FullName.TrimEnd('\')
    $pastas = [Collections.Generic.Stack[string]]::new()
    $pastas.Push($raiz)
    $arquivos = while ($pastas.Count -gt 0) {
        $diretorio = Get-Item -LiteralPath ($pastas.Pop())
        if ($diretorio.Attributes -band [IO.FileAttributes]::ReparsePoint) {
            throw 'O pacote contém uma pasta vinculada.'
        }
        foreach ($item in Get-ChildItem -LiteralPath $diretorio.FullName -Force) {
            if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
                throw 'O pacote contém um arquivo ou pasta vinculada.'
            }
            if ($item.PSIsContainer) {
                $pastas.Push($item.FullName)
            } else {
                [PSCustomObject]@{
                    Caminho = $item.FullName
                    Relativo = $item.FullName.Substring($raiz.Length + 1)
                    Hash = (Get-FileHash -LiteralPath $item.FullName -Algorithm SHA256).Hash
                }
            }
        }
    }
    $ordenados = @($arquivos | Sort-Object -Property Relativo)
    $manifesto = ($ordenados | ForEach-Object { $_.Hash + ' ' + $_.Relativo }) -join "`n"
    $sha256 = [Security.Cryptography.SHA256]::Create()
    try {
        $hash = $sha256.ComputeHash([Text.Encoding]::UTF8.GetBytes($manifesto))
        return [PSCustomObject]@{ Arquivos = $ordenados; Hash = ([BitConverter]::ToString($hash) -replace '-') }
    } finally {
        $sha256.Dispose()
    }
}

function Confirmar-Executavel([string]$Caminho) {
    $leitor = [IO.BinaryReader]::new([IO.File]::OpenRead($Caminho))
    try {
        if ($leitor.BaseStream.Length -lt 64 -or $leitor.ReadUInt16() -ne 0x5A4D) {
            throw 'O pacote não contém um executável Windows válido.'
        }
        $leitor.BaseStream.Position = 60
        $posicao = $leitor.ReadInt32()
        if ($posicao -lt 64 -or $posicao -gt ($leitor.BaseStream.Length - 4)) {
            throw 'O executável do pacote está incompleto.'
        }
        $leitor.BaseStream.Position = $posicao
        if ($leitor.ReadUInt32() -ne 0x00004550) { throw 'Assinatura do executável inválida.' }
    } finally {
        $leitor.Dispose()
    }
}

function Tem-AtalhoDaInstalacao($Atalho, [string]$Versoes) {
    if ($null -eq $Atalho -or !$Atalho.TargetPath) { return $false }
    $alvo = Caminho-Absoluto $Atalho.TargetPath
    $pasta = Split-Path -Parent $alvo
    return (Split-Path -Leaf $alvo) -eq $nomeExe -and
        (Split-Path -Parent $pasta) -eq $Versoes -and (Split-Path -Leaf $pasta) -match '^[a-f0-9]{16}(?:-[a-f0-9]{8})?$'
}

function Preparar-Atalho($Shell, [string]$Caminho, [string]$Executavel, [string]$Argumentos) {
    $pasta = Split-Path -Parent $Caminho
    [void][IO.Directory]::CreateDirectory($pasta)
    $temporario = Join-Path $pasta ('.instalacao-' + [guid]::NewGuid().ToString('N') + '.lnk')
    try {
        $atalho = $Shell.CreateShortcut($temporario)
        $atalho.TargetPath = $Executavel
        $atalho.Arguments = $Argumentos
        $atalho.WorkingDirectory = Split-Path -Parent $Executavel
        $atalho.Description = 'Controle Financeiro Pessoal'
        $atalho.Save()
        $conferido = $Shell.CreateShortcut($temporario)
        if (![IO.File]::Exists($temporario) -or $conferido.TargetPath -ne $Executavel -or
            $conferido.Arguments -ne $Argumentos -or $conferido.WorkingDirectory -ne $atalho.WorkingDirectory) {
            throw 'O Windows não gravou o atalho como esperado.'
        }
        return [PSCustomObject]@{ Caminho = $Caminho; Temporario = $temporario; Anterior = "$temporario.bak"; Publicado = $false }
    } catch {
        [IO.File]::Delete($temporario)
        throw
    }
}

$fonte = Caminho-Absoluto $Origem
$raizInstalacao = Caminho-Absoluto $DiretorioInstalacao
$menu = Join-Path (Caminho-Absoluto $DiretorioMenuIniciar) $nomeAtalho
$startup = Join-Path (Caminho-Absoluto $DiretorioInicializacao) $nomeAtalho
if ($menu -eq $startup) { throw 'As pastas do Menu Iniciar e da inicialização devem ser diferentes.' }
if ($fonte -eq $raizInstalacao -or (Esta-Dentro $fonte $raizInstalacao) -or (Esta-Dentro $raizInstalacao $fonte)) {
    throw 'Escolha pastas separadas para o pacote e a instalação.'
}
foreach ($arquivo in @($nomeExe, '_internal\base_library.zip', '_internal\Qt6Core.dll',
        '_internal\PySide6\QtCore.pyd', '_internal\PySide6\plugins\platforms\qwindows.dll')) {
    if (!(Test-Path -LiteralPath (Join-Path $fonte $arquivo) -PathType Leaf)) {
        throw "Pacote incompleto. Arquivo ausente: $arquivo"
    }
}
Confirmar-Executavel (Join-Path $fonte $nomeExe)
$pacote = Ler-Pacote $fonte

$versoes = Join-Path $raizInstalacao 'versoes'
[void][IO.Directory]::CreateDirectory($versoes)
$lock = [IO.File]::Open((Join-Path $raizInstalacao '.instalacao.lock'), 'OpenOrCreate', 'ReadWrite', 'None')
$preparacao = $null
$alteracoes = [Collections.Generic.List[object]]::new()
$publicacaoCompleta = $false
try {
    $shell = New-Object -ComObject WScript.Shell
    $menuAnterior = if ([IO.File]::Exists($menu)) { $shell.CreateShortcut($menu) }
    $startupAnterior = if ([IO.File]::Exists($startup)) { $shell.CreateShortcut($startup) }
    if ($null -ne $menuAnterior -and !(Tem-AtalhoDaInstalacao $menuAnterior $versoes)) {
        throw 'Já existe um atalho com esse nome no Menu Iniciar que pertence a outra instalação.'
    }
    $startupDestaInstalacao = Tem-AtalhoDaInstalacao $startupAnterior $versoes

    $baseExplicita = $PSBoundParameters.ContainsKey('Base')
    $argumentos = ''
    if ($baseExplicita) {
        $caminhoBase = Caminho-Absoluto $Base
        if ([IO.Path]::GetExtension($caminhoBase) -ne '.xlsx' -or $caminhoBase.Contains('"')) {
            throw 'A base indicada deve ter extensão .xlsx.'
        }
        $argumentos = '--base "' + $caminhoBase + '"'
    } elseif ($null -ne $menuAnterior) {
        $argumentos = $menuAnterior.Arguments
    } elseif ($startupDestaInstalacao) {
        $argumentos = $startupAnterior.Arguments
    } else {
        $baseDoPacote = Join-Path $PSScriptRoot 'dados\Controle Financeiro.xlsx'
        if ([IO.File]::Exists($baseDoPacote)) { $argumentos = '--base "' + $baseDoPacote + '"' }
    }

    $prefixoVersao = $pacote.Hash.Substring(0, 16)
    $versao = $null
    $referencia = if ($null -ne $menuAnterior) { $menuAnterior } elseif ($startupDestaInstalacao) { $startupAnterior }
    if ($null -ne $referencia) {
        $pastaAnterior = Split-Path -Parent $referencia.TargetPath
        if ((Split-Path -Leaf $pastaAnterior).StartsWith($prefixoVersao, [StringComparison]::OrdinalIgnoreCase) -and
            [IO.Directory]::Exists($pastaAnterior)) {
            Confirmar-Subdiretorio $pastaAnterior $versoes
            if ((Ler-Pacote $pastaAnterior).Hash -eq $pacote.Hash) { $versao = $pastaAnterior }
        }
    }
    if (!$versao) {
        $sufixo = [guid]::NewGuid().ToString('N').Substring(0, 8)
        $preparacao = Join-Path $versoes "$prefixoVersao-$sufixo"
        [void][IO.Directory]::CreateDirectory($preparacao)
        Confirmar-Subdiretorio $preparacao $versoes
        foreach ($arquivo in $pacote.Arquivos) {
            $destino = Join-Path $preparacao $arquivo.Relativo
            [void][IO.Directory]::CreateDirectory((Split-Path -Parent $destino))
            [IO.File]::Copy($arquivo.Caminho, $destino)
        }
        if ((Ler-Pacote $preparacao).Hash -ne $pacote.Hash) { throw 'A cópia do pacote falhou na conferência de integridade.' }
        $versao = $preparacao
        $preparacao = $null
    }

    $executavel = Join-Path $versao $nomeExe
    $alteracoes.Add((Preparar-Atalho $shell $menu $executavel $argumentos))
    if ($startupDestaInstalacao) {
        $argumentosStartup = if ($baseExplicita) { $argumentos } else { $startupAnterior.Arguments }
        $alteracoes.Add((Preparar-Atalho $shell $startup $executavel $argumentosStartup))
    }
    foreach ($alteracao in $alteracoes) {
        if ([IO.File]::Exists($alteracao.Caminho)) {
            [IO.File]::Replace($alteracao.Temporario, $alteracao.Caminho, $alteracao.Anterior)
        } else {
            [IO.File]::Move($alteracao.Temporario, $alteracao.Caminho)
        }
        $alteracao.Publicado = $true
    }
    $publicacaoCompleta = $true
} catch {
    for ($i = $alteracoes.Count - 1; $i -ge 0; $i--) {
        $alteracao = $alteracoes[$i]
        if (!$alteracao.Publicado) { continue }
        try {
            if ([IO.File]::Exists($alteracao.Anterior)) {
                [IO.File]::Replace($alteracao.Anterior, $alteracao.Caminho, [NullString]::Value)
            } else {
                [IO.File]::Delete($alteracao.Caminho)
            }
        } catch {
            Write-Warning "Falha ao restaurar o atalho em $($alteracao.Caminho). Cópia anterior em $($alteracao.Anterior)."
        }
    }
    throw
} finally {
    try {
        foreach ($alteracao in $alteracoes) {
            [IO.File]::Delete($alteracao.Temporario)
            if ($publicacaoCompleta) { [IO.File]::Delete($alteracao.Anterior) }
        }
        if ($preparacao -and [IO.Directory]::Exists($preparacao)) {
            Confirmar-Subdiretorio $preparacao $versoes
            Remove-Item -LiteralPath $preparacao -Recurse -Force
        }
    } finally {
        $lock.Dispose()
    }
}
Write-Host 'Controle Financeiro Pessoal instalado. Abra pelo Menu Iniciar.'
