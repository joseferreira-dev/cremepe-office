import { beforeEach, describe, expect, it, vi } from 'vitest';
import { Feature, escapeHtml } from '../modules/feature.js';

/**
 * feature.ts: escapeHtml é CRÍTICO de segurança (nomes de arquivo com
 * <img onerror> viram XSS sem ele); a classe Feature gerencia listeners
 * e timers rastreados que precisam morrer em destroy().
 */

describe('escapeHtml', () => {
    it('escapa os5 caracteres perigosos', () => {
        expect(escapeHtml('<script>alert(1)</script>'))
            .toBe('&lt;script&gt;alert(1)&lt;/script&gt;');
        expect(escapeHtml('a & b')).toBe('a &amp; b');
        expect(escapeHtml('"aspas"')).toBe('&quot;aspas&quot;');
        expect(escapeHtml("'aspas'")).toBe('&#39;aspas&#39;');
    });

    it('preserva texto comum e acentos', () => {
        expect(escapeHtml('relatório_final.pdf')).toBe('relatório_final.pdf');
        expect(escapeHtml('a<b>c')).toBe('a&lt;b&gt;c');
    });

    it('lida com null/undefined/numeros sem lançar', () => {
        expect(escapeHtml(null)).toBe('');
        expect(escapeHtml(undefined)).toBe('');
        expect(escapeHtml(0)).toBe('0');
        expect(escapeHtml(42)).toBe('42');
    });

    it('impede XSS em nome de arquivo', () => {
        // caso real: arquivo chamado assim na listagem de arquivos
        const malicioso = '<img src=x onerror=alert(1)>.pdf';
        const seguro = escapeHtml(malicioso);
        expect(seguro).not.toContain('<img');
        expect(seguro).toContain('&lt;img');
        expect(seguro).toContain('onerror=alert(1)'); // texto literal, seguro
    });

    it('não quebra atributos HTML com aspas', () => {
        // se o escape de " falhasse, o atributo quebraria
        const comAspas = 'a"b\'c';
        const html = `<div title="${escapeHtml(comAspas)}"></div>`;
        expect(html).toBe('<div title="a&quot;b&#39;c"></div>');
    });
});

describe('Feature (classe base)', () => {
    let container: HTMLElement;

    beforeEach(() => {
        document.body.innerHTML = '<div id="tela"></div>';
        container = document.getElementById('tela')!;
    });

    it('gera logId e progressId a partir do prefixo', () => {
        const f = new Feature('compress');
        expect(f.prefix).toBe('compress');
        expect(f.logId).toBe('compress-log');
        expect(f.progressId).toBe('compress-progress');
    });

    it('on() registra e destroy() remove o listener', () => {
        const f = new Feature('x');
        const alvo = document.createElement('div');
        const handler = vi.fn();

        f.on(alvo, 'click', handler);
        alvo.click();
        expect(handler).toHaveBeenCalledTimes(1);

        f.destroy();
        alvo.click();
        expect(handler).toHaveBeenCalledTimes(1); // não chamou de novo
        expect(f._listeners).toHaveLength(0);
    });

    it('setTimeout rastreado é cancelado em destroy()', () => {
        vi.useFakeTimers();
        try {
            const f = new Feature('x');
            const chamado = vi.fn();
            f.setTimeout(chamado, 100);

            f.destroy();
            vi.advanceTimersByTime(200);
            expect(chamado).not.toHaveBeenCalled();
            expect(f._timers).toHaveLength(0);
        } finally {
            vi.useRealTimers();
        }
    });

    it('setTimeout rastreado EXECUTA normalmente sem destroy', () => {
        vi.useFakeTimers();
        try {
            const f = new Feature('x');
            const chamado = vi.fn();
            f.setTimeout(chamado, 50);

            vi.advanceTimersByTime(60);
            expect(chamado).toHaveBeenCalledTimes(1);
            // o timer expirado sai da lista rastreada
            expect(f._timers).toHaveLength(0);
        } finally {
            vi.useRealTimers();
        }
    });

    it('clearTimeout() cancela um timer específico', () => {
        vi.useFakeTimers();
        try {
            const f = new Feature('x');
            const chamado = vi.fn();
            const id = f.setTimeout(chamado, 50);
            f.clearTimeout(id);

            vi.advanceTimersByTime(100);
            expect(chamado).not.toHaveBeenCalled();
            expect(f._timers).toHaveLength(0);
        } finally {
            vi.useRealTimers();
        }
    });

    it('progressHTML monta barra com o id correto e botão cancelar', () => {
        const f = new Feature('ocr');
        const html = f.progressHTML();
        expect(html).toContain('id="ocr-progress"');
        expect(html).toContain('progress-cancel');
        expect(html).toContain('width:0%');
    });

    it('logHTML monta área de log com rótulo padrão e customizado', () => {
        const f = new Feature('ocr');
        expect(f.logHTML()).toContain('LOG DE OPERAÇÕES');
        expect(f.logHTML()).toContain('id="ocr-log"');
        expect(f.logHTML('MEU LOG')).toContain('MEU LOG');
    });

    it('log() adiciona linhas na área e clearLog() limpa', () => {
        const f = new Feature('ocr');
        container.innerHTML = f.logHTML();

        f.log('passo 1');
        f.log('passo 2');
        const area = document.getElementById('ocr-log')!;
        expect(area.querySelectorAll('p').length).toBe(2);
        expect(area.textContent).toContain('passo 1');

        f.clearLog();
        expect(area.querySelectorAll('p').length).toBe(0);
    });

    it('log() em área inexistente é no-op (não lança)', () => {
        const f = new Feature('inexistente');
        expect(() => f.log('oi')).not.toThrow();
        expect(() => f.clearLog()).not.toThrow();
    });

    it('setProgress atualiza a barra quando existe', () => {
        const f = new Feature('ocr');
        container.innerHTML = f.progressHTML();

        f.setProgress(42);
        expect(document.getElementById('ocr-progress')!.style.width)
            .toBe('42%');

        f.setProgress(100);
        expect(document.getElementById('ocr-progress')!.style.width)
            .toBe('100%');
    });

    it('setProgress sem barra no DOM é no-op', () => {
        const f = new Feature('ocr');
        expect(() => f.setProgress(50)).not.toThrow();
    });

    it('destroy() remove listeners de VARIOS alvos', () => {
        const f = new Feature('x');
        const a = document.createElement('div');
        const b = document.createElement('span');
        const ha = vi.fn();
        const hb = vi.fn();

        f.on(a, 'click', ha);
        f.on(b, 'click', hb);
        f.destroy();

        a.click();
        b.click();
        expect(ha).not.toHaveBeenCalled();
        expect(hb).not.toHaveBeenCalled();
    });
});
