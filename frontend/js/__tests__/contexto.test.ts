import { beforeEach, describe, expect, it } from 'vitest';
import { Contexto } from '../contexto.js';

/**
 * contexto.ts: página+feature em uso, lido pelo api.ts para registrar
 * atividades com o título certo. Estado global simples — testa transições.
 */
describe('Contexto', () => {
    beforeEach(() => Contexto.limpar());

    it('inicia vazio', () => {
        expect(Contexto.page).toBe('');
        expect(Contexto.feature).toBe('');
    });

    it('definir() preenche página e feature', () => {
        Contexto.definir('pdf', 'compress');
        expect(Contexto.page).toBe('pdf');
        expect(Contexto.feature).toBe('compress');
    });

    it('definir() sobrescreve o valor anterior', () => {
        Contexto.definir('pdf', 'compress');
        Contexto.definir('word', 'merge');
        expect(Contexto.page).toBe('word');
        expect(Contexto.feature).toBe('merge');
    });

    it('limpar() zera os dois campos', () => {
        Contexto.definir('excel', 'split');
        Contexto.limpar();
        expect(Contexto.page).toBe('');
        expect(Contexto.feature).toBe('');
    });

    it('definir com strings vazias mantém consistência', () => {
        Contexto.definir('', '');
        expect(Contexto.page).toBe('');
        expect(Contexto.feature).toBe('');
    });
});
