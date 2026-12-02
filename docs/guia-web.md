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
    Modelo --> Disco[Disco persistente · XLSX]
```

A página pública apresenta o Conta Certa e o formulário de login. A API libera dados e backup somente com uma sessão válida e envia respostas sem cache. O navegador recebe um cookie de sessão HttpOnly com duração de até oito horas. Sair ou reiniciar a API encerra a sessão. A instalação é de uso pessoal e tem um usuário e uma base. O XLSX é gravado por substituição atômica, com trava durante a leitura e a escrita de operações.

## Publicar no Render e na Vercel

1. No Render, crie um **Blueprint** apontando para este repositório. O [render.yaml](../render.yaml) configura a API, o health check `/healthz`, a chave aleatória e o disco persistente de 1 GB em `/var/data`. O disco requer um serviço pago. [Documentação de Blueprints](https://render.com/docs/blueprint-spec) · [Discos persistentes](https://render.com/docs/disks).
2. Após o Render concluir o deploy, copie o host real do serviço e substitua o host de exemplo em [web/vercel.json](../web/vercel.json). Mantenha o caminho `/api/:path*`. [Reescritas na Vercel](https://vercel.com/docs/routing/rewrites).
3. Na Vercel, importe o repositório e selecione **web** como *Root Directory*. Use o preset **Other**. O diretório de saída `public` e a reescrita da API já estão definidos no arquivo de configuração.
4. Abra o endereço HTTPS da Vercel no celular. Entre com o usuário `admin` e use o valor de `CONTA_CERTA_CHAVE` do Render como senha. Para escolher outro usuário, defina `CONTA_CERTA_USUARIO` no Render. Guarde a senha num gerenciador de senhas. O repositório e a Vercel precisam apenas do endereço público da API.

Caso queira começar com a base do desktop, faça um backup e copie o XLSX operacional para `/var/data/conta-certa-web.xlsx` via SCP do Render antes de cadastrar dados pela interface web. Para validar a publicação, use primeiro uma base fictícia e confirme o login, a gravação e o download pelo botão **Baixar backup XLSX**. [Transferência de arquivos no Render](https://render.com/docs/disks#transfer-files-to-and-from-your-disk).

## Testes

```powershell
python -m unittest discover -s web/tests -v
node --check web/public/app.js
```

A suíte web usa um XLSX temporário e cobre autenticação, registro de baixa, saldo de parcela, reenvio do pagamento e exportação do backup.
