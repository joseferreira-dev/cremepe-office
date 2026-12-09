import { describe, expect, it } from 'vitest';
import { HOME_META, SECTION_BY_PAGE, cardId } from '../modules/meta.js';

/**
 * meta.ts são dados PUROS (títulos, ícones, ids das features da Home).
 * Testa a integridade dos dados e a regra de cardId — se um id trocar,
 * cards favoritados e listas dos domínios apontam para feature errada.
 */
describe('meta (dados da Home)', () => {
    it('todo id em HOME_META é único (senão favoritos colidem)', () => {
        const ids = Object.values(HOME_META).map(m => m.id);
        expect(ids.length).toBe(Object.keys(HOME_META).length);
        expect(new Set(ids).size).toBe(ids.length);
    });

    it('toda entrada tem id, icon, title e desc', () => {
        for (const [chave, m] of Object.entries(HOME_META)) {
            expect(m.id, `${chave}.id`).toBeTruthy();
            expect(m.icon, `${chave}.icon`).toBeTruthy();
            expect(m.title, `${chave}.title`).toBeTruthy();
            expect(m.desc, `${chave}.desc`).toBeTruthy();
        }
    });

    it('as4 páginas do SECTION_BY_PAGE estão completas', () => {
        expect(SECTION_BY_PAGE).toEqual({
            files: 'Arquivos',
            pdf: 'PDF',
            word: 'Word',
            excel: 'Excel',
        });
    });

    it('cardId usa o id legado quando existe em HOME_META', () => {
        // 'pdf/merge' -> id: 'pdf-merge'
        expect(cardId('pdf', 'merge')).toBe('pdf-merge');
        expect(cardId('files', 'collect')).toBe('collect');
        expect(cardId('word', 'watermark')).toBe('word-watermark');
    });

    it('cardId degrada para página-feature quando não há meta', () => {
        expect(cardId('pdf', 'nao-existe')).toBe('pdf-nao-existe');
        expect(cardId('zzz', 'yyy')).toBe('zzz-yyy');
    });

    it('cada entrada de HOME_META usa página da SECTION_BY_PAGE', () => {
        // se alguém adicionar 'outro/feature', a section degrada para a
        // própria página — o teste garante que isso é consciente
        for (const chave of Object.keys(HOME_META)) {
            const pagina = chave.split('/')[0];
            expect(SECTION_BY_PAGE[pagina],
                `página '${pagina}' (${chave}) sem SECTION_BY_PAGE`)
                .toBeTruthy();
        }
    });
});
