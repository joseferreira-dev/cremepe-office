import { beforeEach, describe, expect, it, vi } from 'vitest';
import { Favs } from '../favorites.js';
import { cardId } from '../modules/meta.js';

type Card = Record<string, string>;

/**
 * Store em memória no lugar do electron-store do Electron.
 * Só storeGet/storeSet — é o que favorites.ts usa.
 */
function fakeStore(inicial: unknown = null): Record<string, unknown> {
    const dados: Record<string, unknown> = {};
    if (inicial !== null) dados.quickAccessCards = inicial;
    (window as unknown as { electronAPI: unknown }).electronAPI = {
        storeGet: vi.fn(async (k: string) => dados[k] ?? null),
        storeSet: vi.fn(async (k: string, v: unknown) => {
            dados[k] = v;
            return true;
        }),
    };
    return dados;
}

const semElectron = () =>
    delete (window as unknown as { electronAPI?: unknown }).electronAPI;

describe('Favs (favoritos da Home)', () => {
    beforeEach(semElectron);

    it('ids() devolve vazio quando o store ainda não existe', async () => {
        fakeStore(null);
        expect(await Favs.ids()).toEqual(new Set());
    });

    it('ids() devolve vazio quando o store traz algo que não é lista', async () => {
        fakeStore('lixo');
        expect(await Favs.ids()).toEqual(new Set());
    });

    it('alternar favorita, persiste e depois desfavorita', async () => {
        const dados = fakeStore(null);

        expect(await Favs.alternar('pdf', 'merge')).toBe(true);
        expect(await Favs.ids()).toEqual(new Set([cardId('pdf', 'merge')]));

        expect(await Favs.alternar('pdf', 'merge')).toBe(false);
        expect(await Favs.ids()).toEqual(new Set());
        // persistiu nos DOIS caminhos (adicionar e remover)
        expect(dados.quickAccessCards).toEqual([]);
    });

    it('usa o meta quando existe e o fallback quando não', async () => {
        const dados = fakeStore(null);

        await Favs.alternar('pdf', 'merge');                 // tem em HOME_META
        await Favs.alternar('files', 'nao-existe',
            { label: 'Rótulo Alternativo', icon: 'sparkles' }); // sem meta

        const porId = new Map(
            (dados.quickAccessCards as Card[]).map((c) => [c.id, c]),
        );

        const comMeta = porId.get(cardId('pdf', 'merge'))!;
        expect(comMeta.section).toBe('PDF');
        expect(comMeta.title).toBeTruthy();

        const semMeta = porId.get(cardId('files', 'nao-existe'))!;
        expect(semMeta.title).toBe('Rótulo Alternativo');
        expect(semMeta.icon).toBe('sparkles');
        expect(semMeta.section).toBe('Arquivos');   // SECTION_BY_PAGE.files
    });

    it('degrada sem electronAPI (não lança)', async () => {
        expect(await Favs.ids()).toEqual(new Set());
        expect(await Favs.alternar('pdf', 'merge')).toBe(true);
    });

    it('não duplica o mesmo card ao alternar repetidamente', async () => {
        fakeStore(null);
        await Favs.alternar('pdf', 'merge');
        await Favs.alternar('pdf', 'merge');
        await Favs.alternar('pdf', 'merge');
        expect(await Favs.ids()).toEqual(new Set([cardId('pdf', 'merge')]));
    });
});
