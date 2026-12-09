import { defineConfig } from 'vitest/config';

/**
 * Testes unitários do frontend (`npm run test:frontend`).
 *
 * - environment jsdom: toast/undo/search mexem em DOM de verdade
 * - include restrito a frontend/js: é onde vive o código do renderer
 *
 * Os módulos importam com extensão `.js` apontando para `.ts`
 * (`./favorites.js` -> `favorites.ts`), como o esbuild resolve no
 * build — o Vite/Vitest faz a mesma troca para arquivos TS.
 */
export default defineConfig({
    test: {
        environment: 'jsdom',
        include: ['frontend/js/**/*.test.ts'],
        // Sem isso o setup de DOM antecipado não pega imports de módulos
        // que tocam window no carregamento.
        environmentOptions: { jsdom: { url: 'http://localhost/' } },
        coverage: {
            provider: 'v8',
            reporter: ['text'],
            // Piso, não meta: medido em12/2026 =10,94% linhas (11 arquivos
            // com teste unitário: search, undo, toast, favorites, meta,
            // feature, contexto, activities, file/utils, api-parcial).
            // Serve para NÃO REGREDIR — se alguém apagar teste ou entrar
            // módulo grande sem teste, o gate falha.
            thresholds: { statements: 10, lines: 10 },
        },
    },
});
