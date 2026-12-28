/* A mesma leitura de texto do servidor (clinica_app/regras.py), para a demo que roda só no navegador.
 * As listas vêm de biblioteca/regras.json. tests/test_paridade.py compara os dois. */
(function (raiz) {
  const semAcento = t => (t || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  const limpa = t => semAcento(t).replace(/[^a-z0-9]+/g, ' ').trim();
  const ORDEM = { avaliar: 1, urgente: 2, vida: 3 };
  function criar(R) {
    const semIgnorados = t => { t = ' ' + t + ' '; for (const f of R.ignorar) t = t.split(' ' + f + ' ').join(' '); return t; };
    const pedacos = texto => semAcento(texto).replace(/[,.;:!?\n\r()]+/g, '|').replace(/\b(mas|porem|e|so que|agora)\b/g, '|')
      .split('|').map(x => semIgnorados(limpa(x))).filter(p => p.trim());
    function alertas(texto) {
      const achados = []; let negou = false;
      for (const p of pedacos(texto)) {
        const w = p.trim().split(/\s+/);
        const herda = negou && w.length <= 2 && !w.some(x => R.firmes.includes(x));
        for (const a of R.palavras) {
          const i = p.indexOf(' ' + a.t + (a.inteiro ? ' ' : ''));
          if (i < 0) continue;
          if (!a.firme && (herda || p.slice(0, i).trim().split(/\s+/).slice(-4).some(x => R.negadores.includes(x)))) continue;
          achados.push([a.t, a.nivel]);
        }
        negou = (w.length > 1 && w.some(x => R.negadores.includes(x))) || herda;
      }
      return achados;
    }
    const nivel = l => l.reduce((m, [, n]) => !m || ORDEM[n] > ORDEM[m] ? n : m, null);
    function regioes(texto) {
      const t = semIgnorados(limpa(texto)).replace(/ nervo do dente /g, ' dente '), tem = w => t.includes(' ' + limpa(w) + ' ');
      let achou = R.regioes.filter(r => r.busca.some(tem)).map(r => r.id);
      if (tem('entre os ombros')) achou = achou.filter(r => r !== 'ombro');
      if (['costas', 'costa', 'coluna', 'espinhaco'].some(tem) && !achou.includes('lombar') && !achou.includes('costas')) {
        if (/ (embaixo|baixo|final) /.test(t)) achou.push('lombar');
        else if (/ (cima|alto|alta) /.test(t)) achou.push('costas');
        else achou.push('lombar', 'costas');
      }
      if (!achou.length && ['perna', 'pernas', 'coxa'].some(tem)) achou = ['quadril', 'joelho', 'tornozelo'];
      if (!achou.length && ['braco', 'cotovelo'].some(tem)) achou = ['ombro', 'punho'];
      return achou;
    }
    const entender = t => { const a = alertas(t); return { regioes: regioes(t), alertas: a.map(x => x[0]), nivel: nivel(a) }; };
    function perguntas(id) {
      const r = R.regioes.find(x => x.id === id);
      return R.alertaGeral.map((t, i) => [t, R.alertaGeralUrgente.includes(i) ? 'urgente' : 'avaliar'])
        .concat(r.alerta.map((t, i) => [t, r.urgente.includes(i) ? 'urgente' : 'avaliar']));
    }
    return { entender, perguntas };
  }
  if (typeof module !== 'undefined') module.exports = criar; else raiz.criarRegras = criar;
})(this);
