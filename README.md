<p align="center">
  <img src="docs/prints/conta-certa-marca.png" width="480" alt="Conta Certa, com o monograma C e um sinal de conferência dourado">
</p>

# Conta Certa

![Python 3.14](https://img.shields.io/badge/Python-3.14-3776AB) ![API Flask](https://img.shields.io/badge/API-Flask-202A3A) ![Interface desktop PySide6](https://img.shields.io/badge/Desktop-PySide6-2E7D5B) ![Dados XLSX](https://img.shields.io/badge/Dados-XLSX-28724F)

O Conta Certa é um aplicativo de desktop para organizar o orçamento pessoal, acompanhar receitas e despesas e conferir o que já entrou ou saiu do caixa. O fluxo mensal reúne saldo, projeção e lançamentos. O dashboard permite comparar entradas, saídas e categorias. Depois de instalado, o aplicativo funciona offline com uma base XLSX local.

A versão web tem uma interface responsiva para acompanhar lançamentos e cartões pelo celular. Ela usa as mesmas regras de cálculo e o mesmo formato de base XLSX. Consulte o [guia da versão web](docs/guia-web.md) para executar localmente ou publicar a interface na Vercel e a API no Render.

[Abrir Conta Certa no celular](https://conta-certa-mobile.vercel.app/login) · [Branch mobile](https://github.com/PedroGiffoni/ControleFinanceiroPessoal/tree/codex/versao-mobile) · [Publicação web](docs/guia-web.md) · [Instalação no Windows](GUIA-WINDOWS.md) · [Problemas e sugestões](https://github.com/PedroGiffoni/ControleFinanceiroPessoal/issues)

## Sumário

- [Novidades desta versão](#novidades-desta-versão)
- [Telas](#telas)
- [Identidade visual](#identidade-visual)
- [Funcionalidades](#funcionalidades)
- [Instalação e execução](#instalação-e-execução)
- [Versão web para celular](#versão-web-para-celular)
- [Como usar](#como-usar)
- [Arquitetura](#arquitetura)
- [Testes e empacotamento](#testes-e-empacotamento)
- [Status e limites](#status-e-limites)
- [Integrações opcionais](#integrações-opcionais)

## Novidades desta versão

- **Acesso pelo celular.** A página de login protege a consulta, a gravação e o download da base. A sessão é encerrada no servidor ao sair.
- **Pagamento por parcela.** Escolha a parcela e digite o valor a abater. A fatura mantém o saldo restante e o histórico identifica a parcela paga.

- **Nova identidade visual.** O monograma aparece no cabeçalho dos temas claro e escuro e no ícone da janela e do executável Windows.
- **Lançamentos com mais espaço.** As setas nas divisórias recolhem os filtros e os gráficos. Arraste as divisórias para ajustar a largura.
- **Saldos em destaque.** O saldo do mês anterior e o saldo atual ficam acima dos totais previstos e realizados do período. A coluna **Pagamento** mostra a forma usada ou o nome do cartão.
- **Ações na própria linha.** Dê um clique duplo para editar ou use o botão direito para ver as ações disponíveis, como dar baixa, consultar a fatura e ver o acordo. Em linhas elegíveis, também é possível arrastar para a esquerda para revelar a lixeira. A exclusão pede confirmação.

## Telas

### Login no celular

<img src="docs/prints/login-mobile.png" width="310" alt="Tela de login mobile do Conta Certa, com campos de usuário e senha e botão Entrar">

### Aplicativo de desktop

As capturas do desktop foram feitas com uma base fictícia.

### Fluxo de caixa

![Fluxo de caixa com indicadores de saldo, gráficos e uma área ampla de detalhamento dos lançamentos](docs/prints/lancamentos.png)

### Grade de lançamentos

![Grade de lançamentos em tema claro com filtros e gráficos recolhidos e a coluna Pagamento visível](docs/prints/lancamentos-grade.png)

### Dashboard

![Dashboard com cartões de entradas, saídas e movimento líquido, gráficos temporais e ranking de categorias](docs/prints/dashboard.png)

### Planejamento

![Aba Planejamento com limites fictícios e valores realizados, comprometidos e disponíveis por categoria](docs/prints/planejamento.png)

### Assistente

![Aba Assistente com o personagem Paru e os controles de texto e áudio](docs/prints/assistente.png)

### Paru

![Ilustração 2D do Paru com roupa azul-marinho, bengala e cifrão dourado](controle_financeiro/assets/paru-claro.png)

Ilustração do personagem. Na aba **Assistente**, as sequências de imagens acompanham a digitação, a escuta e a resposta.

## Identidade visual

O monograma combina o **C** de Conta Certa com um sinal de conferência dourado, em referência à revisão de lançamentos e pagamentos. A assinatura horizontal usa azul-marinho e Segoe UI Semibold. O Paru é o personagem da aba **Assistente**.

| Recurso | Uso |
| --- | --- |
| [Assinatura horizontal em PNG](docs/prints/conta-certa-marca.png) | Capas e materiais de apresentação. |
| [Símbolo em SVG](controle_financeiro/assets/conta-certa.svg) | Material gráfico que precisa manter a nitidez em diferentes tamanhos. |
| [Ícone do Windows em ICO](controle_financeiro/assets/conta-certa.ico) | Janela, cabeçalho e executável, com nove tamanhos de 16 a 256 px. |
| [Guia de identidade visual](docs/identidade-visual.md) | Paleta, tipografia, margens e tamanhos de aplicação. |

## Funcionalidades

| Área | O que você pode fazer |
| --- | --- |
| Fluxo de caixa | Cadastrar e editar lançamentos, alterar a forma de pagamento, registrar baixas e consultar a projeção mensal. |
| Cartões | Cadastrar cartões, lançar compras parceladas, consultar faturas e registrar pagamentos na fatura ou em uma parcela específica. |
| Recorrências | Agendar receitas e despesas mensais, ajustar uma ocorrência ou atualizar as seguintes. |
| Dashboard | Consultar períodos diários, mensais e anuais, comparar anos e ver valores por categoria e juros. |
| Planejamento | Definir limites por categoria, projetar o saldo diariamente, organizar contas e conciliar extratos OFX ou CSV. |
| Investimentos | Registrar aportes e resgates e consultar os movimentos cadastrados. |
| Exportação | Salvar o recorte do dashboard em CSV, XLSX ou PDF. |
| Assistente | Consultar entradas, despesas, categorias, faturas e juros em português, usando dados e cálculos locais. |
| AnotaBot | Consultar e preparar operações pelo Telegram, com confirmação antes da gravação. |
| Paru em 2D | O assistente usa imagens 2D. Com o Gemini configurado, você pode gravar uma pergunta, revisar a transcrição antes de enviar e ouvir a resposta usando a voz do Windows. |
| Importação | Ler o leiaute histórico de 2025 e 2026, preservar a origem das linhas e revisar ambiguidades. A reimportação da mesma fonte evita duplicatas. |
| Preferências | Alternar tema claro e escuro, reduzir animações e configurar abertura com a sessão do Windows no aplicativo empacotado. |
| Backup | Criar e restaurar cópias do XLSX com validação antes da substituição. |

## Instalação e execução

Use Windows e CPython 3.14 de 64 bits. A instalação das dependências exige acesso à internet. Execute no PowerShell:

```powershell
git clone https://github.com/PedroGiffoni/ControleFinanceiroPessoal.git
cd ControleFinanceiroPessoal
py -3.14 -m venv .venv
& ./.venv/Scripts/python.exe -m pip install -r requirements.txt
& ./.venv/Scripts/python.exe iniciar.py
```

Em desenvolvimento, a base padrão fica em `dados/Controle Financeiro.xlsx`. Para escolher outro arquivo, use:

```powershell
& ./.venv/Scripts/python.exe iniciar.py --base 'C:/MeuControle/Controle Financeiro.xlsx'
```

O executável instalado usa o diretório local do usuário quando o atalho não indica uma base. A execução padrão dispensa chaves e variáveis de ambiente. Consulte o [guia do Windows](GUIA-WINDOWS.md) para instalação por usuário, atualização e backup.

## Versão web para celular

| Área | Disponível no navegador |
| --- | --- |
| Visão mensal | Configuração do saldo inicial e consulta ao saldo disponível, ao caixa projetado e aos movimentos do mês. |
| Lançamentos | Cadastro de receitas e despesas e registro da baixa. |
| Cartões | Cadastro de cartões e compras parceladas, consulta de faturas e baixa pelo valor escolhido em uma parcela ou na fatura inteira. |
| Backup | Download da base operacional em XLSX. |

### Executar localmente

Na raiz do repositório, no PowerShell:

```powershell
python -m pip install -r requirements-web.txt
$env:CONTA_CERTA_CHAVE = python -c "import secrets; print(secrets.token_urlsafe(32))"
python -m flask --app 'controle_financeiro.web:criar_app()' run --host 127.0.0.1 --port 8000
```

Abra [o Conta Certa local](http://127.0.0.1:8000) e entre com o usuário `admin` e a senha guardada na variável `CONTA_CERTA_CHAVE`. A base local web começa vazia. Para usar o histórico do desktop, configure o caminho de uma cópia do XLSX operacional.

| Variável | Uso |
| --- | --- |
| `CONTA_CERTA_CHAVE` | Senha do usuário web. O Blueprint gera um segredo aleatório no Render. |
| `CONTA_CERTA_USUARIO` | Usuário web, com padrão `admin`. |
| `CONTA_CERTA_BASE` | Caminho da base operacional para a execução local. |
| `CONTA_CERTA_DATABASE_URL` | Conexão privada com o Postgres. Configure apenas na API. |

### Hospedagem e limites

O navegador carrega HTML, CSS e JavaScript da Vercel. As chamadas `/api` passam pela Vercel até a API Flask no Render, que reaproveita as regras financeiras do desktop e persiste o XLSX no Postgres do Supabase. A sessão fica vinculada a um cookie HttpOnly e a instalação atende um usuário com uma base. Os arquivos do desktop e da web são cópias independentes.

| Plataforma | Configuração |
| --- | --- |
| Render | Serviço web Free da branch `codex/versao-mobile`, com API Flask e rota `/healthz`. |
| Supabase | Projeto Free com tabela privada e credencial do banco restrita a leitura e atualização da base. |
| Vercel | Projeto com diretório raiz `web`, saída `public` e encaminhamento de `/api` para o endereço real do Render. |

Planejamento, relatórios avançados e Assistente estão disponíveis no desktop. O AnotaBot funciona via Telegram com o desktop aberto. [Guia completo de execução e publicação](docs/guia-web.md).

### Verificar a versão web

```powershell
python -m unittest discover -s web/tests -v
node --check web/public/app.js
```

Os testes usam dados fictícios e cobrem login, bloqueio sem sessão, saída, baixa de lançamento, pagamento parcial, reenvio do mesmo pagamento e download do XLSX.

## Como usar

1. **Defina o saldo de abertura.** Em **Configurações → Saldo inicial**, informe o saldo imediatamente anterior aos movimentos da data escolhida.
2. **Registre o mês.** Em **Lançamentos**, escolha ano e mês. Use **Novo lançamento** para cadastrar um valor previsto e **Dar baixa** no menu da linha quando souber o valor e a data efetiva.
3. **Use cartões e recorrências.** Cadastre o cartão na aba **Cartões**. Em **Lançamentos → Novo lançamento**, escolha **Cartão de crédito** e informe o cartão, a data da compra, a quantidade de parcelas e o valor de cada uma. Ao editar o cartão, selecione o mês da compra a partir do qual a regra muda. As parcelas já atribuídas mantêm seus vencimentos. Em **Faturas e pagamentos**, uma correção pode manter o excedente como crédito na fatura original, com o pagamento efetivo preservado. Use **Recorrências** para cobranças mensais.
4. **Consulte os resultados.** No **Dashboard**, ajuste o período e os filtros. Use a aba **Lançamentos** do dashboard para ver os registros do recorte.
5. **Confira a importação.** Em **Configurações → Importar histórico de 2025 e 2026**, escolha um XLSX no leiaute legado. A prévia mostra os totais mensais dos novos lançamentos, os itens e as divergências antes de confirmar. Após a gravação, a aba **Pendências** reúne as linhas que exigem revisão.
6. **Guarde uma cópia.** Use **Criar backup** antes de restaurar uma versão anterior ou fazer alterações extensas.

Também é possível importar pelo terminal:

```powershell
& ./.venv/Scripts/python.exe importar.py 'C:/MeuControle/Historico.xlsx'
```

### Renegociação de dívida

Em **Lançamentos → Renegociar dívida**, selecione saldos de faturas, parcelas em aberto ou despesas históricas elegíveis. A prévia detalha as dívidas incluídas e o principal, os juros, os encargos e o desconto de cada nova parcela. Os lançamentos originais ficam no histórico e o saldo coberto sai do total a pagar. Use **Ver acordo** em um lançamento vinculado para consultar o detalhamento.

Em **Dashboard → Juros**, os juros previstos dos acordos aparecem pelo vencimento e os juros realizados pela data da baixa.

## Arquitetura

O aplicativo usa CPython, PySide6 para a interface e openpyxl para persistir a base XLSX. As regras financeiras operam em centavos inteiros.

```mermaid
flowchart LR
    UI[PySide6 / Qt Widgets] --> Dominio[Fluxo de caixa, cartões e relatórios]
    UI --> Repo[Repositório local]
    Importar[Importação e revisão] --> Repo
    Repo --> XLSX[(Base e backups XLSX)]
```

| Caminho | Responsabilidade |
| --- | --- |
| `iniciar.py` | Entrada da aplicação desktop. |
| `controle_financeiro/` | Interface PySide6, cálculos em centavos inteiros, importação e persistência com openpyxl. |
| `GLOSSARY.md`, `docs/adr/` | Vocabulário do domínio e decisões de arquitetura. |
| `testes/` | Testes de fluxo, cartões, dashboard, revisão e armazenamento. |
| `Skills_Controle_Financeiro_V1/` | Requisitos, planejamento e skills específicas do projeto. |
| `Sr-Cifrao-Starter/` | Estudos do personagem e protótipos de modelagem, com instruções próprias. |
| `build.ps1`, `instalar.ps1` | Empacotamento com PyInstaller e instalação local por usuário. |
| `gerar_prints.py`, `docs/prints/` | Geração e capturas reais com dados de demonstração. |

## Testes e empacotamento

```powershell
& ./.venv/Scripts/python.exe -m pip install pytest
& ./.venv/Scripts/python.exe -m pytest -q
& ./build.ps1 -Python ./.venv/Scripts/python.exe
```

O build gera o aplicativo em `dist/conta-certa/ControleFinanceiro/`. Após empacotar, execute **Instalar Controle Financeiro.cmd** para criar ou atualizar o atalho no Menu Iniciar. Preserve a pasta inteira do pacote, incluindo `_internal`, ao distribuir o executável.

Para renovar os prints com dados fictícios:

```powershell
& ./.venv/Scripts/python.exe gerar_prints.py
```

## Status e limites

- Aplicação local para Windows, com uma base de trabalho por usuário e bloqueio de gravação concorrente.
- O importador atende ao leiaute legado do projeto. Linhas ambíguas exigem revisão, e datas efetivas sem comprovação permanecem em aberto.
- O saldo de caixa depende do saldo inicial e das datas efetivas das baixas. O movimento líquido no dashboard mostra entradas menos saídas do recorte.
- O assistente funciona offline com consultas por assunto e pode usar o Gemini para interpretar perguntas. Os totais são calculados pelo aplicativo com os mesmos critérios do dashboard.
- Dados pessoais, backups, binários locais e credenciais ficam fora do repositório.

Para contribuir, abra uma [issue](https://github.com/PedroGiffoni/ControleFinanceiroPessoal/issues) com passos de reprodução e use dados fictícios nos exemplos.

## Integrações opcionais

O controle financeiro funciona sem credenciais. Configure as chaves abaixo apenas para usar Gemini ou Telegram.

### Assistente com Gemini

Crie uma chave no [Google AI Studio](https://aistudio.google.com/apikey) e preencha `GEMINI_API_KEY=` no arquivo `.env`. Coloque o arquivo ao lado de `iniciar.py` ao executar do projeto ou ao lado do executável ao usar uma versão empacotada. O Assistente e o AnotaBot usam a chave automaticamente. Guarde o `.env` localmente.

```dotenv
GEMINI_API_KEY=
TELEGRAM_BOT_TOKEN=
TELEGRAM_USER_ID=
```

O Gemini recebe o texto da pergunta, o recorte da última consulta e trechos recentes da conversa para entender continuidades como “E no mês passado?”. Para redigir respostas sobre totais, recebe um resumo com os valores mascarados. A planilha, os cálculos, os valores do resumo e as listas detalhadas ficam no computador. Em caso de falha ou cota atingida, a busca local continua funcionando.

O AnotaBot usa essa mesma configuração para interpretar consultas do Telegram. Você pode pedir “Qual a descrição dessas receitas?” após uma consulta de receitas ou “Quanto foi a conta de energia Enel esse mês?”. Os valores e as datas vêm da base do Conta Certa. O registro de despesas continua exigindo a confirmação do rascunho.

O Paru, na aba **Assistente**, e o AnotaBot podem interpretar pedidos como “Registre R$ 45 de mercado”, “Recebi R$ 200 de reembolso”, “Altere o valor previsto de Aluguel para R$ 1.500” e “Dê baixa em Aluguel hoje”. Confira o resumo antes de confirmar. Se houver lançamentos com a mesma descrição, informe o vencimento original. Para compras parceladas pelo Telegram, use `/compra`. Edite compras e registre baixas de faturas nos formulários do Windows.

Na aba **Assistente**, use **Gravar áudio** e depois **Encerrar gravação**. A gravação é enviada ao Gemini para transcrição. Confira ou edite o texto antes de enviar. A leitura da resposta usa a síntese de voz do Windows. O fluxo funciona por turnos.

### Registrar gastos pelo AnotaBot no Telegram

1. No Telegram, abra [@BotFather](https://t.me/BotFather) e use `/newbot` para criar um bot.
2. Preencha `TELEGRAM_BOT_TOKEN=` no mesmo `.env` do Gemini. O AnotaBot conecta ao abrir o Conta Certa.
3. Preencha `TELEGRAM_USER_ID=` com seu ID numérico e reabra o app. Se precisar descobrir o ID, deixe esse campo vazio, abra o chat privado do bot e envie `/id`. Somente o ID autorizado pode consultar ou registrar lançamentos.
4. Envie `Paguei R$ 47,80 no mercado no Pix` para um gasto pago hoje ou `/gasto 47,80 Supermercado` para um gasto previsto para hoje. O bot é explícito sobre o que entendeu e fornece um comando `/confirmar` com o código do rascunho.
5. Use `/saldo` para consultar o saldo registrado. Perguntas sobre gastos, entradas, juros e faturas podem ser interpretadas pelo Gemini quando ele estiver ativado.

O Windows precisa permanecer ligado, conectado e com o aplicativo aberto. A integração usa a [Bot API via polling](https://core.telegram.org/bots/api#getting-updates). O cadastro pelo chat atende a despesas simples de hoje. Use o formulário do Windows para escolher outras datas, cartões, parcelas ou editar o lançamento.
