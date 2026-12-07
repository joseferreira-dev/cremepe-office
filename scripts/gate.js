// Gate unico do projeto: roda TODOS os gates em ordem e falha no
// primeiro erro. Evita pular um passo quando se muda codigo.
//
//   npm run gate
//
// Etapas (estaticas primeiro — rapidas; smoke depois — mata
// electron/python na limpeza; por ultimo os gates de backend):
//   1 typecheck      npx tsc --noEmit
//   2 lint           npx eslint frontend/**/*.ts
//   3 test:frontend  vitest run (unitarios do renderer, jsdom)
//   4 build:ts       esbuild (4 alvos)
//   5 build:css      tailwind (input.css -> tailwind.css)
//   6 check:classes  classes dos templates existem no CSS gerado
//   7 contrast       contraste WCAG das bordas/controles (scripts/contrast.py)
//   8 smoke          UI real em Electron (CDP)
//   9 pytest         suite do backend
//   10 audit         auditoria funcional49/49 (scripts/audit_functional.py)
const { spawnSync } = require('child_process');
const { existsSync } = require('fs');
const path = require('path');

const RAIZ = path.join(__dirname, '..');

// Python do venv quando existe (pytest/audit moram la); senao o do PATH.
const venvPy = process.platform === 'win32'
    ? path.join(RAIZ, 'venv', 'Scripts', 'python.exe')
    : path.join(RAIZ, 'venv', 'bin', 'python');
const python = existsSync(venvPy) ? venvPy : 'python';

// shell:true no Windows: npx/npm sao .cmd e precisam do shell.
const WIN = process.platform === 'win32';

const ETAPAS = [
    ['typecheck', 'npx', ['tsc', '--noEmit']],
    ['lint', 'npx', ['eslint', 'frontend/**/*.ts']],
    ['test:frontend', 'npm', ['run', 'test:frontend']],
    ['build:ts', 'npm', ['run', 'build:ts']],
    ['build:css', 'npm', ['run', 'build:css']],
    ['check:classes', python, ['scripts/check_frontend_classes.py']],
    ['contrast', python, ['scripts/contrast.py']],
    ['smoke (UI)', 'npm', ['run', 'smoke']],
    ['pytest (backend)', python, ['-m', 'pytest', '-q',
        '--cov=backend', '--cov-report=term:skip-covered',
        // piso medido em12/2026 =68%; margem para deriva, mas trava
        // regressão (apagar teste derruba abaixo e o gate falha)
        '--cov-fail-under=65']],
    ['audit funcional', python, ['scripts/audit_functional.py']],
];

console.log(`[gate] ${ETAPAS.length} etapas, python=${python}`);

for (const [nome, cmd, args] of ETAPAS) {
    console.log(`\n========== ${nome} ==========`);
    const ini = Date.now();
    const r = spawnSync(cmd, args, { stdio: 'inherit', cwd: RAIZ, shell: WIN });
    const seg = ((Date.now() - ini) / 1000).toFixed(1);
    if (r.status !== 0) {
        console.error(`\n[GATE] FALHOU: ${nome} (exit ${r.status}, ${seg}s)`);
        console.error('[gate] parou no primeiro erro — corrija e rode de novo.');
        process.exit(1);
    }
    console.log(`[gate] ok: ${nome} (${seg}s)`);
}

console.log('\n[GATE] TODOS VERDES');
