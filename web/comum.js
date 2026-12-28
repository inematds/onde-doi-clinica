/* Peças usadas no site, no painel e na demo. Todo texto entra por textContent. */
export function el(tag, attrs, ...filhos) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith('on')) n.addEventListener(k.slice(2), v);
    else if (k === 'class') n.className = v; else n.setAttribute(k, v === true ? '' : v);
  }
  for (const f of filhos.flat()) if (f !== null && f !== undefined && f !== false) n.append(f);
  return n;
}
export async function api(rota, corpo, token) {
  const o = { headers: token ? { Authorization: 'Bearer ' + token } : {} };
  if (corpo) { o.method = 'POST'; o.headers['Content-Type'] = 'application/json'; o.body = JSON.stringify(corpo); }
  let r; try { r = await fetch(rota, o); } catch { throw Object.assign(new Error('Sem conexão. Tente de novo.'), { status: 0 }); }
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(d.erro || 'Não deu certo. Tente de novo.'), { status: r.status });
  return d;
}
const poucoMovimento = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
/* e: cartão do exercício; base: caminho da pasta biblioteca */
export const BIB = new URL('../biblioteca/', import.meta.url).href;
export function cartaoExercicio(e, base = BIB, { largo = false, titulo = 'h3' } = {}) {
  let vista = 'certo', parado = poucoMovimento();
  const img = el('img', { alt: '' }), leg = el('p', { class: 'leg' }), pausa = el('button', { type: 'button', onclick: () => { parado = !parado; pinta(); } });
  const vistas = [['certo', 'Jeito certo'], ['erro', 'Erro comum'], ['dentro', 'Por dentro']]; if (e.foto) vistas.push(['foto', 'Foto']);
  const bts = vistas.map(([v, t]) => el('button', { type: 'button', onclick: () => { vista = v; pinta(); } }, t));
  function pinta() {
    img.src = vista === 'foto' ? `${base}fotos/${e.id}.jpg` : `${base}svg/${e.id}-${vista}${parado ? '-parado' : ''}.svg`;
    img.className = vista === 'foto' ? 'foto' : '';
    img.alt = { certo: `Animação: ${e.nome}, jeito certo. ${e.passos.join(' ')}`, erro: `Animação do erro comum: ${e.erro}`, dentro: `Ilustração por dentro: ${e.dentro.texto}`, foto: `Foto de uma pessoa fazendo ${e.nome}` }[vista];
    leg.replaceChildren(...{ certo: [el('b', {}, 'Faça assim. '), 'Acompanhe o ritmo do desenho, sem forçar.'], erro: [el('b', {}, 'Evite: '), e.erro],
      dentro: [el('b', {}, e.dentro.titulo + '. '), e.dentro.texto, ' ', el('span', { class: 'mut' }, 'Ilustração simplificada, não é promessa de resultado.' + (e.dentro.base ? ' ' + e.dentro.base : ' Explicação geral de anatomia.'))], foto: [el('b', {}, 'Foto de referência. '), 'Pessoa criada por IA.'] }[vista]);
    bts.forEach((b, i) => b.setAttribute('aria-pressed', String(vistas[i][0] === vista)));
    pausa.textContent = parado ? '▶ Mover' : '❚❚ Parar'; pausa.hidden = vista === 'foto';
  }
  pinta();
  return el('article', { class: 'cartao ex' + (largo ? ' largo' : '') }, el(titulo, {}, e.nome),
    el('div', {}, el('div', { class: 'abas', role: 'group', 'aria-label': 'O que ver' }, bts), el('div', { class: 'tela' }, img, pausa), leg),
    el('div', {}, el('ol', {}, e.passos.map(p => el('li', {}, p))), el('p', {}, el('b', {}, 'Quanto: '), e.dose), el('p', {}, el('b', {}, 'Cuidado: '), e.evite),
      e.fonte && el('p', { class: 'pq mut' }, 'Fonte: ', /^https?:\/\//.test(e.fonte.url) ? el('a', { href: e.fonte.url, target: '_blank', rel: 'noopener noreferrer' }, e.fonte.nome) : 'sem fonte')));
}
export const quando = s => { const d = new Date(s); return isNaN(d) ? '' : d.toLocaleString('pt-BR', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' }); };
