import { beforeEach, describe, expect, it, vi } from 'vitest';
import { initGlobalSearch } from '../search.js';

function montar(): HTMLInputElement {
    document.body.innerHTML = `
        <div id="global-search-wrap">
            <input id="global-search" aria-expanded="false">
            <div id="global-search-results" hidden></div>
        </div>`;
    (window as unknown as { navigateTo: unknown }).navigateTo = vi.fn();
    initGlobalSearch();
    return document.getElementById('global-search') as HTMLInputElement;
}

const digitar = (input: HTMLInputElement, valor: string) => {
    input.value = valor;
    input.dispatchEvent(new Event('input', { bubbles: true }));
};

const teclar = (input: HTMLInputElement, key: string, init: KeyboardEventInit = {}) =>
    input.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, ...init }));

const navecou = () =>
    (window.navigateTo as ReturnType<typeof vi.fn>).mock.calls;

describe('busca global (Ctrl+K)', () => {
    beforeEach(() => {
        document.body.innerHTML = '';
        (window as unknown as { navigateTo?: unknown }).navigateTo = undefined;
    });

    it('não lança quando os elementos não existem', () => {
        expect(() => initGlobalSearch()).not.toThrow();
    });

    it('filtra o catálogo e abre o dropdown', () => {
        const input = montar();
        digitar(input, 'numerar');

        const itens = document.querySelectorAll('.gs-item');
        expect(itens.length).toBeGreaterThan(0);
        expect(document.querySelector('.gs-title')!.textContent)
            .toContain('Numerar');
        expect(document.getElementById('global-search')!.getAttribute('aria-expanded'))
            .toBe('true');
    });

    it('normaliza acentos e caixa: "PAGINA" acha "Páginas"', () => {
        const input = montar();
        digitar(input, 'PAGINA');
        expect(document.querySelectorAll('.gs-item').length).toBeGreaterThan(0);
    });

    it('termo sem resultado mostra a mensagem de vazio', () => {
        const input = montar();
        digitar(input, 'zzzznaoexiste');
        expect(document.querySelectorAll('.gs-item').length).toBe(0);
        expect(document.querySelector('.gs-empty')).toBeTruthy();
    });

    it('consulta vazia fecha o dropdown', () => {
        const input = montar();
        digitar(input, 'numerar');
        digitar(input, '');
        expect(document.getElementById('global-search-results')!.hidden).toBe(true);
        expect(input.getAttribute('aria-expanded')).toBe('false');
    });

    it('Enter navega para o PRIMEIRO resultado e limpa o campo', () => {
        const input = montar();
        digitar(input, 'numerar');
        teclar(input, 'Enter');

        const chamadas = navecou();
        expect(chamadas.length).toBe(1);
        expect(chamadas[0][0]).toBe('pdf');
        expect(chamadas[0][1]).toBe('add-page-numbers');
        expect(input.value).toBe('');
        expect(document.getElementById('global-search-results')!.hidden).toBe(true);
    });

    it('Escape fecha sem navegar', () => {
        const input = montar();
        digitar(input, 'numerar');
        teclar(input, 'Escape');

        expect(navecou().length).toBe(0);
        expect(input.value).toBe('');
        expect(document.getElementById('global-search-results')!.hidden).toBe(true);
    });

    it('clique num resultado navega', () => {
        const input = montar();
        digitar(input, 'numerar');
        document.querySelector<HTMLElement>('.gs-item')!.click();

        expect(navecou().length).toBe(1);
        expect(document.getElementById('global-search-results')!.hidden).toBe(true);
    });
});
