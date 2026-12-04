/**
 * Aviso não-bloqueante — substitui os alert() do renderer.
 *
 * Por que: no Electron, `alert()` é SÍNCRONO (vira showMessageBoxSync) e
 * CONGELA a UI inteira até o usuário fechar o modal — barra de progresso,
 * health check e inputs param de responder. O toast aparece, some sozinho
 * e o app continua rodando.
 *
 * Uso: `aviso('mensagem')` de qualquer lugar (não depende de feature nem
 * de área de log — por isso existe um módulo próprio em vez de this.log).
 *
 * Sem innerHTML: o texto vai por textContent (mensagem de erro pode trazer
 * caminho do usuário, nunca deve virar markup).
 */
const DURACAO_MS = 5000;

let timer: ReturnType<typeof setTimeout> | null = null;

/** Mostra (ou reapresenta) o aviso no canto superior direito. */
export function aviso(mensagem: string): void {
    let box = document.getElementById('toast');
    if (!box) {
        box = document.createElement('div');
        box.id = 'toast';
        // role=alert + aria-live: leitor de tela anuncia sem precisar
        // do modal síncrono que o alert() usava para isso.
        box.setAttribute('role', 'alert');
        box.setAttribute('aria-live', 'assertive');
        document.body.appendChild(box);
    }
    box.textContent = mensagem;
    box.style.display = 'block';

    // Aviso novo reinicia a contagem (senão sumiria no meio da leitura).
    if (timer) clearTimeout(timer);
    timer = setTimeout(() => {
        box!.style.display = 'none';
        timer = null;
    }, DURACAO_MS);
}
