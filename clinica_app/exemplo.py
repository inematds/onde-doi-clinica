"""Pessoas FICTÍCIAS para conhecer o painel. As conversas passam pelo sistema de verdade; só as datas são recuadas."""
from datetime import datetime, timedelta

from . import base, conversa, painel, pessoas

ROTEIROS = [
    ('Marina (exemplo)', 'marina@exemplo.invalid', [(9, ['dói embaixo nas costas', 'não', '6']), (7, ['fiz os dois, dor 5']), (5, ['consegui, dor 4']), (3, ['fiz hoje, dor 3']), (1, ['fiz, dor 2'])]),
    ('Jorge (exemplo)', '11 90000-0002', [(6, ['meu joelho dói quando subo escada', 'nenhum', '4']), (4, ['fiz, dor 4']), (2, ['não consegui fazer, dor 5']), (0, ['posso fazer isso de manhã e de noite?'])]),
    ('Célia (exemplo)', 'celia@exemplo.invalid', [(4, ['dor no pescoço', 'não', '3']), (2, ['fiz, dor 3']), (0, ['agora está formigando o braço'])]),
    ('Rui (exemplo)', '11 90000-0004', [(8, ['dói o ombro direito', 'nenhum', '5']), (6, ['fiz, dor 4'])]),
    ('Tânia (exemplo)', 'tania@exemplo.invalid', [(1, ['dor na lombar', '4'])]),
]


def preencher(db):
    if db.execute("SELECT 1 FROM pessoas WHERE nome LIKE '%(exemplo)'").fetchone():
        raise base.Erro(409, 'As pessoas de exemplo já estão no painel.')
    hoje = datetime.now().replace(hour=9, minute=0, second=0, microsecond=0)
    for nome, contato, dias in ROTEIROS:
        pid = pessoas.da_sessao(db, pessoas.cadastrar(db, contato, nome, True)['token'])['id']
        ultimo = {t: 0 for t in ('mensagens', 'envios', 'registros', 'alertas', 'fila')}
        for atras, falas in dias:
            for f in falas:
                conversa.responder(db, pid, 'site', f)
            q = (min(hoje, datetime.now()) - timedelta(days=atras)).isoformat(timespec='seconds')
            for t in ultimo:
                db.execute(f'UPDATE {t} SET quando=? WHERE pessoa_id=? AND id>?', (q, pid, ultimo[t]))
                ultimo[t] = db.execute(f'SELECT COALESCE(MAX(id),0) FROM {t}').fetchone()[0]
            db.execute('UPDATE pessoas SET ultima_em=?, criada_em=MIN(criada_em,?) WHERE id=?', (q, q, pid))
    p = db.execute("SELECT id FROM pessoas WHERE nome LIKE 'Marina%'").fetchone()['id']
    painel.anotar(db, p, {'texto': 'Exemplo de anotação: dor caiu de 6 para 2 em nove dias. Manter e reavaliar.'})
    return f'{len(ROTEIROS)} pessoas fictícias no painel. Para tirar, apague cada ficha pelo painel.'
