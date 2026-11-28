# Relatório de ambiente do Sr. Cifrão

**P0 · 27/11/2026 · Windows do projeto**

A raiz de trabalho é `C:\Users\Pedro\Desktop\CONTROLE FINANCAEIRO`, onde ficam `iniciar.py`, `requirements.txt` e o pacote `controle_financeiro/`. O kit extraído e a futura demo ficam em `Sr-Cifrao-Starter/`. `git rev-parse --show-toplevel` retornou `not a git repository` nesta pasta. A inspeção do aplicativo foi feita por leitura de código. As sondas não inicializaram o Conta Certa, não abriram planilhas, não leram credenciais nem chamaram o Gemini.

## Inventário

| Item | Resultado observado |
|---|---|
| Sistema | Windows x64, versão registrada 26H2, build `26300.10075`. |
| CPU e RAM | AMD Ryzen 9 7900X3D, 12 núcleos e 24 processadores lógicos disponíveis. O Node reportou `67.873.972.224` bytes de RAM, aproximadamente 63,2 GiB. |
| GPU | O registro do Windows identifica NVIDIA GeForce RTX 4070 SUPER, driver `32.0.16.1692`, e AMD Radeon(TM) Graphics integrada, driver `32.0.21042.62`. O Chrome usou a RTX 4070 SUPER via ANGLE/Direct3D 11 na sonda local. |
| Python | `python --version` retornou 3.13.5 do Anaconda. O lançamento `py --list-paths` não listou instalações nesta sessão. O executável em `C:\Users\Pedro\AppData\Local\Programs\Python\Python314\python.exe` confirmou 3.14.4. A DLL `dist/ControleFinanceiro/_internal/python314.dll` também reportou 3.14.4. |
| Aplicativo | Desktop Windows em Qt Widgets. Com CPython 3.14.4 e `.deps`, a sonda carregou PySide6/Qt `6.12.0` e openpyxl `3.1.5`. `requirements.txt` fixa também PyInstaller `6.19.0` para empacotamento. A tentativa de importar Qt com o Python do Anaconda falhou na carga da DLL. |
| Persistência | `Repositorio` lê e salva XLSX via openpyxl. O fluxo principal está em `iniciar.py`, `janela.py` e `dados.py`. |
| Node | Node.js `24.11.0` e npm `11.6.1`, disponíveis para a demo isolada. O executável desktop não depende do Node. |
| Blender | Blender `5.3.0` em `C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`. O teste em background encerrou com código `0`, confirmou `bpy.app.background`, uma cena válida e a presença do operador de exportação glTF. |
| Navegadores | Chrome `158.0.8127.38` e Edge `158.0.4370.45` detectados por metadados dos executáveis. Em uma aba do Chrome 158 com página servida em loopback, WebGL 1 e WebGL 2 criaram contexto, limparam o buffer e retornaram o pixel RGBA `[0, 127, 255, 255]`. A sonda Chrome headless terminou com `0x80000003`. O Qt WebEngine `offscreen` com Python 3.14.4 encerrou com código `1`, antes de retornar um contexto. |
| Three.js | A pasta `controle_financeiro/assets/3d/` inclui HTML, Three.js r180 local com seu arquivo de licença, `GLTFLoader` e GLBs do Paru. O código ativo da aba carrega um `RetratoParu` em Qt Widgets. A página 3D e seu `window.atualizarParu` aparecem somente no protótipo do diretório de assets. |
| TTS local | O Qt escolheu `winrt` por padrão nesta sonda. O motor enumerou Microsoft Maria e Microsoft Daniel para `pt_BR`. Uma chamada nativa WinRT a Microsoft Daniel sintetizou uma frase fictícia em WAV de `125966` bytes em memória, código `0`. A sonda Qt via `sapi` listou somente `en_US` nesta sessão. Piper e Rhubarb não foram encontrados no `PATH` e o Python Anaconda não encontrou o módulo `piper`. |

### Evidências reproduzíveis

Na raiz do aplicativo, as sondas de versões e Blender podem ser repetidas em PowerShell. O último comando escreve `P0_BLENDER_OK 5.3.0` quando atende às três verificações.

