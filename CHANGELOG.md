# Changelog

Todas as mudanças notáveis do **CREMEPE Office**, com data (`AAAA-MM-DD`).
Formato inspirado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/).

## [1.0.0] - 2026-12-09

Primeira versão **documentada** — o estado atual do produto, mais as
melhorias e correções acumuladas até aqui. É a versão que sai em
`CREMEPE OFFICE Setup 1.0.0.exe`.

### Adicionado

- **Instalador Windows auto-contido** — Electron + backend Python
  empacotado + Tesseract-OCR (`por`/`eng`). Nada externo é necessário
  no computador do usuário (exceção: conversões que passam por MS Word).
- **Desfazer de operações destrutivas** — renomear em lote, renomear por
  conteúdo, organizar por extensão e sincronizar gravam um diário; a
  **barra global de desfazer** mostra **prévia** do que será alterado
  antes do clique e funciona mesmo após trocar de tela.
- **Aviso não-bloqueante** (`aviso()`) no lugar dos `alert()`, que
  congelavam o renderer do Electron.
- **Gate único de10 etapas** (`npm run gate`): typecheck, lint, testes
  de frontend, builds, classes, contraste, smoke, pytest e auditoria.
- **CI no GitHub Actions** — gate a cada push/PR + semanal; e um
  workflow separado que **constroi e valida o instalador** (sobe o
  `backend.exe`, confere o layout empacotado e publica o `.exe` como
  artefato).
- **Testes de frontend** (Vitest + jsdom) e **cobertura com piso**
  (backend 67,5% · frontend 6,75%) — pisos, não metas: travam regressão.
- **`npm run contrast`** — razão WCAG do tema, lendo o CSS gerado **e
  as bordas reais do `input.css`**; é etapa do gate.
- **axe-core no smoke** — acessibilidade automatizada em cada tela,
  falhando em `critical`/`serious`.

### Corrigido

- **Compressão de PDF não degrada mais as imagens.** O padrão mantém a
  resolução e só reotimiza quando isso reduz o tamanho (medido: PSNR
  25 → 37 dB). "Redimensionar imagens" virou opt-in, com pisos de
  300/220/150 DPI.
- **Arranque do app empacotado: 17,6s → 2,7s** (PyInstaller *one-dir*,
  que não extrai ~361 MB a cada boot) — e o instalador encolheu de
  296,4 para 279,6 MB.
- **Busca global**: limpar o campo reabria o dropdown com
  `Nenhuma funcionalidade para ""`.
- **Diário de desfazer**: ids únicos (operações no mesmo segundo se
  confundiam), gravação atômica (`.tmp` + `os.replace`) e operações
  cujos arquivos sumiram não bloqueiam mais o desfazer real.
- **`alert()` bloqueando o renderer** —5 ocorrências trocadas por aviso.
- **Bug intermitente do smoke** —6 `sleep` fixos viraram esperas de
  condição (36 runs seguidos verdes depois).
- **Contraste** — texto (AA4,5:1) e bordas/controles (1.4.11,3:1)
  passam; o token `--color-line` é o mais claro que satisfaz o não-texto.
- **Porta do backend em fonte única** (`frontend/config.json`).
- **Dependências de runtime sem vulnerabilidade conhecida** (verificado
  por CI a cada push).

### Nota sobre acessibilidade

Além do contraste e do axe, a reordenação dos cards da Home e dos itens
do Mesclar PDF agora funciona **por teclado** (`Alt`+`↑`/`↓`), com foco
devolvido após o re-render e a nova posição anunciada.
