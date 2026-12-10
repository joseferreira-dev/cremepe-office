import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { Atividades, type Atividade } from '../activities.js';
import { Contexto } from '../contexto.js';

/**
 * activities.ts: o que foi FEITO em cada operação (Atividades Recentes
 * da Home). Usa storeGet/storeSet do electron-store via electronAPI.
 */
function fakeStore(inicial: unknown = null): Record<string, unknown> {
    const dados: Record<string, unknown> = {};
    if (inicial !== null) dados.atividades = inicial;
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

describe('Atividades (ativas recentes)', () => {
    beforeEach(() => {
        semElectron();
        Contexto.limpar();
    });
    afterEach(() => {
        semElectron();
        Contexto.limpar();
    });

    describe('registrar()', () => {
        it('não registra sem contexto definido', async () => {
            fakeStore(null);
            await Atividades.registrar('fez algo', true);
            // sem page/feature -> storeSet nunca chamado
            const api = (window as any).electronAPI;
            expect(api.storeSet).not.toHaveBeenCalled();
        });

        it('não registra sem electronAPI', async () => {
            Contexto.definir('pdf', 'compress');
            // semElectron() já rodou no beforeEach
            await expect(Atividades.registrar('fez algo', true))
                .resolves.toBeUndefined(); // silencioso
        });

        it('registra com contexto e electronAPI', async () => {
            fakeStore(null);
            Contexto.definir('pdf', 'compress');

            await Atividades.registrar('Gerou out.pdf', true);

            const api = (window as any).electronAPI;
            expect(api.storeSet).toHaveBeenCalledTimes(1);
            const [chave, lista] = api.storeSet.mock.calls[0];
            expect(chave).toBe('atividades');
            expect(lista).toHaveLength(1);
            expect(lista[0]).toMatchObject({
                page: 'pdf',
                feature: 'compress',
                resumo: 'Gerou out.pdf',
                ok: true,
            });
        });

        it('ação repetida no topo atualiza em vez de duplicar', async () => {
            const dados = fakeStore(null);
            Contexto.definir('pdf', 'compress');

            await Atividades.registrar('Gerou a.pdf', true);
            await Atividades.registrar('Gerou a.pdf', true);

            const lista = dados.atividades as Atividade[];
            expect(lista).toHaveLength(1); // dedup
        });

        it('mesmo resumo mas ok=false NÃO deduplica', async () => {
            const dados = fakeStore(null);
            Contexto.definir('pdf', 'compress');

            await Atividades.registrar('Gerou a.pdf', true);
            await Atividades.registrar('Gerou a.pdf', false); // falhou

            const lista = dados.atividades as Atividade[];
            expect(lista).toHaveLength(2);
            expect(lista[0].ok).toBe(false);
        });

        it('respeita o limite de12 entradas', async () => {
            const dados = fakeStore(null);
            Contexto.definir('pdf', 'compress');

            for (let i = 0; i < 15; i++) {
                await Atividades.registrar(`resumo ${i}`, true);
            }

            const lista = dados.atividades as Atividade[];
            expect(lista.length).toBeLessThanOrEqual(12);
        });

        it('não derruba a operação se o storeSet falha', async () => {
            (window as unknown as { electronAPI: unknown }).electronAPI = {
                storeGet: vi.fn(async () => []),
                storeSet: vi.fn(async () => { throw new Error('store cheio'); }),
            };
            Contexto.definir('pdf', 'compress');
            const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});

            await expect(Atividades.registrar('x', true))
                .resolves.toBeUndefined();
            expect(warn).toHaveBeenCalled();
            warn.mockRestore();
        });
    });

    describe('listar()', () => {
        it('devolve vazio sem electronAPI', async () => {
            expect(await Atividades.listar()).toEqual([]);
        });

        it('devolve vazio quando store não tem a chave', async () => {
            fakeStore(null);
            expect(await Atividades.listar()).toEqual([]);
        });

        it('devolve vazio quando store traz algo que não é lista', async () => {
            fakeStore('lixo');
            expect(await Atividades.listar()).toEqual([]);
        });

        it('descarta entradas inválidas', async () => {
            fakeStore([
                { page: 'pdf', feature: 'compress', resumo: 'ok', ok: true, quando: 1 },
                null,                                          // nula
                { page: '', feature: 'x', resumo: 'y', ok: true }, // sem page
                { page: 'pdf', feature: '', resumo: 'y', ok: true }, // sem feature
                { page: 'pdf', feature: 'x', resumo: 123, ok: true }, // resumo não-string
                'lixo',                                        // não-objeto
            ]);

            const lista = await Atividades.listar();
            expect(lista).toHaveLength(1);
            expect(lista[0].resumo).toBe('ok');
        });

        it('devolve vazio se storeGet lança', async () => {
            (window as unknown as { electronAPI: unknown }).electronAPI = {
                storeGet: vi.fn(async () => { throw new Error('corrompido'); }),
                storeSet: vi.fn(async () => true),
            };
            expect(await Atividades.listar()).toEqual([]);
        });
    });

    describe('titulo()', () => {
        it('usa o título do HOME_META quando existe', () => {
            expect(Atividades.titulo(
                { page: 'pdf', feature: 'compress', quando: 0, resumo: '', ok: true },
            )).toBe('Comprimir PDF');
        });

        it('degrada para "Operação" quando não há meta', () => {
            expect(Atividades.titulo(
                { page: 'zzz', feature: 'yyy', quando: 0, resumo: '', ok: true },
            )).toBe('Operação');
        });
    });

    describe('quando()', () => {
        const base = { page: 'pdf', feature: 'x', resumo: '', ok: true };

        it('"agora" para menos de60s', () => {
            expect(Atividades.quando({ ...base, quando: Date.now() })).toBe('agora');
            expect(Atividades.quando({ ...base, quando: Date.now() - 59_000 })).toBe('agora');
        });

        it('"há N min" para menos de1h', () => {
            expect(Atividades.quando({ ...base, quando: Date.now() - 120_000 }))
                .toBe('há 2 min');
            expect(Atividades.quando({ ...base, quando: Date.now() - 3_600_000 + 60_000 }))
                .toBe('há 59 min');
        });

        it('"há N h" para menos de24h', () => {
            expect(Atividades.quando({ ...base, quando: Date.now() - 7_200_000 }))
                .toBe('há 2 h');
        });

        it('"há N d" para24h ou mais', () => {
            expect(Atividades.quando({ ...base, quando: Date.now() - 172_800_000 }))
                .toBe('há 2 d');
        });

        it('data no futuro vira "agora" (não mostra negativo)', () => {
            expect(Atividades.quando({ ...base, quando: Date.now() + 999_999 }))
                .toBe('agora');
        });
    });
});
