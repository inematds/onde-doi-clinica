import { el, api, cartaoExercicio } from './comum.js';
const m = document.getElementById('m');
try { const e = await api('/api/exercicio/' + location.pathname.split('/').pop()); document.title = e.nome; m.append(cartaoExercicio(e, undefined, { largo: true, titulo: 'h1' }), el('p', { class: 'mut' }, 'Pare se a dor aumentar. Isto não é diagnóstico. Em urgência, ligue 192.')); }
catch (e) { m.append(el('p', { class: 'erro' }, e.message)); }
