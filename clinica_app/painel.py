"""O que o fisioterapeuta vê e faz."""
from datetime import datetime, timedelta

from . import base, biblioteca, canais, conversa, pessoas, regras


def linhas(db, sql, *a):
    return [dict(r) for r in db.execute(sql, a)]


def resumo(db):
    ps, sem = [], (datetime.now() - timedelta(days=3)).isoformat(timespec='seconds')
    for p in db.execute('SELECT * FROM pessoas WHERE consentiu_em IS NOT NULL ORDER BY COALESCE(ultima_em,criada_em) DESC'):
        dores = [r['dor'] for r in db.execute('SELECT dor FROM registros WHERE pessoa_id=? AND dor IS NOT NULL ORDER BY id', (p['id'],))]
        ab = db.execute('SELECT COUNT(*) n, MAX(CASE nivel WHEN \'vida\' THEN 3 WHEN \'urgente\' THEN 2 ELSE 1 END) g FROM alertas WHERE pessoa_id=? AND resolvido_em IS NULL', (p['id'],)).fetchone()
        ps.append({'id': p['id'], 'nome': p['nome'] or 'Sem nome', 'origem': p['origem'], 'situacao': p['situacao'], 'ultima_em': p['ultima_em'], 'dores': dores[-12:],
                   'regiao': ', '.join(regras.REGIOES[r]['nome'] for r in (p['regiao'] or '').split(',') if r in regras.REGIOES),
                   'alertas': ab['n'], 'grave': ab['g'] or 0, 'espera': db.execute('SELECT COUNT(*) FROM fila WHERE pessoa_id=? AND atendido_em IS NULL', (p['id'],)).fetchone()[0],
                   'sem_noticia': (p['ultima_em'] or p['criada_em']) < sem})
    fila = linhas(db, "SELECT f.id,f.pessoa_id,f.quando,f.motivo,p.nome,p.origem FROM fila f JOIN pessoas p ON p.id=f.pessoa_id WHERE atendido_em IS NULL ORDER BY (motivo='sinal de alerta') DESC, f.id")
    al = linhas(db, "SELECT a.*,p.nome FROM alertas a JOIN pessoas p ON p.id=a.pessoa_id WHERE resolvido_em IS NULL ORDER BY CASE nivel WHEN 'vida' THEN 0 WHEN 'urgente' THEN 1 ELSE 2 END, a.id DESC")
    rec = linhas(db, 'SELECT id,quando,remetente FROM emails_recusados WHERE visto_em IS NULL ORDER BY id DESC LIMIT 50')
    return {'emails_recusados': rec, 'pessoas': ps, 'fila': fila, 'alertas': al, 'canais': {c: canais.ligado(c) for c in canais.PRECISA},
            'rascunhos': sum(biblioteca.situacao(db, e) == 'rascunho' for e in biblioteca.rascunhos())}


def ficha(db, pid):
    p = pessoas.por_id(db, pid)
    r = {k: p[k] for k in ('id', 'nome', 'contato', 'contato_tipo', 'origem', 'situacao', 'criada_em', 'ultima_em', 'consentiu_em', 'regiao')}
    r['contato_validado'] = bool(p['contato_validado'])
    r['mesmo_contato'] = pessoas.mesmo_contato(db, p)
    for t in ('mensagens', 'envios', 'registros', 'alertas', 'fila', 'notas'):
        r[t] = linhas(db, f'SELECT * FROM {t} WHERE pessoa_id=? ORDER BY id', pid)
    r['plano'] = linhas(db, 'SELECT exercicio,dose FROM plano WHERE pessoa_id=?', pid)
    r['saida'] = linhas(db, 'SELECT canal,quando,status FROM saida WHERE pessoa_id=? ORDER BY id DESC LIMIT 10', pid)
    return r


