import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { FileUtils } from '../modules/file/utils.js';

/**
 * file/utils.ts: log/clearLog e os3 seletores de diálogo (pasta, arquivo,
 * salvar) — caminho crítico do Electron (showOpenDialog/showSaveDialog).
 */
type DialogReturn = { canceled: boolean; filePaths: string[]; filePath?: string };

function fakeDialog(resultado: DialogReturn): void {
    (window as unknown as { electronAPI: unknown }).electronAPI = {
        showOpenDialog: vi.fn(async () => resultado),
        showSaveDialog: vi.fn(async () => resultado),
    };
}

const semElectron = () =>
    delete (window as unknown as { electronAPI?: unknown }).electronAPI;

const avisoMock = vi.fn();

// mock do toast.js (aviso) — o FileUtils importa dele
vi.mock('../toast.js', () => ({
    aviso: (msg: string) => avisoMock(msg),
}));

describe('FileUtils', () => {
    beforeEach(() => {
        document.body.innerHTML = '';
        avisoMock.mockClear();
        semElectron();
        // reseta a guarda de diálogo entre testes
        (FileUtils as any)._dialogOpen = false;
    });

    afterEach(() => {
        semElectron();
        vi.restoreAllMocks();
    });

    describe('log() / clearLog()', () => {
        it('adiciona linhas na área de log', () => {
            document.body.innerHTML = '<div id="meu-log"></div>';
            FileUtils.log('passo1', 'meu-log');
            FileUtils.log('passo2', 'meu-log');

            const area = document.getElementById('meu-log')!;
            expect(area.querySelectorAll('p').length).toBe(2);
            expect(area.textContent).toContain('passo1');
            expect(area.textContent).toContain('passo2');
        });

        it('usa textContent — HTML vira texto literal (XSS)', () => {
            document.body.innerHTML = '<div id="meu-log"></div>';
            FileUtils.log('<img src=x onerror=alert(1)>', 'meu-log');

            const area = document.getElementById('meu-log')!;
            expect(area.querySelector('img')).toBeNull();
            expect(area.textContent).toContain('<img');
        });

        it('log em área inexistente é no-op', () => {
            expect(() => FileUtils.log('x', 'nao-existe')).not.toThrow();
        });

        it('clearLog() esvazia a área', () => {
            document.body.innerHTML = '<div id="meu-log"><p>antigo</p></div>';
            FileUtils.clearLog('meu-log');
            expect(document.getElementById('meu-log')!.innerHTML).toBe('');
        });

        it('clearLog em área inexistente é no-op', () => {
            expect(() => FileUtils.clearLog('nao-existe')).not.toThrow();
        });
    });

    describe('selectDirectory()', () => {
        it('sem electronAPI mostra aviso', () => {
            FileUtils.selectDirectory('dir-input');
            expect(avisoMock).toHaveBeenCalledWith('Selecione a pasta manualmente.');
        });

        it('preenche o input com o caminho escolhido', async () => {
            document.body.innerHTML = '<input id="dir-input">';
            fakeDialog({ canceled: false, filePaths: ['C:/docs'] });

            FileUtils.selectDirectory('dir-input');
            await vi.waitFor(() =>
                expect((document.getElementById('dir-input') as HTMLInputElement).value)
                    .toBe('C:/docs'));
        });

        it('dispara change após preencher', async () => {
            document.body.innerHTML = '<input id="dir-input">';
            fakeDialog({ canceled: false, filePaths: ['C:/docs'] });
            const input = document.getElementById('dir-input')!;
            const listener = vi.fn();
            input.addEventListener('change', listener);

            FileUtils.selectDirectory('dir-input');
            await vi.waitFor(() => expect(listener).toHaveBeenCalledTimes(1));
        });

        it('append=true concatena com o valor atual', async () => {
            document.body.innerHTML = '<input id="dir-input" value="C:/antigo">';
            fakeDialog({ canceled: false, filePaths: ['C:/novo'] });

            FileUtils.selectDirectory('dir-input', { append: true });
            await vi.waitFor(() =>
                expect((document.getElementById('dir-input') as HTMLInputElement).value)
                    .toBe('C:/antigo, C:/novo'));
        });

        it('append=false substitui o valor', async () => {
            document.body.innerHTML = '<input id="dir-input" value="C:/antigo">';
            fakeDialog({ canceled: false, filePaths: ['C:/novo'] });

            FileUtils.selectDirectory('dir-input', { append: false });
            await vi.waitFor(() =>
                expect((document.getElementById('dir-input') as HTMLInputElement).value)
                    .toBe('C:/novo'));
        });

        it('onSelect é chamado após preencher', async () => {
            document.body.innerHTML = '<input id="dir-input">';
            fakeDialog({ canceled: false, filePaths: ['C:/docs'] });
            const onSelect = vi.fn();

            FileUtils.selectDirectory('dir-input', { onSelect });
            await vi.waitFor(() => expect(onSelect).toHaveBeenCalledTimes(1));
        });

        it('diálogo cancelado não mexe no input', async () => {
            document.body.innerHTML = '<input id="dir-input" value="C:/antigo">';
            fakeDialog({ canceled: true, filePaths: [] });

            FileUtils.selectDirectory('dir-input');
            await new Promise(r => setTimeout(r, 10));
            expect((document.getElementById('dir-input') as HTMLInputElement).value)
                .toBe('C:/antigo');
        });

        it('input inexistente não lança', async () => {
            fakeDialog({ canceled: false, filePaths: ['C:/x'] });
            expect(() => FileUtils.selectDirectory('nao-existe')).not.toThrow();
            await new Promise(r => setTimeout(r, 10));
        });
    });

    describe('selectFile()', () => {
        it('sem electronAPI mostra aviso', () => {
            FileUtils.selectFile('file-input');
            expect(avisoMock).toHaveBeenCalledWith('Selecione o arquivo manualmente.');
        });

        it('preenche com o arquivo escolhido', async () => {
            document.body.innerHTML = '<input id="file-input">';
            fakeDialog({ canceled: false, filePaths: ['C:/doc.pdf'] });

            FileUtils.selectFile('file-input');
            await vi.waitFor(() =>
                expect((document.getElementById('file-input') as HTMLInputElement).value)
                    .toBe('C:/doc.pdf'));
        });

        it('multiple=true junta com vírgula', async () => {
            document.body.innerHTML = '<input id="file-input">';
            fakeDialog({ canceled: false, filePaths: ['a.pdf', 'b.pdf', 'c.pdf'] });

            FileUtils.selectFile('file-input', null, { multiple: true });
            await vi.waitFor(() =>
                expect((document.getElementById('file-input') as HTMLInputElement).value)
                    .toBe('a.pdf, b.pdf, c.pdf'));
        });

        it('multiple=false pega só o primeiro', async () => {
            document.body.innerHTML = '<input id="file-input">';
            fakeDialog({ canceled: false, filePaths: ['a.pdf', 'b.pdf'] });

            FileUtils.selectFile('file-input');
            await vi.waitFor(() =>
                expect((document.getElementById('file-input') as HTMLInputElement).value)
                    .toBe('a.pdf'));
        });

        it('append=true concatena', async () => {
            document.body.innerHTML = '<input id="file-input" value="C:/antigo.pdf">';
            fakeDialog({ canceled: false, filePaths: ['C:/novo.pdf'] });

            FileUtils.selectFile('file-input', null, { append: true });
            await vi.waitFor(() =>
                expect((document.getElementById('file-input') as HTMLInputElement).value)
                    .toBe('C:/antigo.pdf, C:/novo.pdf'));
        });

        it('dispara change e chama onSelect', async () => {
            document.body.innerHTML = '<input id="file-input">';
            fakeDialog({ canceled: false, filePaths: ['a.pdf'] });
            const input = document.getElementById('file-input')!;
            const change = vi.fn();
            const onSelect = vi.fn();
            input.addEventListener('change', change);

            FileUtils.selectFile('file-input', null, { onSelect });
            await vi.waitFor(() => {
                expect(change).toHaveBeenCalledTimes(1);
                expect(onSelect).toHaveBeenCalledTimes(1);
            });
        });

        it('cancelado não mexe no input', async () => {
            document.body.innerHTML = '<input id="file-input" value="C:/antigo">';
            fakeDialog({ canceled: true, filePaths: [] });

            FileUtils.selectFile('file-input');
            await new Promise(r => setTimeout(r, 10));
            expect((document.getElementById('file-input') as HTMLInputElement).value)
                .toBe('C:/antigo');
        });
    });

    describe('selectSaveFile()', () => {
        it('sem electronAPI mostra aviso', () => {
            FileUtils.selectSaveFile('save-input');
            expect(avisoMock).toHaveBeenCalledWith('Selecione o local para salvar.');
        });

        it('preenche com o caminho de saída', async () => {
            document.body.innerHTML = '<input id="save-input">';
            fakeDialog({ canceled: false, filePaths: [], filePath: 'C:/out.pdf' });

            FileUtils.selectSaveFile('save-input');
            await vi.waitFor(() =>
                expect((document.getElementById('save-input') as HTMLInputElement).value)
                    .toBe('C:/out.pdf'));
        });

        it('dispara change e chama onSelect', async () => {
            document.body.innerHTML = '<input id="save-input">';
            fakeDialog({ canceled: false, filePaths: [], filePath: 'C:/out.pdf' });
            const input = document.getElementById('save-input')!;
            const change = vi.fn();
            const onSelect = vi.fn();
            input.addEventListener('change', change);

            FileUtils.selectSaveFile('save-input', null, { onSelect });
            await vi.waitFor(() => {
                expect(change).toHaveBeenCalledTimes(1);
                expect(onSelect).toHaveBeenCalledTimes(1);
            });
        });

        it('cancelado não mexe no input', async () => {
            document.body.innerHTML = '<input id="save-input" value="C:/antigo">';
            fakeDialog({ canceled: true, filePaths: [] });

            FileUtils.selectSaveFile('save-input');
            await new Promise(r => setTimeout(r, 10));
            expect((document.getElementById('save-input') as HTMLInputElement).value)
                .toBe('C:/antigo');
        });

        it('input inexistente não lança', async () => {
            fakeDialog({ canceled: false, filePaths: [], filePath: 'C:/x' });
            expect(() => FileUtils.selectSaveFile('nao-existe')).not.toThrow();
            await new Promise(r => setTimeout(r, 10));
        });
    });

    describe('guarda de diálogo simultâneo', () => {
        it('segunda chamada durante diálogo em andamento é ignorada', async () => {
            document.body.innerHTML = '<input id="dir-input">';

            let resolver: (r: DialogReturn) => void;
            (window as unknown as { electronAPI: unknown }).electronAPI = {
                showOpenDialog: vi.fn(() =>
                    new Promise<DialogReturn>(res => { resolver = res; })),
            };

            FileUtils.selectDirectory('dir-input');   //1a: abre e fica pendente
            FileUtils.selectDirectory('dir-input');   //2a: deve ser ignorada

            expect((window as any).electronAPI.showOpenDialog)
                .toHaveBeenCalledTimes(1);

            resolver!({ canceled: false, filePaths: ['C:/x'] });
            await new Promise(r => setTimeout(r, 10));

            // guarda liberada: pode abrir de novo
            FileUtils.selectDirectory('dir-input');
            expect((window as any).electronAPI.showOpenDialog)
                .toHaveBeenCalledTimes(2);
        });
    });
});
