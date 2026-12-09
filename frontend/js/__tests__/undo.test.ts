import { beforeEach, describe, expect, it, vi } from 'vitest';
import { API } from '../api.js';
import { initUndo } from '../undo.js';

/**
 * undo.ts é o que transforma uma operação destrutiva em algo desfazível.
 * O caminho testado aqui é o REAL: API.file.rename -> hook aposPost do
 * api.ts -> a barra aparece -> clique em Desfazer -> POST /undo-last.
 */
const RENAME_OK = { success: true, renamed_count: 2 };
const UNDO_OK = {
    success: true, ok: true, restaurados: 2, total: 2,
    erros: [], operacao: 'rename',
};
const PREVIA_OK = {
    success: true, operacao: 'rename', total: 2,
    itens: [
        { tipo: 'renomear', de: '/docs/relatorio.txt', para: '/docs/final_relatorio.txt' },
        { tipo: 'renomear', de: '/docs/contrato.txt', para: '/docs/final_contrato.txt' },
    ],
};

/** fetch falso que responde por trecho de URL. */
function mockFetch(respostas: Record<string, unknown>) {
    // a prévia é chamada em TODA operação — entra por padrão
    const todos: Record<string, unknown> = {
        '/files/undo-preview': PREVIA_OK, ...respostas,
    };
    const fn = vi.fn(async (url: unknown) => {
        const alvo = String(url);
        const chave = Object.keys(todos).find((k) => alvo.includes(k));
        if (!chave) throw new Error(`url inesperada no teste: ${alvo}`);
        return {
            ok: true,
            json: async () => todos[chave],
        } as Response;
    });
    vi.stubGlobal('fetch', fn);
    return fn;
}

function montarBarra(): void {
    document.body.innerHTML = `
        <div id="undo-bar" style="display:none;">
            <div id="undo-label"></div>
            <div id="undo-hint"></div>
            <details id="undo-detalhes" style="display:none;">
                <summary>O que será desfeito</summary>
                <ul id="undo-lista"></ul>
            </details>
            <button id="undo-go"></button>
            <button id="undo-close"></button>
        </div>`;
}

const barraVisivel = () =>
    document.getElementById('undo-bar')!.style.display === 'block';
const rotulo = () => document.getElementById('undo-label')!.textContent || '';

describe('undo (barra de desfazer)', () => {
    beforeEach(() => {
        montarBarra();
        initUndo();
    });

    it('rename com sucesso -> a barra aparece com a contagem', async () => {
        mockFetch({ '/files/rename': RENAME_OK });

        await API.file.rename({ file_paths: ['a.txt'], prefix: 'x_' });

        expect(barraVisivel()).toBe(true);
        expect(rotulo()).toContain('Renomear em Lote');
        expect(rotulo()).toContain('2 arquivos alterados');
    });

    it('operação NÃO destrutiva não oferece desfazer', async () => {
        mockFetch({ '/pdf/info': { success: true, pages: 3 } });

        await API.pdf.info({ pdf_path: 'x.pdf' });

        expect(barraVisivel()).toBe(false);
    });

    it('clicar em Desfazer chama /undo-last e mostra o resultado', async () => {
        mockFetch({
            '/files/rename': RENAME_OK,
            '/files/undo-last': UNDO_OK,
        });
        await API.file.rename({ file_paths: ['a.txt'] });
        expect(barraVisivel()).toBe(true);

        document.getElementById('undo-go')!.click();
        await vi.waitFor(() =>
            expect(rotulo()).toContain('Desfeito'));

        expect(rotulo()).toContain('2 de 2');
        // nada mais a desfazer -> o botão some
        expect(document.getElementById('undo-go')!.style.display).toBe('none');
    });

    it('desfazer parcial mantém o botão vivo para nova tentativa', async () => {
        mockFetch({
            '/files/rename': RENAME_OK,
            '/files/undo-last': {
                success: true, ok: false, restaurados: 1, total: 3,
                erros: ['não encontrado: b.txt'], operacao: 'rename',
            },
        });
        await API.file.rename({ file_paths: ['a.txt'] });

        document.getElementById('undo-go')!.click();
        await vi.waitFor(() =>
            expect(rotulo()).toContain('parcial'));

        expect(rotulo()).toContain('1 de 3');
        expect(document.getElementById('undo-go')!.style.display).not.toBe('none');
        expect(document.getElementById('undo-hint')!.textContent)
            .toContain('não encontrado');
    });

    it('mostra a prévia: QUAIS arquivos serão desfeitos', async () => {
        mockFetch({ '/files/rename': RENAME_OK });
        await API.file.rename({ file_paths: ['a.txt'] });

        const det = document.getElementById('undo-detalhes')!;
        const lista = document.getElementById('undo-lista')!;
        await vi.waitFor(() => expect(det.style.display).toBe(''));
        expect(lista.children.length).toBe(2);
        expect(lista.textContent).toContain('relatorio.txt → final_relatorio.txt');
        expect(lista.textContent).toContain('contrato.txt');
    });

    it('sem prévia disponível a barra continua funcionando', async () => {
        // o endpoint falha -> a prévia some, mas a barra NÃO pode sumir
        mockFetch({
            '/files/undo-preview': { success: false, error: 'x' },
            '/files/rename': RENAME_OK,
        });
        await API.file.rename({ file_paths: ['a.txt'] });

        expect(barraVisivel()).toBe(true);
        expect(document.getElementById('undo-detalhes')!.style.display).toBe('none');
    });

    it('o botão Fechar esconde a barra', async () => {
        mockFetch({ '/files/rename': RENAME_OK });
        await API.file.rename({ file_paths: ['a.txt'] });
        expect(barraVisivel()).toBe(true);

        document.getElementById('undo-close')!.click();
        expect(barraVisivel()).toBe(false);
    });
});
