/**
 * Sobe o backend com o interpretador do venv do projeto (deps como
 * pdf2docx vivem lá); cai para o python do PATH se o venv não existir.
 * Usado pelo script npm start-backend (cross-platform).
 */
import { spawn } from 'child_process';
import fs from 'fs';
import path from 'path';
// Fonte única da porta (a mesma que o Electron usa ao spawnar o backend)
import cfg from '../frontend/config.json';

const root = path.join(__dirname, '..');
const venvPy = process.platform === 'win32'
    ? path.join(root, 'venv', 'Scripts', 'python.exe')
    : path.join(root, 'venv', 'bin', 'python');
const fallback = process.platform === 'win32' ? 'python' : 'python3';
const py = fs.existsSync(venvPy) ? venvPy : fallback;

console.log(`[start-backend] ${py} backend/app.py (PORT=${cfg.porta})`);
const child = spawn(py, [path.join(root, 'backend', 'app.py')], {
    stdio: 'inherit',
    cwd: root,
    env: { ...process.env, PORT: String(cfg.porta) },
});
child.on('error', (err: Error) => {
    console.error(`[start-backend] falha ao iniciar: ${err.message}`);
    process.exit(1);
});
child.on('exit', (code: any) => process.exit(code == null ? 1 : code));