def acervo(db):
    l = []
    for e in biblioteca.todos():
        c = biblioteca.cartao(e)
        c.update(situacao=biblioteca.situacao(db, e), pode_ir=biblioteca.entregavel(db, e), feito_por=e.get('feito_por'), da_semente=e['status'] == 'semente')
        d = db.execute('SELECT por,quando,veredito FROM decisoes WHERE exercicio=? ORDER BY id DESC LIMIT 1', (e['id'],)).fetchone()
        c['decisao'] = dict(d) if d else None
        l.append(c)
    return l


def _texto(v, n):
    if not isinstance(v, str) or not v.strip():
        raise base.Erro(400, 'Escreva alguma coisa.')
    return v.strip()[:n]


def enviar(db, pid, b):
    ids = b.get('exercicios') or []
    if not isinstance(ids, list) or len(ids) > 6 or not all(isinstance(i, str) for i in ids):
        raise base.Erro(400, 'Escolha até 6 exercícios.')
    m = conversa.do_fisio(db, pid, b.get('texto') if isinstance(b.get('texto'), str) else '', ids)
    d = pessoas.destino_externo(db, pessoas.por_id(db, pid))
    return {'status': canais.despachar(db, pid, d[0], d[1], m['texto'], m['exercicios']) if d else 'no site'}


def plano(db, pid, b):
    pessoas.por_id(db, pid)
    itens = b.get('itens')
    if not isinstance(itens, list) or len(itens) > 12:
        raise base.Erro(400, 'Plano inválido.')
    db.execute('DELETE FROM plano WHERE pessoa_id=?', (pid,))
    for i in itens:
        e = biblioteca.achar(i.get('exercicio')) if isinstance(i, dict) else None
        if not e or not biblioteca.entregavel(db, e):
            raise base.Erro(409, 'Há no plano um exercício que ainda não foi aprovado.')
        db.execute('INSERT OR REPLACE INTO plano VALUES (?,?,?)', (pid, e['id'], str(i.get('dose') or '').strip()[:160] or None))
    return {'ok': True}


def resolver(db, aid, b):
    """Resolver o alerta exige escrever a conduta. Liberar os exercícios é uma escolha à parte."""
    a = db.execute('SELECT * FROM alertas WHERE id=? AND resolvido_em IS NULL', (aid,)).fetchone()
    if not a:
        raise base.Erro(404, 'Alerta não encontrado ou já resolvido.')
    db.execute('UPDATE alertas SET resolvido_em=?, conduta=? WHERE id=?', (base.agora(), _texto(b.get('conduta'), 1000), aid))
    if b.get('liberar') is True:
        if db.execute('SELECT 1 FROM alertas WHERE pessoa_id=? AND resolvido_em IS NULL', (a['pessoa_id'],)).fetchone():
            raise base.Erro(409, 'Ainda há outro alerta aberto desta pessoa. Resolva todos antes de liberar.')
        liberar(db, a['pessoa_id'])
    return {'ok': True}


def liberar(db, pid):
    pessoas.por_id(db, pid)
    if db.execute('SELECT 1 FROM alertas WHERE pessoa_id=? AND resolvido_em IS NULL', (pid,)).fetchone():
        raise base.Erro(409, 'Resolva os alertas abertos antes de liberar.')
    # volta para o começo: a triagem é feita de novo antes de qualquer exercício automático (o que o fisioterapeuta manda pelo painel vai na hora)
    db.execute("UPDATE pessoas SET situacao='ativa', etapa='dor', triagem_ok='', tentativas=0 WHERE id=?", (pid,))
    db.execute("UPDATE fila SET atendido_em=? WHERE pessoa_id=? AND atendido_em IS NULL AND motivo IN ('sinal de alerta','escreveu com os exercícios em pausa')", (base.agora(), pid))
    base.auditar(db, f'ficha {pid} liberada')
    return {'ok': True}


def anotar(db, pid, b):
    pessoas.por_id(db, pid)
    db.execute('INSERT INTO notas(pessoa_id,quando,texto) VALUES (?,?,?)', (pid, base.agora(), _texto(b.get('texto'), 4000)))
    return {'ok': True}
