import type { OpenDialogOptions } from 'electron';
import { aviso } from '../../toast.js';

export const FileUtils = {
    _dialogOpen: false, // impede múltiplas aberturas simultâneas
    _dropInit: false,

    /**
     * Drag & drop de arquivos do SO nos inputs de caminho.
     *
     * Um listener GLOBAL no document detecta drop em qualquer
     * input.form-control dentro de .input-group — funciona para as
     * ~30 features sem tocar em nenhuma. O File solto vira o caminho
     * real (webUtils.getPathForFile) e dispara 'change' (mesmo
     * caminho do diálogo nativo).
     */
    initDragDrop(): void {
        if (this._dropInit) return;
        this._dropInit = true;

        const acharInput = (alvo: EventTarget | null): HTMLInputElement | null => {
            const el = alvo as HTMLElement | null;
            if (!el) return null;
            // o input em si, ou qualquer descendente do .input-group
            const input = el.closest?.('.input-group')?.querySelector('input.form-control')
                ?? (el.matches?.('input.form-control') ? el as HTMLInputElement : null);
            return input as HTMLInputElement | null;
        };

        // Prevenir que o Electron navegue para o arquivo solto
        document.addEventListener('dragover', (e) => {
            if (acharInput(e.target)) e.preventDefault();
        });
        document.addEventListener('drop', (e) => {
            if (acharInput(e.target)) e.preventDefault();
        });

        // Feedback visual: destaca o input enquanto o arquivo paira
        document.addEventListener('dragenter', (e) => {
            const input = acharInput(e.target);
            if (input) input.closest('.input-group')?.classList.add('drag-over');
        });
        document.addEventListener('dragleave', (e) => {
            const input = acharInput(e.target);
            if (input) input.closest('.input-group')?.classList.remove('drag-over');
        });

        // Drop: preenche o input com o caminho e dispara 'change'
        document.addEventListener('drop', (e) => {
            const input = acharInput(e.target);
            if (!input) return;
            input.closest('.input-group')?.classList.remove('drag-over');

            const files = e.dataTransfer?.files;
            if (!files || files.length === 0) return;

            const caminhos: string[] = [];
            for (let i = 0; i < files.length; i++) {
                try {
                    const p = window.electronAPI?.getPathForFile?.(files[i]);
                    if (p) caminhos.push(p);
                } catch { /* arquivo sem caminho real (ex.: blob) */ }
            }
            if (caminhos.length === 0) return;

            input.value = caminhos.join(', ');
            input.dispatchEvent(new Event('change', { bubbles: true }));
        });
    },

    /**
     * Abre o diálogo de PASTA e preenche o input.
     *
     * opts.append   -> concatena ao valor atual (em vez de substituir);
     * opts.onSelect -> callback pós-preenchimento.
     * Os25 pontos existentes chamam sem opts — comportamento idêntico
     * (substitui + dispara 'change').
     */
    selectDirectory: function (inputId: string, opts?: { append?: boolean; onSelect?: () => void }) {
        if (this._dialogOpen) {
            console.warn('Diálogo já em andamento.');
            return;
        }

        const o = opts || {};
        if (window.electronAPI && window.electronAPI.showOpenDialog) {
            this._dialogOpen = true;
            window.electronAPI.showOpenDialog({ properties: ['openDirectory'] })
                .then(result => {
                    this._dialogOpen = false;
                    if (!result.canceled && result.filePaths.length > 0) {
                        const input = document.getElementById(inputId);
                        if (input) {
                            const alvo = input as DomElement;
                            const nova = result.filePaths[0];
                            alvo.value = o.append && alvo.value
                                ? `${alvo.value}, ${nova}`
                                : nova;
                            // Dispara evento 'change' para sincronizar
                            const event = new Event('change', { bubbles: true });
                            input.dispatchEvent(event);
                            if (o.onSelect) o.onSelect();
                        }
                    }
                })
                .catch(() => {
                    this._dialogOpen = false;
                });
        } else {
            aviso('Selecione a pasta manualmente.');
        }
    },

    log: function (message: string, logId: string) {
        const logArea = document.getElementById(logId)!;
        if (logArea) {
            const p = document.createElement('p');
            p.textContent = message;
            logArea.appendChild(p);
            logArea.scrollTop = logArea.scrollHeight;
        }
    },

    clearLog: function (logId: string) {
        const logArea = document.getElementById(logId)!;
        if (logArea) {
            logArea.innerHTML = '';
        }
    },

    // Adicione no FileUtils:
    /**
     * Abre o diálogo de ARQUIVO e preenche o input.
     *
     * Substitui os blocos inline de showOpenDialog (56 ocorrências com
     * boilerplate repetido) e corrige o que eles não faziam:
     *   - dispara 'change' após preencher (o selectDirectory já fazia;
     *     sem isso o suggestOutput() não rodava via diálogo);
     *   - opts.multiple -> multiSelections (seleção múltipla);
     *   - opts.append   -> concatena ao valor atual (listas separadas
     *                      por vírgula) em vez de substituir;
     *   - opts.onSelect -> callback pós-preenchimento (ex.: re-render
     *                      da lista de arquivos);
     *   - guarda de diálogo simultâneo (igual ao selectDirectory).
     */
    selectFile: function (
        inputId: string,
        filters?: any,
        opts?: { multiple?: boolean; append?: boolean; onSelect?: () => void },
    ) {
        if (this._dialogOpen) {
            console.warn('Diálogo já em andamento.');
            return;
        }
        const o = opts || {};
        if (window.electronAPI && window.electronAPI.showOpenDialog) {
            this._dialogOpen = true;
            const properties: NonNullable<OpenDialogOptions['properties']> = ['openFile'];
            if (o.multiple) properties.push('multiSelections');
            window.electronAPI.showOpenDialog({ properties, filters })
                .then(result => {
                    this._dialogOpen = false;
                    if (result.canceled || !result.filePaths.length) return;
                    const input = document.getElementById(inputId);
                    if (!input) return;
                    const alvo = input as DomElement;
                    const novos = o.multiple
                        ? result.filePaths.join(', ')
                        : result.filePaths[0];
                    alvo.value = o.append && alvo.value
                        ? `${alvo.value}, ${novos}`
                        : novos;
                    input.dispatchEvent(new Event('change', { bubbles: true }));
                    if (o.onSelect) o.onSelect();
                })
                .catch(() => { this._dialogOpen = false; });
        } else {
            aviso('Selecione o arquivo manualmente.');
        }
    },

    /** Igual ao selectFile mas com o diálogo Salvar (showSaveDialog). */
    selectSaveFile: function (
        inputId: string,
        filters?: any,
        opts?: { onSelect?: () => void },
    ) {
        if (this._dialogOpen) {
            console.warn('Diálogo já em andamento.');
            return;
        }
        const o = opts || {};
        if (window.electronAPI && window.electronAPI.showSaveDialog) {
            this._dialogOpen = true;
            window.electronAPI.showSaveDialog({ filters })
                .then(result => {
                    this._dialogOpen = false;
                    if (result.canceled || !result.filePath) return;
                    const input = document.getElementById(inputId);
                    if (!input) return;
                    (input as DomElement).value = result.filePath;
                    input.dispatchEvent(new Event('change', { bubbles: true }));
                    if (o.onSelect) o.onSelect();
                })
                .catch(() => { this._dialogOpen = false; });
        } else {
            aviso('Selecione o local para salvar.');
        }
    },
};