```powershell
git rev-parse --show-toplevel
python --version
py --list-paths
& 'C:/Users/Pedro/AppData/Local/Programs/Python/Python314/python.exe' --version
node --version
npm.cmd --version
node -e 'const os=require("node:os"); console.log(os.arch(), os.totalmem(), os.availableParallelism())'

$blender = 'C:/Program Files/Blender Foundation/Blender 5.3/blender.exe'
& $blender --background --factory-startup --python-exit-code 1 --python-expr 'import bpy; assert bpy.app.background and bpy.context.scene is not None; assert hasattr(bpy.ops.export_scene, "gltf"); print("P0_BLENDER_OK", bpy.app.version_string)'
```

Para verificar as vozes pelo próprio Qt, em um processo PowerShell separado, use o mesmo CPython e as dependências locais. A sonda enumera vozes sem reproduzir som.

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
$env:PATH = "$env:WINDIR\System32;$env:WINDIR"
@'
import sys
sys.path.insert(0, '.deps')
from PySide6.QtCore import QLocale, qVersion
from PySide6.QtGui import QGuiApplication
from PySide6.QtTextToSpeech import QTextToSpeech
from openpyxl import __version__ as openpyxl_version

app = QGuiApplication([])
print('Python, Qt, openpyxl:', sys.version.split()[0], qVersion(), openpyxl_version)
for name in ('sapi', 'winrt'):
    speech = QTextToSpeech(name)
    locales = speech.availableLocales()
    pt_br = QLocale('pt_BR')
    print(name, [locale.name() for locale in locales])
    if pt_br in locales:
        speech.setLocale(pt_br)
        assert speech.locale().name() == 'pt_BR'
        print([(voice.name(), voice.gender().name) for voice in speech.availableVoices()])
