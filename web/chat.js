import { el, api, cartaoExercicio, quando } from './comum.js';
const $ = i => document.getElementById(i), CH = 'onde-doi-clinica';
let token = sessionStorage.getItem(CH), n = -1, pausa = null;
const mostra = q => { for (const i of ['entrada', 'guarda', 'chat']) $(i).hidden = i !== q; $('sair').hidden = q === 'entrada'; };
const entra = t => { token = t; sessionStorage.setItem(CH, t); n = -1; $('msgs').replaceChildren(); };
const sai = () => { token = null; sessionStorage.removeItem(CH); mostra('entrada'); };
async function atualiza() {
  if (!token) return;
  let d; try { d = await api('/api/conversa', null, token); } catch (e) { if (e.status === 401) sai(); return; }
  if (d.pausada !== pausa) { pausa = d.pausada; n = -1; $('msgs').replaceChildren(); }
  if (d.mensagens.length === n) return;
  const novas = d.mensagens.slice(Math.max(n, 0)); n = d.mensagens.length;
  for (const m of novas) {
    $('msgs').append(el('div', { class: 'm ' + m.autor }, el('small', {}, ({ pessoa: 'Você', fisio: 'Fisioterapeuta', sistema: 'Assistente automático' })[m.autor] + ' · ' + quando(m.quando)), m.texto));
    if (d.pausada && m.exercicios.length) $('msgs').append(el('p', { class: 'cartao' }, 'Exercícios em pausa. Não faça estes movimentos até o fisioterapeuta liberar.'));
    for (const i of m.exercicios) if (d.exercicios[i]) $('msgs').append(cartaoExercicio(d.exercicios[i]));
  }
  const ult = d.mensagens.at(-1), t = ult && ult.autor === 'sistema' ? ult.texto : '';
  const op = /Responda NÃO|Responda SIM/.test(t) ? ['Não tenho nenhum', 'Sim, tenho'] : /De 0 \(sem dor\)|de 0 a 10\?|quanto dói agora/.test(t) && !/Separei/.test(t) ? [...Array(11).keys()].map(String) : [];
  $('rapidas').replaceChildren(...op.map(o => el('button', { type: 'button', class: 'leve', onclick: () => manda(o) }, o)));
  $('msgs').lastElementChild?.scrollIntoView({ block: 'end' });
  if (novas.some(m => m.exercicios.length)) [...$('msgs').children].filter(x => x.classList.contains('m')).at(-1).scrollIntoView();
}
async function manda(texto) {
  $('e3').textContent = '';
  try { await api('/api/mensagem', { texto }, token); $('texto').value = ''; await atualiza(); } catch (e) { $('e3').textContent = e.message; if (e.status === 401) sai(); }
}
$('novo').onsubmit = async ev => { ev.preventDefault(); $('e1').textContent = '';
  try { const r = await api('/api/cadastro', { contato: $('contato').value, nome: $('nome').value, aceito: $('aceito').checked }); entra(r.token); $('cod').textContent = r.codigo; mostra('guarda'); } catch (e) { $('e1').textContent = e.message; } };
$('volta').onsubmit = async ev => { ev.preventDefault(); $('e2').textContent = '';
  try { entra((await api('/api/voltar', { codigo: $('codigo').value })).token); mostra('chat'); await atualiza(); } catch (e) { $('e2').textContent = e.message; } };
$('ok').onclick = async () => { $('cod').textContent = ''; mostra('chat'); await atualiza(); $('texto').focus(); };
$('caixa').onsubmit = ev => { ev.preventDefault(); if ($('texto').value.trim()) manda($('texto').value); };
$('texto').onkeydown = ev => { if (ev.key === 'Enter' && !ev.shiftKey && !ev.isComposing) { ev.preventDefault(); $('caixa').requestSubmit(); } };
$('sair').onclick = async () => { try { await api('/api/sair', {}, token); } catch {} sai(); };
if (token) { mostra('chat'); atualiza(); }
setInterval(() => { if (!$('chat').hidden && !document.hidden) atualiza(); }, 5000);
