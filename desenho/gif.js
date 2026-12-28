#!/usr/bin/env node
/* GIF de cada exercício (certo | por dentro), para e-mail, Telegram e WhatsApp, que não abrem SVG.
 * Uso: CHROMIUM=/caminho/do/chromium node desenho/gif.js [arquivo.json] [saida] [id]   (precisa de Chromium e ffmpeg) */
const fs = require('fs'), os = require('os'), path = require('path'), { execFileSync } = require('child_process'), { svgCerto, svgDentro } = require('./motor.js');
const raiz = path.join(__dirname, '..');
const [arq = path.join(raiz, 'biblioteca/exercicios.json'), saida = path.join(raiz, 'biblioteca/gif'), so] = process.argv.slice(2);
const dados = JSON.parse(fs.readFileSync(arq, 'utf8')), lista = Array.isArray(dados) ? dados : [dados], N = 28;
fs.mkdirSync(saida, { recursive: true });
for (const e of lista) {
  if (so && e.id !== so) continue;
  const d = fs.mkdtempSync(path.join(os.tmpdir(), 'odc-'));
  const h = Array.from({ length: N }, (_, i) => `<div>${svgCerto(e, i / N)}${svgDentro(e, i / N)}</div>`).join('');
  fs.writeFileSync(d + '/f.html', `<style>body{margin:0;background:#0c0c10}div{height:240px;display:flex}svg{width:320px;height:240px}</style>${h}`);
  execFileSync(process.env.CHROMIUM || 'chromium', ['--headless', '--no-sandbox', '--hide-scrollbars', `--window-size=640,${240 * N}`, `--screenshot=${d}/f.png`, 'file://' + d + '/f.html'], { stdio: 'ignore' });
  execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-loop', '1', '-t', '1', '-r', String(N), '-i', d + '/f.png', '-vf', `crop=640:240:0:n*240,setpts=N/4/TB,split[a][b];[a]palettegen=max_colors=48[p];[b][p]paletteuse=dither=none`, '-r', '4', path.join(saida, e.id + '.gif')]);
  fs.rmSync(d, { recursive: true });
}
