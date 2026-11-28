param(
    [Parameter(Mandatory)]
    [string]$RenderDir,
    [Parameter(Mandatory)]
    [string]$OutputDir,

    [switch]$Comparar
)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing.Common
[void][IO.Directory]::CreateDirectory($OutputDir)

function Get-Color([string]$Hex) {
    [Drawing.ColorTranslator]::FromHtml($Hex)
}

function Get-SubjectRect([Drawing.Bitmap]$Image) {
    $left = $Image.Width
    $top = $Image.Height
    $right = -1
    $bottom = -1
    for ($y = 0; $y -lt $Image.Height; $y += 3) {
        for ($x = 0; $x -lt $Image.Width; $x += 3) {
            if ($Image.GetPixel($x, $y).A -gt 140) {
                $left = [Math]::Min($left, $x)
                $top = [Math]::Min($top, $y)
                $right = [Math]::Max($right, $x)
                $bottom = [Math]::Max($bottom, $y)
            }
        }
    }
    if ($right -lt 0) { throw 'Imagem sem silhueta opaca.' }
    [Drawing.Rectangle]::FromLTRB(
        [Math]::Max(0, $left - 6), [Math]::Max(0, $top - 6),
        [Math]::Min($Image.Width, $right + 7), [Math]::Min($Image.Height, $bottom + 7)
    )
}

