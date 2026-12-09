import { beforeEach, describe, expect, it, vi } from 'vitest';
import { API } from '../api.js';

/**
 * Pós-operação: quando o backend anexa `validation.valid === false`
 * (saída corrompida detectada pelo validate_pdf automático), o
 * frontend precisa avisar — toast, não log (o usuário pode ter
 * trocado de tela).
 */

const OK = { success: true, output_path: '/x/out.pdf' };
const CORROMPIDO = {
    success: true,
    output_path: '/x/out.pdf',
    validation: {
        valid: false,
        checked: 1,
        issues: ['fluxos: pág.67: /Contents é dicionário, não stream'],
    },
};
const VALIDO = {
    success: true,
    output_path: '/x/out.pdf',
    validation: { valid: true, checked: 1 },
};

function mockFetch(resposta: unknown) {
    const fn = vi.fn(async () => ({
        ok: true,
        json: async () => resposta,
    }) as Response);
    vi.stubGlobal('fetch', fn);
    return fn;
}

const toastVisivel = () => document.getElementById('toast');
const toastTexto = () => toastVisivel()?.textContent || '';

describe('aviso de saída corrompida pós-operação', () => {
    beforeEach(() => {
        document.body.innerHTML = '';
        vi.useFakeTimers();
    });

    it('saída corrompida mostra toast com o problema', async () => {
        mockFetch(CORROMPIDO);

        await API.pdf.compress({ input_path: 'a.pdf', output_path: 'b.pdf' });

        expect(toastVisivel()).toBeTruthy();
        expect(toastTexto()).toContain('Saída com problemas');
        expect(toastTexto()).toContain('/Contents é dicionário');
    });

    it('saída íntegra NÃO mostra toast', async () => {
        mockFetch(VALIDO);

        await API.pdf.compress({ input_path: 'a.pdf', output_path: 'b.pdf' });

        expect(toastVisivel()).toBeNull();
    });

    it('sem campo validation não mostra toast (operação não-PDF)', async () => {
        mockFetch(OK);

        await API.pdf.compress({ input_path: 'a.pdf', output_path: 'b.pdf' });

        expect(toastVisivel()).toBeNull();
    });

    it('validation.valid=true não mostra toast', async () => {
        mockFetch({ ...OK, validation: { valid: true, checked: 2 } });

        await API.pdf.merge({ pdf_paths: ['a.pdf'], output_path: 'b.pdf' });

        expect(toastVisivel()).toBeNull();
    });

    it('aviso usa mensagem genérica quando não há issues', async () => {
        mockFetch({
            success: true,
            output_path: '/x/out.pdf',
            validation: { valid: false, checked: 1 },
        });

        await API.pdf.compress({ input_path: 'a.pdf', output_path: 'b.pdf' });

        expect(toastTexto()).toContain('corrompido');
    });

    it('o toast some sozinho (não bloqueia)', async () => {
        mockFetch(CORROMPIDO);

        await API.pdf.compress({ input_path: 'a.pdf', output_path: 'b.pdf' });
        expect(toastVisivel()!.style.display).toBe('block');

        vi.advanceTimersByTime(5100);
        expect(toastVisivel()!.style.display).toBe('none');
    });
});
