# CREMEPE Office

[![CI](https://github.com/joseferreira-dev/cremepe-office/actions/workflows/ci.yml/badge.svg)](https://github.com/joseferreira-dev/cremepe-office/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/joseferreira-dev/cremepe-office)](https://github.com/joseferreira-dev/cremepe-office/releases)

Aplicação desktop para gerenciar arquivos, PDFs, documentos Word e planilhas Excel.

## Tecnologias

- **Frontend**: Electron + TypeScript + Tailwind CSS (tudo local, funciona offline)
- **Backend**: Python + Flask, escutando apenas em `http://127.0.0.1:5000`
- **Empacotamento**: PyInstaller + electron-builder (gera o instalador `.exe`)
- **OCR**: Tesseract com idiomas `por` e `eng` (embutido no instalador)

## Funcionalidades

**Arquivos**
- Coletar, renomear em lote, organizar por extensão
- Detectar e remover duplicatas
- Comparar e sincronizar pastas
- Compactar e extrair (ZIP, 7z, RAR, TAR)
- Gerenciar atributos (datas, permissões, oculto)
- Gerar relatório de estrutura de diretórios

**PDF**
- Mesclar, dividir (por intervalo ou tamanho), extrair e remover páginas
- Comprimir sem degradar a qualidade das imagens
- Validar integridade (detecta corrupção e referências quebradas)
- Converter para Word e imagens; numerar páginas
- Proteger com senha; OCR (texto e versão pesquisável)

**Word**
- Juntar documentos, converter (PDF, HTML, TXT), comparar
- Extrair imagens, inserir marca d'água e caminho do arquivo

**Excel**
- Consolidar planilhas, extrair células, dividir por coluna, separar abas

**Geral**
- Desfazer operações destrutivas (renomear, organizar, sincronizar) com prévia
- Busca global de funcionalidades (Ctrl+K)
- Avisos não-bloqueantes (sem `alert()` que congela a interface)

> **Conversões Word**: `txt` e `html` funcionam sem o Microsoft Word.
> Conversões para PDF/DOC exigem o Word instalado.

## Como executar (desenvolvimento)

**Pré-requisitos**: Python 3.9+, Node.js 18+.

```bash
# 1. Clonar e entrar na pasta
git clone <url>
cd cremepe-office

# 2. Preparar o backend
python -m venv venv
venv\Scripts\activate        # Windows
pip install -e .

# 3. Preparar o frontend
npm install

# 4. Executar (backend + Electron juntos)
npm run dev
```

Ou em terminais separados:

```bash
npm run start-backend   # backend Flask
npm start               # Electron
```

> A porta do backend é definida em `frontend/config.json` (padrão `5000`).

## Testes e qualidade

```bash
npm run gate            # gate completo (10 etapas, ~2 min)
```

O gate roda, nesta ordem: typecheck · lint · testes de frontend ·
build do TypeScript · build do CSS · verificação de classes ·
contraste WCAG · smoke test (Electron real) · pytest · auditoria funcional.

Para rodar etapas individualmente:

```bash
pytest                          # testes do backend (229 testes)
npm run test:frontend           # testes do frontend (105 testes)
npm run lint                    # ESLint
npm run typecheck               # verificação de tipos
npm run contrast                # contraste WCAG
```

> Os números de cobertura são **pisos, não metas** — travam a regressão.
> O frontend tem cobertura baixa porque a maior parte é montagem de UI,
> coberta pelo smoke test.

## CI (GitHub Actions)

- **`ci.yml`**: roda o gate completo a cada push e pull request.
- **`installer.yml`**: builda e valida o instalador a cada push em `main`,
  em tags `v*` e semanalmente. Publica o `.exe` como artefato.

## Gerar o instalador

O instalador inclui o frontend, o backend Python e o Tesseract —
**nenhuma dependência externa é necessária** no computador do usuário.

**Pré-requisitos**: Windows, Python 3.9+, Node.js 18+, 7-Zip.

```bash
npm run dist
```

O instalador é gerado em `dist/`.

### Publicar uma release

```bash
git tag v1.0.0
git push origin v1.0.0
```

O workflow detecta a tag, builda, valida e cria a **GitHub Release**
com o `.exe` anexado automaticamente.

## Estrutura do projeto

```
cremepe-office/
├── backend/                # API Python (Flask)
│   ├── app.py              # Aplicação principal
│   ├── controllers/        # Lógica de negócio
│   ├── services/           # Processadores (PDF, Word, Excel, arquivos)
│   ├── routes/             # Endpoints da API
│   └── utils/              # Erros, validação, jobs, logging
├── frontend/               # Electron + TypeScript
│   ├── index.html          # Página principal
│   ├── main.ts             # Processo principal do Electron
│   ├── js/                 # Código do renderer
│   │   └── modules/        # Features por domínio (pdf/, word/, excel/, file/)
│   ├── css/                # Estilos (input.css → tailwind.css)
│   └── vendor/             # pdf.js, Lucide, fontes (offline)
├── tests/                  # Suíte pytest
├── scripts/                # Scripts de build e validação
└── .github/workflows/      # CI (gate + instalador)
```

## Segurança

- Backend escuta **apenas** em `127.0.0.1` (não é exposto na rede).
- Debug desligado por padrão; em produção nunca é ativado.
- **Content-Security-Policy** restrita — scripts injetados não executam.
- Todos os recursos (CSS, ícones, fontes) são locais — **funciona offline**.

## Logs

O backend grava `backend.log` no diretório definido por `CREMEPE_LOG_DIR`
(padrão: `%LOCALAPPDATA%\CREMEPE Office\logs` no Windows).
O nível pode ser alterado com `LOG_LEVEL` (padrão `INFO`).

## Licença

Uso interno do CREMEPE. Para mais informações, entre em contato com a
equipe de desenvolvimento.
