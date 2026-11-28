# Sr. Cifrão · refinamento da opção C

A revisão parte da arte 2D Premium escolhida por Pedro. A primeira malha tinha olhos pequenos na leitura à distância, bico curto, tufos com pontas repetidas e uma pose muito ereta. Os arquivos abaixo permitem avaliar a nova geometria com a referência no mesmo quadro. [Arte escolhida](../assets/concepts/sr-cifrao-c-premium.png) · [Primeira modelagem](revisao-p1.md).

| Arquivo | O que observar |
|---|---|
| [Comparativo de corpo inteiro](../assets/previews/premium-refinado/comparacao-premium.png) | Referência, primeiro 3D e 3D refinado na mesma escala visual. |
| [Comparativo do rosto](../assets/previews/premium-refinado/comparacao-rosto.png) | Olhos, pálpebras, sobrancelhas, óculos, sorriso, bochechas, tufos e cartola. |
| [Mestre Blender](../assets/blender/sr-cifrao-premium-r2.blend) | Modelo editável na pose de apresentação, com material, luz e câmera já posicionados. |
| [Render transparente](../assets/previews/premium-refinado/sr-cifrao-premium.png) · [Claro e escuro](../assets/previews/premium-refinado/premium-temas.png) | PNG RGBA de 1100 × 1100 px e prova dos dois temas. |
| [Quatro vistas](../assets/previews/premium-refinado/premium-turnaround.png) · [Expressões](../assets/previews/premium-refinado/premium-expressoes.png) · [Poses](../assets/previews/premium-refinado/premium-poses.png) | Revisão da leitura em outros ângulos e da deformação do rig. |
| [Dados de validação](../assets/blender/premium-r2-qa.json) | Inventário do mestre, morphs, pesos e exportação estrutural. |

## Mudanças na escultura

- **Rosto.** Ampliei a leitura da íris castanha e suavizei as pálpebras. Modelei mais volume nas bochechas, alonguei o bico superior com ponta arredondada e levantei os cantos do sorriso. Encurtei a parte inferior para destacar a curva do bico superior.
- **Acessórios e plumagem.** Baixei a armação de bronze e modelei tufos grisalhos em camadas, com estrias que acompanham o sentido das penas. A cartola ganhou copa mais curta, inclinação e variação de dourado fosco.
- **Corpo.** O perfil do pescoço faz a transição entre cabeça e gola. O casaco segue a curvatura do tronco, o debrum acompanha as lapelas e os pés têm três pontas palmadas. A pose combina a mão na direção da lapela com o braço da bengala mais afastado e os pés ligeiramente desencontrados.
- **Acabamento.** A trama do tecido e a microtextura de penas e madeira usam as coordenadas de repouso da malha, o que mantém o detalhe no lugar quando o rig deforma. O mestre e os renders Cycles incluem esse relevo. O GLB de inspeção mantém os valores PBR básicos.

## Reprodução

Execute os comandos na raiz do projeto com o Blender 5.3 e o PowerShell.

```powershell
$blender = 'C:/Program Files/Blender Foundation/Blender 5.3/blender.exe'
$scripts = './Sr-Cifrao-Starter/assets/blender/scripts'
$out = Join-Path $env:TEMP 'sr-cifrao-premium-r2'
& $blender --background --factory-startup --python-exit-code 1 --python "$scripts/construir_premium.py" -- --destino $out --renders tudo --amostras 40
& "$scripts/montar_pranchas.ps1" -RenderDir $out -OutputDir $out -Comparar
& $blender --background (Join-Path $out 'sr-cifrao-premium.blend') --python-exit-code 1 --python "$scripts/inspecionar_premium.py" -- --destino $out
```

## Verificação

- Reabri o mestre no Blender 5.3, validei os pesos de 31.218 vértices em 110 malhas articuladas e exercitei a saudação, a volta ao repouso e o IK da mão esquerda.
- Inspecionei o rosto em aproximação, o corpo nos dois temas e as vistas ortográficas. A curvatura refeita das lapelas eliminou as manchas do casaco na pose com a bengala.
- A prova de exportação estática contém uma skin, 14 morphs e os seis nós do contrato. O arquivo de teste mediu 2.531.624 bytes e 68.708 triângulos, acima da meta de 25 mil para a futura versão leve. O relevo de tecido e penas permanece disponível no mestre Blender.
