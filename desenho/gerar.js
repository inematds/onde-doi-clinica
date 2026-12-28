#!/usr/bin/env node
/* Gera os SVG da biblioteca. Uso: node desenho/gerar.js [arquivo.json] [pasta-de-saida] [id]
 * Para cada exercício: <id>-certo.svg, <id>-erro.svg, <id>-dentro.svg e as versões paradas (<nome>-parado.svg). */
const fs = require('fs'), path = require('path'), { LADO } = require('./motor.js');
const raiz = path.join(__dirname, '..');
const [arq = path.join(raiz, 'biblioteca/exercicios.json'), saida = path.join(raiz, 'biblioteca/svg'), so] = process.argv.slice(2);
const dados = JSON.parse(fs.readFileSync(arq, 'utf8')), lista = Array.isArray(dados) ? dados : [dados];
fs.mkdirSync(saida, { recursive: true });
let n = 0;
for (const e of lista) {
  if (so && e.id !== so) continue;
  if (!/^[a-z0-9]+(-[a-z0-9]+)*$/.test(e.id)) throw new Error('id inválido');
  for (const k in LADO) {
    fs.writeFileSync(path.join(saida, `${e.id}-${k}.svg`), LADO[k](e));
    fs.writeFileSync(path.join(saida, `${e.id}-${k}-parado.svg`), LADO[k](e, 0.5));
  }
  n++;
}
console.log(`${n} exercícios desenhados em ${saida}`);
