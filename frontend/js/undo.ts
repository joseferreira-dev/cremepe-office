/**
 * Barra de "Desfazer" para operações que mexem em arquivos REAIS.
 *
 * Por que existe: Renomear em Lote, Renomear por Conteúdo, Organizar por
 * Extensão e Sincronizar Pastas alteram o disco do usuário. Sem um ponto
 * de desfazer visível, um clique errado é definitivo.
 *
 * O backend guarda o rastro em backend/utils/journal.py; aqui só:
 *   1. observa o fim dessas operações (hook `aposPost` do api.ts —
 *      api.ts não importa este módulo, senão o ciclo quebraria);
 *   2. mostra a barra com o que foi alterado;
 *   3. chama POST /files/undo-last e apresenta o resultado.
 *
 * A barra NÃO some ao trocar de tela (diferente da barra de arquivo
 * gerado): ela é rede de segurança global, não detalhe de uma tela.
 */
import { aposPost } from './api.js';
import { API_BASE } from '../config.js';
import { Atividades } from './activities.js';

type Espec = { rotulo: string; conta: (d: any) => number };

// Endpoint -> como contar o que mudou no disco.
const DESTRUTIVAS: Record<string, Espec> = {
    '/files/rename': {
        rotulo: 'Renomear em Lote',
        conta: (d) => Number(d.renamed_count) || 0,
    },
    '/files/rename-by-content': {
        rotulo: 'Renomear por Conteúdo',
        conta: (d) => (Array.isArray(d.renamed) ? d.renamed.length : 0),
    },
    '/files/organize': {
        rotulo: 'Organizar por Extensão',
        conta: (d) => Number(d.processed_count) || 0,
    },
    '/files/sync': {
        rotulo: 'Sincronizar Pastas',
        conta: (d) => (Number(d.copied) || 0) + (Number(d.removed) || 0),
    },
};

const $ = (id: string) => document.getElementById(id);

function esconder(): void {
    const bar = $('undo-bar');
    if (bar) bar.style.display = 'none';
}

function texto(seletor: string, valor: string): void {
    const el = $(seletor);
    if (el) el.textContent = valor;
}

/** Último segmento do caminho (Windows e POSIX). */
function base(caminho: string): string {
    const partes = String(caminho || '').split(/[\\/]/);
    return partes[partes.length - 1] || String(caminho || '');
}

type ItemPrev = {
    tipo: string;
    de?: string;
    para?: string;
    caminho?: string;
};

function descrever(it: ItemPrev): string {
    if (it.tipo === 'renomear') {
        return `${base(it.de || '')} → ${base(it.para || '')}`;
    }
    if (it.tipo === 'remover') return `${base(it.caminho || '')} — será removido`;
    return `${base(it.caminho || '')} — será restaurado`;
}

/**
 * Preenche a prévia do que será desfeito (GET barato do diário).
 *
 * É OPCIONAL: qualquer falha aqui só esconde a prévia — nunca pode
 * impedir a barra de aparecer nem o desfazer de funcionar.
 */
async function carregarPrevia(): Promise<void> {
    const detalhes = $('undo-detalhes');
    const lista = $('undo-lista');
    if (!detalhes || !lista) return;
    detalhes.style.display = 'none';
    try {
        const resposta = await fetch(`${API_BASE}/files/undo-preview`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
        });
        const d = await resposta.json();
        if (!resposta.ok || d.success !== true) return;
        const itens: ItemPrev[] = Array.isArray(d.itens) ? d.itens : [];
        if (!itens.length) return;

        lista.innerHTML = '';
        for (const it of itens.slice(0, 50)) {
            const li = document.createElement('li');
            li.textContent = descrever(it);
            lista.appendChild(li);
        }
        if (itens.length > 50) {
            const li = document.createElement('li');
            li.textContent = `… e mais ${itens.length - 50}`;
            lista.appendChild(li);
        }
        detalhes.style.display = '';
    } catch {
        // prévia é cortesia: falha nela não derruba a barra
    }
}

function mostrar(rotulo: string, n: number): void {
    const bar = $('undo-bar');
    if (!bar) return;
    texto('undo-label', `${rotulo} — ${n} ${n === 1 ? 'arquivo alterado' : 'arquivos alterados'}`);
    texto('undo-hint', 'Desfaz a última operação registrada.');
    const btn = $('undo-go') as HTMLButtonElement | null;
    if (btn) {
        btn.disabled = false;
        btn.style.display = '';
    }
    bar.style.display = 'block';
    void carregarPrevia();
}

/** Pós-operação: se foi uma das destrutivas e mexeu em algo, oferece desfazer. */
function aoConcluir(endpoint: string, data: any): void {
    const spec = DESTRUTIVAS[endpoint];
    if (!spec) return;
    const n = spec.conta(data);
    if (n > 0) mostrar(spec.rotulo, n);
}

async function desfazer(): Promise<void> {
    const btn = $('undo-go') as HTMLButtonElement | null;
    if (btn) {
        btn.disabled = true;
        btn.innerHTML = '<i data-lucide="loader-2"></i> Desfazendo…';
    }
    try {
        const resposta = await fetch(`${API_BASE}/files/undo-last`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
        });
        const r = await resposta.json();
        if (!resposta.ok || r.success !== true) {
            throw new Error(r.error || 'Não foi possível desfazer');
        }

        const total = Number(r.total) || 0;
        const feitos = Number(r.restaurados) || 0;
        const erros: string[] = Array.isArray(r.erros) ? r.erros : [];

        if (r.ok) {
            texto('undo-label', `Desfeito: ${feitos} de ${total} restaurados.`);
            texto('undo-hint', erros.length ? erros.slice(0, 3).join(' · ') : '');
            if (btn) btn.style.display = 'none';  // nada mais a desfazer
            const det = $('undo-detalhes');
            if (det) det.style.display = 'none';  // prévia de uma operação já desfeita
            void Atividades.registrar(`Desfez (${feitos}/${total})`, true);
        } else {
            // Desfazer parcial: o diário guarda o que restou, então a
            // tentativa pode ser repetida — mantém o botão vivo.
            texto('undo-label', `Desfazer parcial: ${feitos} de ${total} restaurados.`);
            texto('undo-hint', erros.slice(0, 3).join(' · ') || 'Tente novamente.');
            void Atividades.registrar(`Desfazer parcial (${feitos}/${total})`, false);
        }
    } catch (erro) {
        texto('undo-hint', erro instanceof Error ? erro.message : String(erro));
        void Atividades.registrar('Falha ao desfazer', false);
    } finally {
        if (btn) {
            btn.disabled = false;
            btn.innerHTML = '<i data-lucide="undo-2"></i> Desfazer';
            // Re-render dos ícones: o innerHTML acima volta a ser <i>.
            if (window.lucide) window.lucide.createIcons();
        }
    }
}

/** Registra os hooks e liga os botões. Chamado uma vez pelo app.ts. */
export function initUndo(): void {
    aposPost(aoConcluir);
    $('undo-go')?.addEventListener('click', () => void desfazer());
    $('undo-close')?.addEventListener('click', esconder);
}
