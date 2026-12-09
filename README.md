# CREMEPE Office

[![CI](https://github.com/joseferreira-dev/cremepe-office/actions/workflows/ci.yml/badge.svg)](https://github.com/joseferreira-dev/cremepe-office/actions/workflows/ci.yml)

Aplicação desktop para gerenciamento de arquivos, PDFs, documentos Word e planilhas.

## Tecnologias

- **Frontend**: Electron + HTML/CSS/JS (ES modules) com **Tailwind CSS v4**, fonte **Inter** e ícones **Lucide** (tudo local em `frontend/vendor/`); cada domínio tem sua cor de navegação (Arquivos âmbar, PDF rosa, Word azul, Excel verde)
- **Backend**: Python + Flask (API REST), escutando apenas em `http://127.0.0.1:5000`
- **Empacotamento**: PyInstaller (para o backend) + electron-builder (para o instalador)
- **Qualidade**: pytest (backend) + ESLint e verificador de classes (frontend)

---

## Funcionalidades disponíveis

- Coletar e renomear arquivos em lote (com filtros por extensão, regex, caixa e acentos)
- Mesclar e dividir PDFs (com suporte a intervalos personalizados e tamanho)
- Comprimir PDFs **sem degradar as imagens**: por padrão a resolução não é
  alterada e uma figura só é reotimizada se isso reduzir o tamanho (medido:
  PSNR 25→37 dB); "Redimensionar imagens" é opt-in com pisos de 300/220/150 DPI
- Validar integridade de PDFs (estrutura, páginas, imagens e fontes — detecta corrupção e truncamento)
- Converter documentos Word para PDF e vice‑versa; converter PDF para Word
- Mesclar e manipular planilhas Excel (consolidar, extrair células, dividir por coluna, etc.)
- Organizar arquivos por extensão
- Comparar e sincronizar pastas
- Detectar duplicatas e removê-las (excluir ou mover, com validação antes de alterar o disco)
- Compactar e extrair arquivos (ZIP, 7z, RAR, TAR)
- Gerenciar atributos de arquivos (datas, permissões, oculto, etc.)
- Extrair imagens e texto de documentos/PDFs
- **Desfazer a última operação destrutiva** (renomear, renomear por
  conteúdo, organizar por extensão, sincronizar pastas)

> **Conversões Word**: `txt` e `html` a partir de `.docx` funcionam **sem** o
> Microsoft Word (conversão pura em Python, com tabelas e títulos). As
> conversões para **PDF/DOC** — e qualquer conversão a partir de **.doc** —
> exigem o MS Word instalado; sem ele a API responde com mensagem amigável
> indicando a dependência (em vez do erro cru do COM).

> **Operações longas**: endpoints de execução respondem `202 {job_id}` e o
> progresso real é consultado em `GET /api/jobs/<id>` (a UI anima a barra de
> progresso com o percentual reportado). Validação de campos continua
> `400` imediato, antes de criar o job.

> **Desfazer**: operações que alteram arquivos reais gravam um rastro em
> `LOCALAPPDATA/CREMEPE Office/journal.json` (override
> `CREMEPE_JOURNAL_DIR`) e a UI mostra uma **barra de desfazer** que
> persiste ao trocar de tela. `POST /api/files/undo-last` restaura os
> nomes/movimentações; no **sync**, tudo que seria substituído ou removido
> é copiado para a pasta de backup **antes** — a regra é *nunca destruir
> sem conseguir guardar*. Um desfazer parcial guarda o que restou e pode
> ser repetido. O diário guarda as **50** operações mais recentes; os
> backups são apagados ao concluir o desfazer e podados junto com as
> operações descartadas (senão cresceriam sem limite no disco).

---

## Executar em modo de desenvolvimento

1. Instale o **Python** (versão 3.9 ou superior) e o **Node.js** (versão 18 ou superior).
2. Clone o repositório e acesse a pasta do projeto.
3. Crie e ative um ambiente virtual Python:
   ```bash
   python -m venv venv
   # No Windows:
   venv\Scripts\activate
   # No Linux/Mac:
   source venv/bin/activate
   ```
4. Instale as dependências do backend:
   ```bash
   pip install -e .
   ```
5. Instale as dependências do frontend (Electron):
   ```bash
   npm install
   ```
6. Inicie backend e Electron juntos:
   ```bash
   npm run dev
   ```
   Ou, em terminais separados:
   ```bash
   npm run start-backend   # backend Flask
   npm start               # Electron (compila o TS antes)
   ```

> **TypeScript**: o `npm run dev` compila os `.ts` uma vez e mantém o
> `watch:ts` (rebuild do bundle a cada salvamento). Após editar `.ts`
> fora do dev, rode `npm run build:ts` antes de testar.

> **venv automático**: o `npm run dev`/`start-backend` e o Electron
> resolvem sozinhos o interpretador de `venv/` (com fallback para o
> `python` do PATH) — ativar o ambiente virtual manualmente é opcional.
> Se o backend já estiver no ar (ex.: dois terminais), o Electron o
> reutiliza em vez de subir uma segunda instância.

> **Nota**: O frontend espera o backend em `http://127.0.0.1:5000`
> (somente localhost) — a porta vem de `frontend/config.json`, a fonte
> única. Certifique‑se de que a porta esteja livre.
>
> **Debug**: por padrão o backend sobe **sem** debug (mais seguro e sem reloader). Para desenvolvimento com auto‑reload e debugger, use:
> ```bash
> FLASK_DEBUG=1 python backend/app.py    # Linux/Mac
> set FLASK_DEBUG=1 && python backend/app.py   # Windows
> ```

---

## Testes e qualidade

### Backend — pytest

A suíte fica em `tests/` (94 testes) e a configuração está no
`pyproject.toml`: `pythonpath` resolve os imports absolutos e `testpaths`
aponta para `tests/`.

```bash
# instale as dependências de teste (extra dev do pyproject)
pip install -e ".[dev]"

pytest                  # suíte completa
pytest -m "not slow"    # só os testes rápidos (sem spawn de processo)
pytest tests/test_jobs.py   # um arquivo específico
```

Cobertura:

- **erros globais** — formatos 404/405/400 em JSON e o mapeamento
  exceção → status (`describe_exception`, fonte única)
- **validação das rotas POST** — `@require` síncrono (400 imediato),
  mensagens singular/plural, valores falsy, validações inline
- **jobs assíncronos** — ciclo de vida 202 → poll → done/error,
  preservação de `error_status`, progresso intermediário real,
  poda do JobManager
- **logging em arquivo** — criação do log, registro de requisições,
  health check excluído, traceback de erro em execução
- **services com fixtures** — PDF (merge/split, conversão para Word com
  aviso de PDF escaneado), Word (conversões `txt`/`html` sem MS Word,
  merge via docxcompose, extração de imagens), Excel e arquivos
  (coleta com progresso, `duplicates/remove` com validação e atomicidade)
- **integração com servidor real** (marker `slow`) — bind apenas em
  `127.0.0.1`, debug condicional (`FLASK_DEBUG`) e não-bloqueio do
  health check durante operação longa

### Frontend — TypeScript, Tailwind CSS e ESLint

O renderer e o processo main do Electron estão em **TypeScript**
(`strict: true`); o JavaScript é gerado com esbuild (`scripts/build-ts.js`)
e os bundles ficam versionados em `frontend/dist/` (`index.html` carrega
`dist/app.js`).

> **Sem `alert()`**: no Electron o `alert()` é síncrono (vira
> `showMessageBoxSync`) e **congela a UI inteira** até o usuário fechar o
> modal — progresso, health check e inputs param de responder. Os avisos
> usam `aviso()` (`frontend/js/toast.ts`): aparecem no canto superior
> direito e se ocultam sozinhos, com `role="alert"` para leitores de
> tela. O smoke prova isso exigindo que o aviso **desapareça sem clique**.
>
> A **barra de resultado** (arquivo gerado) também se auto-oculta após
> 12 s — pausando enquanto o mouse está em cima, para nunca sumir no
> meio de um click. O TTL fica no atributo `data-auto-hide` do
> `index.html` (o smoke o encurta para testar sem esperar).

```bash
npm run typecheck      # tsc --noEmit (0 erros = ok)
npm run build:ts       # compila o TS -> dist/app.js, dist/main.js, dist/preload.js
npm run watch:ts       # rebuild incremental ao salvar (usado pelo npm run dev)
npm run lint           # eslint frontend/**/*.ts (0 erros = ok)
npm run test:frontend  # testes unitários do renderer (vitest + jsdom)
npm run watch:test     # watch — re-roda ao salvar
npm run build:css      # gera frontend/css/tailwind.css a partir de input.css
npm run watch:css      # rebuild em modo watch (desenvolvimento)
npm run check:classes  # toda classe dos templates precisa existir no CSS
```

**Testes unitários do frontend** moram em `frontend/js/__tests__/` e rodam
com **Vitest + jsdom** (`vitest.config.mts`). São a camada que o smoke não
cobre: o smoke valida a UI montada no Electron, os unitários isolam a
lógica — `favorites.ts` (toggle/persistência dos atalhos), `toast.ts` (o
aviso que substitui o `alert()`), `undo.ts` (barra de desfazer ligada ao
`api.ts`) e `search.ts` (busca global). Já pegaram bug: limpar o campo da
busca reabria o dropdown com `Nenhuma funcionalidade para ""`.

O CSS é gerado a partir de `frontend/css/input.css` (tema com a paleta
brand, design system em `@layer components` — botões, campos, cards,
menu de features) varrendo os template strings dos módulos. O arquivo
gerado é versionado; rode `build:css` após alterar classes ou
templates. Ícones são Lucide via `data-lucide` (convertidos em SVG a
cada render por um `MutationObserver`).

> **Acessibilidade — reordenar sem mouse**: os elementos arrastáveis
> (cards da Home e itens do Mesclar PDF) são focáveis e aceitam
> **`Alt`+`↑`/`↓`**, com dica visível. O foco é devolvido ao item após
> o re-render (senão o teclado caía no `body`) e a nova posição é
> anunciada — toast na Home, log no Mesclar. O smoke exige que a ordem
> troque **e** que o foco acompanhe o item.

> **Contraste**: `npm run contrast` (`scripts/contrast.py`) é **etapa do
> gate** e calcula a razão WCAG lendo o `oklch` do CSS gerado **e as
> bordas reais do `input.css`**. Texto informativo usa `zinc-500` ou mais
> escuro — `zinc-400` dá só **2,63:1**, abaixo do AA de 4,5:1
> (`zinc-500` = 4,83:1; `zinc-600` = 7,73:1). Não-texto (bordas e
> controles, WCAG 1.4.11, mínimo **3:1**) usa o token `--color-line`
> (**3,43:1**) — o mais claro que passa, para não endurecer o visual
> luminoso: `zinc-300` dava 1,48:1 e `zinc-400` ainda reprovava com
> 2,63:1. O token está no `@theme` de `input.css`.

### Gate único — rode antes de commitar

```bash
npm run gate
```

Roda as **10 etapas em ordem, parando no primeiro erro** (~2 min):

| # | Etapa | O que faz |
|---|---|---|
| 1 | `typecheck` | `npx tsc --noEmit` |
| 2 | `lint` | `npx eslint frontend/**/*.ts` |
| 3 | `test:frontend` | unitários do renderer (`vitest run --coverage`, piso 6%) |
| 4 | `build:ts` | esbuild → `frontend/dist/` |
| 5 | `build:css` | tailwind → `frontend/css/tailwind.css` |
| 6 | `check:classes` | toda classe de template existe no CSS |
| 7 | `contrast` | contraste WCAG de bordas/controles (`scripts/contrast.py`) |
| 8 | `smoke (UI)` | Electron real via CDP (`scripts/smoke_nav.js`) |
| 9 | `pytest` | suíte do backend + **cobertura** (piso 65%) |
| 10 | `audit funcional` | `scripts/audit_functional.py` — reporta o **49/49** |

**Cobertura** (medida em 12/2026): backend **68%** · frontend **6,75%**.
Os números são **pisos, não metas** — travam a regressão: apagar um teste
ou entrar um módulo grande sem teste derruba abaixo e o gate falha.
O frontend é baixo porque a maior parte do código é *wiring* de UI das
35 features, que o **smoke** cobre de ponta a ponta no Electron; os
unitários cobrem a lógica isolável (`favorites`, `toast`, `undo`,
`search`). Subir de verdade exige mais testes, não threshold maior.


O `scripts/audit_functional.py` exercita **todas** as funcionalidades da
API com dados reais (fixtures próprias + validação do efeito no disco).
Ele derivava de um caminho absoluto hardcoded — hoje usa
`Path(__file__).resolve().parent.parent`, então roda de qualquer clone.

> **Nota:** o smoke escolhe uma porta de debug **livre** em runtime. Uma
> porta fixa era frágil: já observamos um socket órfão (PID inexistente,
> segurado pelo kernel) que impedia o Electron de nascer com CDP.

### CI — GitHub Actions

`.github/workflows/ci.yml` roda o **mesmo `npm run gate`** a cada push em
`main` e a cada pull request:

- **`windows-latest`, não Ubuntu**: o smoke usa `taskkill` na limpeza e
  spawna `node_modules\.bin\electron.cmd` — em Linux os dois quebrariam.
- `npm ci` (o `package-lock.json` é versionado) + `pip install -e ".[dev]"`
  num venv criado na hora, com versões casadas com o ambiente local
  (Node 24, Python 3.14).
- **Tesseract** não vai ao repositório (`/vendor/tesseract/` no
  `.gitignore`) e `tests/test_ocr.py` exige os dois motores: o passo roda
  `npm run build:tesseract` com cache de `vendor/.cache` **e** de
  `vendor/tesseract` — com a árvore completa o script nem roda
  (`jaPronto()`).
- **`npm audit --omit=dev --audit-level=high`**: só dependências de
  **runtime** (estão em 0). A árvore de *dev* do `electron-builder` tem
  advisories conhecidos (`tar`, `glob`, `minimatch`) e forçar a correção
  quebraria a cadeia de build por algo que roda só na máquina de quem
  empacota.
- **`schedule` (segunda, 06:00 UTC)**: roda semanalmente mesmo sem
  push — é o que detecta bit-rot e CVE nova sem depender de alguém
  commitar.
- Em falha, os screenshots do smoke e os logs viram **artefato**, para
  debugar sem ter que reproduzir localmente.
- `concurrency` cancela runs anteriores da mesma ref (evita fila).

### CI do instalador — o entregável

`.github/workflows/installer.yml` é **separado** do gate, porque valida
outra coisa: o gate testa o **código**, mas a **cadeia de empacotamento**
(`backend.spec` → PyInstaller → `extraResources` → `electron-builder` →
app) ninguém testava — se alguém quebrasse o spec, a CI ficava verde e o
instalador falharia só na mão de quem fosse distribuir.

- **Gatilhos**: push em `main`, tag `v*`, `workflow_dispatch` (manual) e
  semanal (domingo 07:00 UTC). Não roda em PR — o gate já cobre.
- **~8 min** (PyInstaller + electron-builder), com `timeout-minutes: 30`.
- **Valida em dois pontos**: o `backend.exe` recém-compilado precisa
  subir e responder `health`, e o backend **dentro do `win-unpacked`**
  precisa fazer o mesmo — é ali que um `_internal` incompleto aparece
  (o PyInstaller sozinho não acusaria).
- **Confere o layout**: `resources/backend/backend.exe`,
  `_internal/`, `tesseract.exe` e os idiomas `por`+`eng`.
- Publica o `.exe` como **artefato** (retenção de30 dias).

**Publicar uma release** é só tagar:

```bash
git tag v1.0.0
git push origin v1.0.0
```

O workflow detecta a tag, refaz o build, valida e cria a **GitHub
Release** com o `.exe` anexado (o corpo sai de `--generate-notes`, a
partir dos commits desde a release anterior). Sem build manual e sem
artefato perdido. As mudanças ficam registradas em [`CHANGELOG.md`](CHANGELOG.md).

### Logs

O backend grava `backend.log` (com rotação) no diretório definido por
`CREMEPE_LOG_DIR`; sem a variável, usa o diretório default da plataforma
(`%LOCALAPPDATA%\CREMEPE Office\logs` no Windows) e, em último caso, o
diretório temporário. O nível pode ser alterado com `LOG_LEVEL` (padrão
`INFO`).

---

## Gerar o instalador para Windows (distribuição)

O instalador final (`.exe`) inclui o frontend Electron, o backend Python empacotado como um executável único **e o Tesseract-OCR com os idiomas `por` + `eng`** (a feature de OCR funciona sem nada instalado no computador do usuário). **Nenhuma dependência externa (Python, Node.js ou Tesseract) é necessária** no computador do usuário final.

Única exceção: conversões que passam por **MS Word** (PDF/DOC e qualquer `.doc`) continuam exigindo o Word instalado — não é possível redistribuir.

### Pré‑requisitos para o build

- Python 3.9+ com `pip`
- Node.js 18+ com `npm`
- Windows (para gerar o instalador NSIS)
- **7‑Zip** (para extrair o Tesseract sem pedir elevação; `C:\Program Files\7-Zip\7z.exe` ou a variável `SEVEN_ZIP`)
- Internet na **primeira** execução (baixa o Tesseract e os idiomas; depois usa o cache em `vendor/.cache`)

### Passo a passo

1. **Ative o ambiente virtual Python** e instale todas as dependências (já deve ter feito no passo anterior):
   ```bash
   venv\Scripts\activate
   pip install -e .
   ```

2. **Instale o PyInstaller** (se ainda não estiver instalado):
   ```bash
   pip install pyinstaller
   ```

3. **Compile o backend para um único executável**:
   - O projeto **versiona** o arquivo `backend/backend.spec` (PyInstaller), que já aponta para `backend/__main__.py`. Ele **não** declara `datas`: a API é JSON pura — não existem pastas `templates/` nem `static/` neste backend.
   - Execute o comando abaixo **dentro da pasta `backend`**:
     ```bash
     cd backend
     ..\venv\Scripts\python.exe -m PyInstaller --noconfirm backend.spec
     ```
   - Após a conclusão, a pasta `backend/dist/backend/` conterá o
     `backend.exe` + `_internal/` (~167 MB — ignorado pelo Git).
     **One-dir, não one-file**: o one-file extraía ~167 MB para o temp
     **a cada execução** — medido, custava ~14 s de arranque (3,5 s no
     dev contra 17,6 s no exe), tempo todo gasto na splash.
   - Volte para a raiz do projeto:
     ```bash
     cd ..
     ```
   - **Validação rápida** (opcional, sem ocupar a porta do dev):
     ```bash
     set PORT=5001 && backend\dist\backend\backend.exe
     # em outro terminal: curl http://127.0.0.1:5001/api/health
     ```

4. **Instale as dependências de build do Electron** (se ainda não estiverem no `devDependencies`):
   ```bash
   npm install --save-dev electron-builder
   ```
   (O `package.json` já possui `electron-builder` configurado, mas verifique se está instalado.)

5. **Execute o build do instalador**:
   ```bash
   npm run dist
   ```
   O `predist` roda automaticamente antes: compila o TypeScript, gera o CSS **e prepara o Tesseract** (`npm run build:tesseract` → baixa o binário oficial + idiomas `por`/`eng` para `vendor/tesseract/`, com SHA256 fixado; é preciso internet só na primeira vez — depois usa o cache). Em seguida o `electron-builder` cria o instalador NSIS (Windows) na pasta `dist/`.

   > O script é `electron-builder --publish never` **de propósito**: sem
   > isso, ao detectar `CI=true` (GitHub Actions) ele liga a publicação
   > implícita e falha com *"GitHub Personal Access Token is not set"* —
   > erro que não aparece localmente, onde `CI` não existe.

6. **Localize o instalador**:
   - O arquivo gerado será algo como `dist/CREMEPE Office Setup.exe`.
   - Este instalador contém todo o aplicativo, o backend embutido **e a pasta `resources/tesseract/`**. Ao ser executado, o backend será iniciado automaticamente em segundo plano.

### Personalização do build

- O ícone do aplicativo pode ser definido em `frontend/assets/icon.ico` (referenciado no `package.json`).
- Para alterar o nome do produto ou outras configurações, edite a seção `"build"` no `package.json`.
- O backend é copiado para a pasta de recursos do Electron via `extraResources`; o código em `frontend/main.ts` (bundle em `frontend/dist/main.js`) já detecta o ambiente de produção e inicia o `backend.exe` corretamente.

### Solução de problemas comuns

- **Erro ao compilar o backend com PyInstaller**: nas dependências atuais (pikepdf, cryptography, PyMuPDF, pdf2docx...) o build **compila limpo**, sem `--hidden-import`. Se você adicionar dependências novas e o exe falhar ao iniciar, adicione os imports em `backend/backend.spec` (`hiddenimports`) ou instale `pyinstaller-hooks-contrib`.
- **O instalador não inicia o backend**: verifique se `resources/backend/` existe dentro do app instalado (layout one-dir; o legado one-file teria `resources/backend.exe`). O caminho usado em `frontend/main.ts` (`process.resourcesPath`) deve apontar para o local correto.
- **OCR diz que o Tesseract não foi encontrado**: no app instalado a pasta `resources/tesseract/` deveria existir (instalação incompleta — refaça o build); em desenvolvimento rode `npm run build:tesseract`. Quem já tem o Tesseract instalado no sistema continua funcionando como alternativa.
- **`build:tesseract` falha com "7-Zip nao encontrado"**: instale o 7‑Zip ou defina `SEVEN_ZIP` apontando para o `7z.exe`. (O instalador do Tesseract pediria elevação de administrador; extrair com 7‑Zip evita isso.)
- **Porta 5000 em uso**: a porta é definida em **`frontend/config.json`**
  (fonte única — o Electron, o `start-backend` e o smoke leem dali). Troque
  `porta` ali; o `PORT` do Python é só o default do servidor e é sobrescrito
  pelo Electron.

---

## Segurança

- O backend escuta **apenas** em `127.0.0.1` (não é exposto na rede local).
- Debug (reloader + debugger do Werkzeug) fica **desligado** por padrão; em produção (`backend.exe`) nunca é ativado.
- Erros inesperados respondem `500` com mensagem genérica; o traceback fica apenas no `backend.log`.
- Interface, **Tailwind** (CSS gerado), **Lucide** e pdf.js ficam locais (`frontend/css/`, `frontend/vendor/`) — **nenhum recurso é baixado de CDN**, o app funciona offline.
- **Content-Security-Policy** via `<meta>` em `index.html` e `splash.html`: scripts só locais (`script-src 'self'`, sem `unsafe-inline`), objetos bloqueados e conexões restritas à API em `127.0.0.1` — scripts injetados (ex.: por nomes de arquivo maliciosos) não executam.

---

## Estrutura do Projeto (resumida)

```
cremepe-office/
├── backend/                # Código Python (Flask)
│   ├── app.py              # Aplicação principal
│   ├── __main__.py         # Ponto de entrada para PyInstaller
│   ├── config/             # Configurações
│   ├── controllers/        # Lógica de negócio
│   ├── services/           # Processadores de domínio (PDF, Word, Excel, arquivos)
│   ├── routes/             # Endpoints da API
│   └── utils/              # Erros globais, validação, jobs, logging
├── frontend/               # Código Electron (HTML/CSS/TS)
│   ├── index.html          # Página principal
│   ├── main.ts             # Processo principal do Electron (fonte)
│   ├── preload.ts          # Ponte segura entre main e renderer (fonte)
│   ├── dist/               # Bundles gerados pelo esbuild (versionados)
│   ├── assets/             # Imagens, ícones
│   ├── css/                # input.css (fonte) + tailwind.css (gerado)
│   ├── vendor/             # pdf.js e Lucide locais (offline)
│   ├── types/              # Tipos globais (globals.d.ts)
│   └── js/                 # TypeScript do renderer (módulos ES)
│       ├── app.ts          # Entry point do renderer
│       ├── api.ts          # Cliente HTTP + polling de jobs
│       └── modules/        # Features por domínio (pdf/, word/, excel/, file/)
├── tests/                  # Suíte pytest (unit + integração)
├── scripts/                # build-ts.js, check_frontend_classes.py, run-backend.ts
├── tsconfig.json           # TypeScript strict (noEmit, resolução bundler)
├── eslint.config.mjs       # Configuração do ESLint (typescript-eslint)
├── package.json            # Dependências Node e scripts (dev, lint, dist)
├── pyproject.toml           # Metadados e dependências Python (fonte única)
└── README.md               # Este arquivo
```

---

## Licença

Este projeto é de uso interno do CREMEPE. Para mais informações, entre em contato com a equipe de desenvolvimento.
