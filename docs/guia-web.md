# Conta Certa no navegador

## Executar localmente

Instale as dependências web em um ambiente Python. No PowerShell, na raiz do repositório:

```powershell
python -m pip install -r requirements-web.txt
$env:CONTA_CERTA_CHAVE = python -c "import secrets; print(secrets.token_urlsafe(32))"
python -m flask --app 'controle_financeiro.web:criar_app()' run --host 127.0.0.1 --port 8000
```

Abra [http://127.0.0.1:8000](http://127.0.0.1:8000) e entre com o usuário `admin`. A senha é o valor gerado em `CONTA_CERTA_CHAVE`. Você pode consultar o valor no mesmo terminal com `$env:CONTA_CERTA_CHAVE` antes de iniciar o servidor. A base local padrão é `dados/conta-certa-web.xlsx` e começa vazia. Para trabalhar a partir do histórico, faça uma cópia da base XLSX operacional e indique o caminho em `CONTA_CERTA_BASE` antes de iniciar. Cada ambiente grava na sua própria base e as cópias não são sincronizadas.

## Arquitetura

```mermaid
flowchart LR
    Celular[Navegador do celular] -->|HTTPS| Vercel[Vercel · interface estática]
    Vercel -->|Reescrita /api| Render[Render · API Flask]
    Render --> Modelo[Regras de lançamentos e cartões]
    Modelo --> Banco[Supabase Postgres · XLSX]
```

A página pública apresenta o Conta Certa e o formulário de login. A API libera dados e backup somente com uma sessão válida e envia respostas sem cache. O navegador recebe um cookie de sessão HttpOnly com duração de até oito horas. Sair ou reiniciar a API encerra a sessão. A instalação é de uso pessoal e tem um usuário e uma base. O XLSX é gravado por substituição atômica, com trava durante a leitura e a escrita de operações.

## Publicar no Render e na Vercel

1. Crie um projeto Free no Supabase e aplique a [migração da base](../supabase/migrations/202612020001_base_operacional.sql). Configure uma senha aleatória para o papel `conta_certa_app`. Use o host **Session pooler** informado no painel do projeto, porta 5432, usuário `conta_certa_app.<referência-do-projeto>` e os parâmetros `sslmode=verify-full&sslrootcert=supabase/prod-ca-2021.crt`. O arquivo incluído é o certificado público da autoridade do Supabase. [Conexão SSL no Supabase](https://supabase.com/docs/guides/platform/ssl-enforcement).
2. No Render, implante a branch `codex/versao-mobile` com plano Free. O [render.yaml](../render.yaml) descreve a API, a rota `/healthz` e as variáveis. Configure a URL do banco em `CONTA_CERTA_DATABASE_URL` como segredo no Render. O serviço pode demorar cerca de um minuto para acordar após ficar ocioso. O Supabase Free pode pausar por inatividade. [Render Free](https://render.com/docs/free) · [Supabase Free](https://supabase.com/pricing).
3. Em [web/vercel.json](../web/vercel.json), aponte a reescrita de `/api/:path*` para o serviço no Render. Na Vercel, importe a branch mobile com diretório raiz **web** e preset **Other**. [Reescritas na Vercel](https://vercel.com/docs/routing/rewrites).
4. Abra o endereço HTTPS da Vercel no celular. Entre com o usuário `admin` e use o valor de `CONTA_CERTA_CHAVE` do Render como senha. Para escolher outro usuário, defina `CONTA_CERTA_USUARIO` no Render.

A base hospedada começa vazia. Use **Baixar backup XLSX** para guardar uma cópia operacional. O histórico do desktop fica na base local até uma importação específica.

## Testes

```powershell
python -m unittest discover -s web/tests -v
node --check web/public/app.js
```

A suíte web usa um XLSX temporário e cobre autenticação, registro de baixa, saldo de parcela, reenvio do pagamento e exportação do backup.
