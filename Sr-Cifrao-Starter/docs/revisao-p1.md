# Sr. Cifrão · P1 Premium

Este relatório registra a primeira modelagem. A versão atual para avaliação está na [revisão Premium R2](revisao-premium-r2.md).

Pedro escolheu a direção **C — Premium**. O modelo preserva a silhueta esguia, os tufos grisalhos varridos para trás, a cartola dourada com faixa grafite, os óculos ovais, a gravata-borboleta escura e o casaco estruturado com debrum. Os materiais PBR estão na cena e usam a mesma cor nos dois temas. [Conceito escolhido](../assets/concepts/sr-cifrao-c-premium.png) · [Procedência](../assets/LICENSES.md).

## Modelo e pranchas

| Arquivo | Conteúdo |
|---|---|
| [sr-cifrao-premium.blend](../assets/blender/sr-cifrao-premium.blend) | Mestre em repouso. Inclui malhas editáveis, armature, shape keys, materiais, acessórios, câmera ortográfica e iluminação de inspeção. |
| [Render principal](../assets/previews/premium/sr-cifrao-premium.png) | Pose de bengala com o cifrão destacado. PNG RGBA de 900 × 900, adequado à avaliação como fallback estático. |
| [Turnaround](../assets/previews/premium/premium-turnaround.png) | Frente, perfil direito, costas e três quartos. Mesma geometria, pose, câmera ortográfica e escala. O cifrão fica fora dessas quatro projeções para liberar o contorno do corpo. |
| [Expressões](../assets/previews/premium/premium-expressoes.png) | Neutro, feliz, pensativo, surpresa, preocupado, orgulho, escuta e explicação. |
| [Poses](../assets/previews/premium/premium-poses.png) | Repouso, saudação, fala, carteira e cédula, moeda, bengala, caminhada e interação com o cifrão. São quadros de inspeção estáticos. |
| [Claro e escuro](../assets/previews/premium/premium-temas.png) | O mesmo render composto sobre `#F7F8FA` e `#15181E`. |
| [Dados de validação](../assets/blender/premium-qa.json) | Dimensões, triângulos, vínculos, alvos faciais e inspeção estrutural do GLB de teste. |

O mestre tem unidades em metros, Z para cima e frente em −Y. A altura de referência é de aproximadamente 1,53 m com cartola. O bico inferior e o superior são malhas independentes. Os contatos ficam nas mãos, e o cifrão fica em seu próprio nó sob `AvatarRoot`.

## Como editar o rig

Ative os overlays da viewport e entre no modo Pose com o armature selecionado. Os ossos de deformação controlam tronco, braços, pernas, cabeça, olhos e mandíbula. As mangas e os membros têm pesos nas transições das juntas. O mestre abre com FK, e há quatro cadeias opcionais IK para as mãos e os pés. Para trabalhar em IK, aumente a influência da restrição `IK · 2 ossos` no antebraço ou na canela e use o respectivo controlador `IK_Hand` ou `IK_Foot`, com o polo do cotovelo ou do joelho.

| Função | Controles |
|---|---|
| Bico e fala | `viseme_A`–`viseme_H` e `viseme_X`. X é a forma neutra. Conduza a boca pelos visemas durante a fala. A mandíbula continua disponível para pose manual. |
| Expressão | `blink_L` e `blink_R` fecham separadamente as pálpebras. `smile` altera os cantos do bico e as bochechas. `brow_up` e `brow_down` deformam as sobrancelhas. |
| Mãos | `grip` nas duas mãos regula a pegada. `Socket_Cane`, `Socket_Coin` e `Socket_Banknote` ficam na mão direita. `Socket_Wallet` fica na mão esquerda. |
| Acessórios | `Cane`, `Coin` e `Banknote` seguem seus encaixes. `WalletHinge` abre a carteira em torno da base. `DollarSign` pode ser movido e girado independentemente. |

Os presets de inspeção são reproduzíveis por `apply_pose(rig, name)`, em [premium_rig.py](../assets/blender/scripts/premium_rig.py).

## Reprodução e validação

Na raiz de Controle Financeiro, execute em PowerShell com o Blender 5.3. Os arquivos são gerados em uma pasta de trabalho temporária. O script de inspeção reabre o mestre, valida os pesos e os alvos e escreve um GLB para conferência estrutural. [Manual do exportador glTF do Blender](https://docs.blender.org/manual/en/5.3/addons/scene_gltf2.html).

```powershell
$blender = 'C:/Program Files/Blender Foundation/Blender 5.3/blender.exe'
$scripts = './Sr-Cifrao-Starter/assets/blender/scripts'
$out = Join-Path $env:TEMP 'sr-cifrao-premium-p1'
& $blender --background --factory-startup --python-exit-code 1 --python "$scripts/construir_premium.py" -- --destino $out --renders tudo --amostras 36
& $blender --background (Join-Path $out 'sr-cifrao-premium.blend') --python-exit-code 1 --python "$scripts/inspecionar_premium.py" -- --destino $out
& "$scripts/montar_pranchas.ps1" -RenderDir $out -OutputDir $out
```

| Verificação no Blender 5.3.0 | Resultado observado |
|---|---|
| Geometria e pesos | 127 malhas e 47.916 triângulos avaliados no mestre, incluindo acessórios. As 108 malhas ligadas ao armature têm 18.214 vértices ponderados, todos com soma de pesos 1 e até quatro influências. |
| Rig e expressão | 29 ossos, dos quais 21 deformam e oito são controles ou polos IK. Os quatro membros responderam aos controles. Os 14 morphs estão presentes, com X neutro e deslocamento medido nos outros 13. A saudação moveu o encaixe da mão livre em 0,51 m, e o retorno ao neutro restaurou a posição sem mover o cifrão. |
| Prova visual | Os renders em quatro ângulos e nos dois temas foram inspecionados. Após ajustar a folga do casaco, a prova de costas manteve o contorno e a saída da cauda. A prancha facial enquadra a cabeça com um corte intencional nos ombros. |
| Prova glTF | O GLB estático tem 44.660 triângulos, 145 primitivas, 20 materiais, uma skin, os seis nós do contrato e os 14 morphs. O arquivo mediu 1.715.056 bytes. |

O GLB dessa sonda transporta malha, skin, materiais, nós de acessórios e morphs. Os clipes, os perfis lite e full, a medição de FPS e a demo correspondem às etapas seguintes. Antes de preparar o lite, será preciso reduzir a geometria e agrupar peças compatíveis para diminuir o custo de renderização, mantendo os nós e morphs do contrato. [Plano de fases](plano-de-implementacao.md).