function New-Board([string]$Name, [array]$Panels, [int]$Columns, [int]$CellWidth, [int]$CellHeight) {
    $labelHeight = 36
    $gap = 14
    $rows = [int][Math]::Ceiling($Panels.Count / $Columns)
    $width = $Columns * $CellWidth + ($Columns - 1) * $gap
    $height = $rows * ($CellHeight + $labelHeight) + ($rows - 1) * $gap
    $board = [Drawing.Bitmap]::new($width, $height, [Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $draw = [Drawing.Graphics]::FromImage($board)
    $font = [Drawing.Font]::new('Segoe UI', 14, [Drawing.FontStyle]::Bold, [Drawing.GraphicsUnit]::Pixel)
    try {
        $draw.InterpolationMode = [Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
        $draw.TextRenderingHint = [Drawing.Text.TextRenderingHint]::AntiAliasGridFit
        for ($index = 0; $index -lt $Panels.Count; $index++) {
            $panel = $Panels[$index]
            $x = ($index % $Columns) * ($CellWidth + $gap)
            $y = [int][Math]::Floor($index / $Columns) * ($CellHeight + $labelHeight + $gap)
            $imagePath = if ($panel.Path) { $panel.Path } else { Join-Path $RenderDir $panel.File }
            $image = [Drawing.Bitmap]::new($imagePath)
            $ground = [Drawing.SolidBrush]::new((Get-Color $panel.Bg))
            $labelBg = [Drawing.SolidBrush]::new((Get-Color '#232526'))
            $labelFg = [Drawing.SolidBrush]::new((Get-Color '#F5EFE1'))
            try {
                $draw.FillRectangle($ground, $x, $y, $CellWidth, $CellHeight)
                $source = if ($panel.Crop) {
                    $panel.Crop
                } elseif ($panel.Tight) {
                    Get-SubjectRect $image
                } else {
                    [Drawing.Rectangle]::new(0, 0, $image.Width, $image.Height)
                }
                $padding = [int]$panel.Padding
                $scale = [Math]::Min(($CellWidth - 2 * $padding) / $source.Width,
                    ($CellHeight - 2 * $padding) / $source.Height)
                $imageWidth = [int]($source.Width * $scale)
                $imageHeight = [int]($source.Height * $scale)
                $rect = [Drawing.Rectangle]::new(
                    $x + [int](($CellWidth - $imageWidth) / 2),
                    $y + [int](($CellHeight - $imageHeight) / 2),
                    $imageWidth, $imageHeight
                )
                $draw.DrawImage($image, $rect, $source.X, $source.Y, $source.Width, $source.Height,
                    [Drawing.GraphicsUnit]::Pixel)
                $draw.FillRectangle($labelBg, $x, $y + $CellHeight, $CellWidth, $labelHeight)
                $draw.DrawString($panel.Label, $font, $labelFg, $x + 12, $y + $CellHeight + 8)
            } finally {
                $image.Dispose()
                $ground.Dispose()
                $labelBg.Dispose()
                $labelFg.Dispose()
            }
        }
        $board.Save((Join-Path $OutputDir $Name), [Drawing.Imaging.ImageFormat]::Png)
    } finally {
        $font.Dispose()
        $draw.Dispose()
        $board.Dispose()
    }
}

$light = '#F7F8FA'
$dark = '#15181E'
$studio = 'Transparent'

New-Board 'premium-turnaround.png' @(
    @{ File = 'vista-frente.png'; Label = 'Frente'; Bg = $studio }
    @{ File = 'vista-perfil.png'; Label = 'Perfil direito'; Bg = $studio }
    @{ File = 'vista-costas.png'; Label = 'Costas'; Bg = $studio }
    @{ File = 'vista-tres-quartos.png'; Label = 'Três quartos'; Bg = $studio }
) 4 380 380

New-Board 'premium-expressoes.png' @(
    @{ File = 'expressao-neutral.png'; Label = 'Neutro'; Bg = $studio }
    @{ File = 'expressao-happy.png'; Label = 'Feliz'; Bg = $studio }
    @{ File = 'expressao-thinking.png'; Label = 'Pensativo'; Bg = $studio }
    @{ File = 'expressao-surprise.png'; Label = 'Surpresa'; Bg = $studio }
    @{ File = 'expressao-worried.png'; Label = 'Preocupado'; Bg = $studio }
    @{ File = 'expressao-proud.png'; Label = 'Orgulho'; Bg = $studio }
    @{ File = 'expressao-listening.png'; Label = 'Escuta'; Bg = $studio }
    @{ File = 'expressao-explaining.png'; Label = 'Explicação'; Bg = $studio }
) 4 322 322

New-Board 'premium-poses.png' @(
    @{ File = 'pose-neutral.png'; Label = 'Repouso'; Bg = $studio }
    @{ File = 'pose-greeting.png'; Label = 'Saudação'; Bg = $studio }
    @{ File = 'pose-speaking.png'; Label = 'Fala'; Bg = $studio }
    @{ File = 'pose-wallet.png'; Label = 'Carteira e cédula'; Bg = $studio }
    @{ File = 'pose-coin.png'; Label = 'Moeda'; Bg = $studio }
    @{ File = 'pose-cane.png'; Label = 'Bengala'; Bg = $studio }
    @{ File = 'pose-walk.png'; Label = 'Caminhada'; Bg = $studio }
    @{ File = 'pose-dollar.png'; Label = 'Interação com cifrão'; Bg = $studio }
) 4 370 370

New-Board 'premium-temas.png' @(
    @{ File = 'sr-cifrao-premium.png'; Label = 'Tema claro'; Bg = $light }
    @{ File = 'sr-cifrao-premium.png'; Label = 'Tema escuro'; Bg = $dark }
) 2 570 570

if ($Comparar) {
    $assets = Split-Path (Split-Path $PSScriptRoot)
    $concept = Join-Path $assets 'concepts/sr-cifrao-c-premium.png'
    $previous = Join-Path $assets 'previews/premium/sr-cifrao-premium.png'
    $paper = '#E7E0D5'
    New-Board 'comparacao-premium.png' @(
        @{ Path = $concept; Label = 'Arte 2D · opção C'; Bg = $paper; Tight = $true; Padding = 23 }
        @{ Path = $previous; Label = 'Primeiro modelo 3D'; Bg = $paper; Tight = $true; Padding = 23 }
        @{ File = 'sr-cifrao-premium.png'; Label = 'Modelo 3D refinado'; Bg = $paper; Tight = $true; Padding = 23 }
    ) 3 380 580

    New-Board 'comparacao-rosto.png' @(
        @{
            Path = $concept
            Label = 'Arte 2D · opção C'
            Bg = $paper
            Crop = [Drawing.Rectangle]::new(326, 126, 486, 505)
            Padding = 10
        }
        @{ File = 'retrato-premium.png'; Label = 'Rosto 3D refinado'; Bg = $paper; Padding = 10 }
    ) 2 515 515
}
