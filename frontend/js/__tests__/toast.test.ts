import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { aviso } from '../toast.js';

/**
 * toast.ts existe por causa do alert(): no Electron ele é síncrono e
 * congela a UI até o clique no modal. Os testes provam o que o alert()
 * NUNCA faria — sumir sozinho, sem ninguém clicar.
 */
describe('aviso (toast não-bloqueante)', () => {
    beforeEach(() => {
        document.body.innerHTML = '';
        vi.useFakeTimers();
    });
    afterEach(() => vi.useRealTimers());

    it('cria o elemento com role=alert na primeira chamada', () => {
        aviso('deu ruim');
        const el = document.getElementById('toast');
        expect(el).toBeTruthy();
        expect(el!.getAttribute('role')).toBe('alert');
        expect(el!.getAttribute('aria-live')).toBe('assertive');
        expect(el!.style.display).toBe('block');
        expect(el!.textContent).toBe('deu ruim');
    });

    it('reaproveita o MESMO elemento (não duplica)', () => {
        aviso('um');
        aviso('dois');
        expect(document.querySelectorAll('#toast').length).toBe(1);
        expect(document.getElementById('toast')!.textContent).toBe('dois');
    });

    it('usa textContent — HTML na mensagem vira texto literal', () => {
        aviso('<b>negrito</b> <script>alert(1)</script>');
        const el = document.getElementById('toast')!;
        expect(el.querySelector('b')).toBeNull();
        expect(el.querySelector('script')).toBeNull();
        expect(el.textContent).toContain('<script>');
    });

    it('some sozinho após o TTL, sem nenhum clique', () => {
        aviso('oi');
        expect(document.getElementById('toast')!.style.display).toBe('block');

        vi.advanceTimersByTime(4999);
        expect(document.getElementById('toast')!.style.display).toBe('block');

        vi.advanceTimersByTime(2);   // passou de5000
        expect(document.getElementById('toast')!.style.display).toBe('none');
    });

    it('um aviso novo reinicia a contagem (não some no meio da leitura)', () => {
        aviso('primeiro');
        vi.advanceTimersByTime(4000);
        aviso('segundo');            // mata o timer anterior e recomeça

        vi.advanceTimersByTime(4000); //8s do1o,4s do2o
        expect(document.getElementById('toast')!.style.display).toBe('block');

        vi.advanceTimersByTime(1100); // passou dos5000 do2o
        expect(document.getElementById('toast')!.style.display).toBe('none');
    });
});