'@ | & 'C:/Users/Pedro/AppData/Local/Programs/Python/Python314/python.exe' -
```

Reprodução da síntese em memória no Windows PowerShell 5.1. O teste termina com a identificação da voz, o tipo `audio/wav` e o tamanho do fluxo. A qualidade percebida, o tempo até o primeiro áudio e o movimento do bico precisam de teste posterior.

```powershell
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Media.SpeechSynthesis.SpeechSynthesizer,Windows.Media.SpeechSynthesis,ContentType=WindowsRuntime]
$null = [Windows.Media.SpeechSynthesis.SpeechSynthesisStream,Windows.Media.SpeechSynthesis,ContentType=WindowsRuntime]
$voices = [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices
$voice = $voices | Where-Object { $_.Language -eq 'pt-BR' -and $_.Gender.ToString() -eq 'Male' } | Select-Object -First 1
if (!$voice) { throw 'Voz masculina pt-BR indisponível' }
$speech = New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer
$speech.Voice = $voice
$operation = $speech.SynthesizeTextToStreamAsync('Olá, vamos organizar suas finanças.')
$asTask = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetGenericArguments().Count -eq 1 -and
    $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
} | Select-Object -First 1
$task = $asTask.MakeGenericMethod([Windows.Media.SpeechSynthesis.SpeechSynthesisStream]).Invoke($null, @($operation))
if (!$task.Wait(8000)) { throw 'Tempo de síntese excedido' }
$wav = $task.Result
if ($wav.Size -le 44 -or $wav.ContentType -ne 'audio/wav') { throw 'Áudio WAV inválido' }
"$($voice.DisplayName) $($wav.ContentType) $($wav.Size) bytes"
$wav.Dispose()
$speech.Dispose()
```

Para repetir a sonda gráfica, execute o trecho abaixo em uma página própria servida em `127.0.0.1` no Chrome. Na verificação desta rodada, ambos os contextos informaram `ANGLE (NVIDIA, NVIDIA GeForce RTX 4070 SUPER …, D3D11)` e retornaram `[0, 127, 255, 255]`.

```js
for (const kind of ['webgl', 'webgl2']) {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 2;
  const gl = canvas.getContext(kind);
  if (!gl) {
    console.log(kind, 'indisponível');
    continue;
  }
  const info = gl.getExtension('WEBGL_debug_renderer_info');
  gl.clearColor(0, 0.5, 1, 1);
  gl.clear(gl.COLOR_BUFFER_BIT);
  const pixel = new Uint8Array(4);
  gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, pixel);
  console.log(kind, gl.getParameter(gl.VERSION), info && gl.getParameter(info.UNMASKED_RENDERER_WEBGL), [...pixel]);
}
```

A execução confirma o caminho gráfico do navegador da demo. WebGL dentro de Qt WebEngine e o desempenho com GLB real precisam de validação posterior. Medir também transparência do canvas, dimensões, FPS e draw calls no runtime escolhido.

## Como os eventos chegam à interface

O ponto de entrada observado é o chamador Python/Qt em processo, sem endpoint HTTP interno no fluxo atual da aba Assistente. O frontend existente é `Janela`, com histórico e balão de texto em widgets nativos. [Inicialização do app](../../iniciar.py) · [Aba Assistente](../../controle_financeiro/janela.py#L451) · [Retrato do Paru](../../controle_financeiro/paru.py#L41)

| Origem no Conta Certa | Observado no código | Ponto proposto para o contrato do mascote |
|---|---|---|
| Envio de uma pergunta | `_consultar_assistente` valida a entrada e para fala anterior. Para consulta interpretada, registra `consulta_em_curso` e aciona o estado `escrevendo`. Um trecho local pode responder diretamente. [Código](../../controle_financeiro/janela.py#L768) | Emitir `request.started` ao aceitar a interação, com identificador opaco. |
| Retorno do provedor ou consulta local | `Gemini.concluido` chega a `_resposta_modelo`. `_mostrar_consulta` usa `assistente.responder` para calcular localmente e `_publicar_paru` atualiza texto e animação. Falha do provedor pode cair na consulta local. [Sinais](../../controle_financeiro/gemini.py#L69) · [Resposta local](../../controle_financeiro/janela.py#L958) | Emitir `response.ready` para o texto final. Usar `request.failed` para falha terminal e `request.cancelled` para interações encerradas. |
| Fala e troca de aba | `_ouvir_paru` instancia `QTextToSpeech` e reage por `stateChanged`. Trocar de aba para a fala e cancela gravação ativa. Após uma entrada transcrita e revisada, `_publicar_paru` pode iniciar a leitura em voz no fluxo atual. [Voz](../../controle_financeiro/janela.py#L887) · [Publicação](../../controle_financeiro/janela.py#L962) · [Troca de aba](../../controle_financeiro/janela.py#L989) | Derivar `speech.started`/`speech.ended` do início e fim efetivos do áudio. Na demo, áudio inicial desligado e ativado manualmente. |
| Proposta de operação | `Gemini.acao_proposta` chega a `_acao_paru`, que prepara o resumo, solicita confirmação explícita e aplica a operação validada. O gesto só é disparado após `_gravar_base` concluir a persistência. [Confirmação](../../controle_financeiro/janela.py#L804) · [Persistência](../../controle_financeiro/janela.py#L1523) | Usar a confirmação do domínio para `finance.savings_confirmed` e `finance.goal_reached`. Um registro genérico de receita/despesa continua sendo um evento distinto. O mascote recebe o evento sem permissão de escrita. |
| Tema e movimento | `RetratoParu` troca sprites de tema e aceita a preferência de redução de movimento. [Preferência](../../controle_financeiro/janela.py#L747) · [Renderização](../../controle_financeiro/paru.py#L57) | Projetar o canvas e o fallback estático para os dois temas. A demo recebe eventos sintéticos e mantém texto e controles utilizáveis sem canvas ou som. |

## Decisões propostas e riscos

- **Demo e integração.** A demo isolada por localhost permite validar Three.js e o contrato usando dados fictícios. Em P4, a ponte recomendada é um adaptador somente de leitura a partir dos sinais e resultados confirmados do aplicativo desktop. A escolha de um contêiner web interno ou outra forma de empacotamento depende da verificação de WebGL, peso e fallback.
- **Voz.** Microsoft Daniel via WinRT é a primeira opção local a avaliar. Qt enumera a voz e a chamada nativa sintetiza a frase. Continuam pendentes audição de cinco frases, cancelamento, escolha explícita do motor no runtime do mascote e comportamento do navegador. Usar a voz instalada no sistema evita empacotar seus arquivos. Piper e Rhubarb são opções posteriores sujeitas a medição e verificação de licença.
- **Aplicativo e privacidade.** A demo opera com eventos fictícios. Na futura ponte, preservar a resposta textual e a lógica atual de consulta local/Gemini, transmitir apenas identificadores e estados necessários, e validar origem, ordem e deduplicação pelo contrato. O provedor não é fonte de confirmação financeira. [Contrato da versão 1](../contracts/README.md)
- **Produção 3D.** A sonda Blender confirma execução e disponibilidade do exportador. Geometria, rig, morphs, animações, GLBs, apresentação nos temas e orçamento de desempenho serão aferidos após a escolha do conceito.
