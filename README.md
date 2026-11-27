# Controle Financeiro Pessoal

![Python 3.14](https://img.shields.io/badge/Python-3.14-3776AB) ![Windows](https://img.shields.io/badge/Plataforma-Windows-2472AD) ![Interface PySide6](https://img.shields.io/badge/Interface-PySide6-2E7D5B) ![Dados XLSX](https://img.shields.io/badge/Dados-XLSX-28724F)

Aplicativo de desktop para acompanhar receitas, despesas, cartões e recorrências. O fluxo mensal reúne saldo, projeção e lançamentos. O dashboard permite comparar entradas, saídas e categorias. Depois de instalado, o aplicativo funciona offline com uma base XLSX local.

## Sumário

- [Telas](#telas)
- [Funcionalidades](#funcionalidades)
- [Instalação e execução](#instalação-e-execução)
- [Como usar](#como-usar)
- [Arquitetura](#arquitetura)
- [Testes e empacotamento](#testes-e-empacotamento)
- [Status e limites](#status-e-limites)

## Telas

As capturas abaixo foram feitas na aplicação com uma base fictícia.

### Fluxo de caixa

![Fluxo de caixa com indicadores de saldo, gráficos e uma área ampla de detalhamento dos lançamentos](docs/prints/lancamentos.png)

### Dashboard

![Dashboard com cartões de entradas, saídas e movimento líquido, gráficos temporais e ranking de categorias](docs/prints/dashboard.png)

## Funcionalidades

| Área | O que você pode fazer |
| --- | --- |
| Fluxo de caixa | Cadastrar e editar lançamentos, alterar a forma de pagamento, registrar baixas e consultar a projeção mensal. |
| Cartões | Cadastrar cartões, lançar compras parceladas, consultar faturas e registrar pagamentos parciais com rateio. |
| Recorrências | Agendar receitas e despesas mensais, ajustar uma ocorrência ou atualizar as seguintes. |
| Dashboard | Consultar períodos diários, mensais e anuais, comparar anos e ver valores por categoria e juros. |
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

## Como usar

1. **Defina o saldo de abertura.** Em **Configurações → Saldo inicial**, informe o saldo imediatamente anterior aos movimentos da data escolhida.
2. **Registre o mês.** Em **Lançamentos**, escolha ano e mês. Use **Novo lançamento** para cadastrar um valor previsto e **Registrar baixa** quando souber o valor e a data efetiva.
3. **Use cartões e recorrências.** Cadastre compras parceladas na aba **Cartões**. No fluxo de caixa, **Forma de pagamento** permite classificar um lançamento existente sem duplicá-lo na fatura. Use **Recorrências** para cobranças mensais.
4. **Consulte os resultados.** No **Dashboard**, ajuste o período e os filtros. Use a aba **Lançamentos** do dashboard para ver os registros do recorte.
5. **Confira a importação.** Em **Configurações → Importar histórico de 2025 e 2026**, escolha um XLSX no leiaute legado. A aba **Pendências** mostra a origem e o motivo das linhas que exigem revisão.
6. **Guarde uma cópia.** Use **Criar backup** antes de restaurar uma versão anterior ou fazer alterações extensas.

Também é possível importar pelo terminal:

```powershell
& ./.venv/Scripts/python.exe importar.py 'C:/MeuControle/Historico.xlsx'
```

## Arquitetura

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
| `testes/` | Testes de fluxo, cartões, dashboard, revisão e armazenamento. |
| `build.ps1`, `instalar.ps1` | Empacotamento com PyInstaller e instalação local por usuário. |
| `gerar_prints.py`, `docs/prints/` | Geração e capturas reais com dados de demonstração. |

## Testes e empacotamento

```powershell
& ./.venv/Scripts/python.exe -m pip install pytest
& ./.venv/Scripts/python.exe -m pytest -q
& ./build.ps1 -Python ./.venv/Scripts/python.exe
```

O build gera o aplicativo em `dist/painel-financeiro/ControleFinanceiro/`. Após empacotar, execute **Instalar Controle Financeiro.cmd** para criar ou atualizar o atalho no Menu Iniciar. Preserve a pasta inteira do pacote, incluindo `_internal`, ao distribuir o executável.

Para renovar os prints com dados fictícios:

```powershell
& ./.venv/Scripts/python.exe gerar_prints.py
```

## Status e limites

- Aplicação local para Windows, com uma base de trabalho por usuário e bloqueio de gravação concorrente.
- O importador atende ao leiaute legado do projeto. Linhas ambíguas exigem revisão, e datas efetivas sem comprovação permanecem em aberto.
- O saldo de caixa depende do saldo inicial e das datas efetivas das baixas. O movimento líquido no dashboard mostra entradas menos saídas do recorte.
- A integração com IA permanece pendente. A execução atual é offline.
- O Paru com imagens 2D é a direção visual aprovada e está na versão de desenvolvimento local. A versão publicada neste repositório ainda não inclui o Paru. O protótipo 3D foi reprovado na revisão.
- Dados pessoais, backups, binários locais e credenciais ficam fora do repositório.

Para contribuir, abra uma [issue](https://github.com/PedroGiffoni/ControleFinanceiroPessoal/issues) com passos de reprodução e use dados fictícios nos exemplos.
