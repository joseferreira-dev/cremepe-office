/**
 * Configuração do app — fonte única da porta do backend.
 *
 * Por que existe: a porta estava escrita em6 lugares (api.ts, main.ts
 * em3 pontos, run-backend.ts, smoke_nav.js). Mudar a porta exigia
 * achar todos; agora é trocar `frontend/config.json`.
 *
 * Consumidores:
 *   - frontend/js/api.ts      base das chamadas do renderer
 *   - frontend/main.ts        spawn do backend (env PORT) + health
 *   - scripts/run-backend.ts  `npm run start-backend`
 *   - scripts/smoke_nav.js    health + conferência do CSP
 *
 * Fora deste arquivo (de propósito):
 *   - `frontend/index.html` CSP `connect-src` traz a porta explícita:
 *     é um CONTROLE DE SEGURANÇA e não será alargado para `*`. O smoke
 *     confere que bate com config.json, então esquecer de atualizar
 *     quebra o gate em vez de quebrar em silêncio.
 *   - `backend/app.py` / `__main__.py` guardam o default5000: é o
 *     servidor. O contrato é a variável `PORT`, que main.ts e
 *     run-backend.ts passam a partir daqui.
 */
import cfg from './config.json';

export const PORTA = String(cfg.porta);
export const API_BASE = `http://127.0.0.1:${PORTA}/api`;
export const API_HEALTH = `${API_BASE}/health`;
