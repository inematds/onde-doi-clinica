"""Quem é quem. Cada ficha só abre com o token da sessão ou com o código entregue no cadastro."""
import secrets

from . import base, contato

LETRAS = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789'


def novo_codigo():
    c = ''.join(secrets.choice(LETRAS) for _ in range(10))
    return c[:5] + '-' + c[5:]


def _limpo(codigo):
    return ''.join(ch for ch in str(codigo or '').upper() if ch in LETRAS)


def abrir_sessao(db, pid):
    t = secrets.token_urlsafe(32)
    db.execute('INSERT INTO sessoes VALUES (?,?,?)', (base.digere(t), pid, base.agora()))
    return t


def cadastrar(db, texto_contato, nome='', consentiu=False):
    """Sempre cria uma ficha NOVA. Se o contato já existe, a resposta é a mesma: quem digitou não fica sabendo,
    e o fisioterapeuta vê no painel que há outra ficha com o mesmo contato."""
    if consentiu is not True:
        raise base.Erro(400, 'Para guardar a conversa, é preciso aceitar o aviso de dados de saúde.')
    tipo, valor = base.ler_contato(texto_contato)
    cod, q = novo_codigo(), base.agora()
    pid = db.execute('INSERT INTO pessoas(nome,contato,contato_tipo,origem,codigo_hash,consentiu_em,criada_em,ultima_em) VALUES (?,?,?,?,?,?,?,?)',
                     ((nome or '').strip()[:80], valor, tipo, 'site', base.digere(_limpo(cod)), q, q, q)).lastrowid
    return {'token': abrir_sessao(db, pid), 'codigo': cod}


def voltar(db, codigo):
    p = db.execute('SELECT id FROM pessoas WHERE codigo_hash=?', (base.digere(_limpo(codigo)),)).fetchone() if len(_limpo(codigo)) == 10 else None
    if not p:
        raise base.Erro(401, 'Código não encontrado. Confira as letras ou comece uma conversa nova.')
    return {'token': abrir_sessao(db, p['id'])}


def da_sessao(db, token):
    p = db.execute('SELECT p.* FROM sessoes s JOIN pessoas p ON p.id=s.pessoa_id WHERE s.token_hash=?', (base.digere(token or ''),)).fetchone()
    if not p:
        raise base.Erro(401, 'Entre de novo com o seu código ou comece uma conversa nova.')
    return p


def do_canal(db, canal, valor, nome=''):
    """Quem chega por Telegram, WhatsApp ou e-mail já vem identificado pelo canal. Nunca se junta sozinho a um contato digitado no site."""
    r = db.execute('SELECT p.* FROM identidades i JOIN pessoas p ON p.id=i.pessoa_id WHERE canal=? AND valor=?', (canal, valor)).fetchone()
    if r:
        return r
    q, tipo = base.agora(), {'email': 'email', 'whatsapp': 'telefone'}.get(canal, canal)
    pid = db.execute('INSERT INTO pessoas(nome,contato,contato_tipo,origem,criada_em,ultima_em) VALUES (?,?,?,?,?,?)', ((nome or '').strip()[:80], valor, tipo, canal, q, q)).lastrowid
    db.execute('INSERT INTO identidades VALUES (?,?,?)', (canal, valor, pid))
    return por_id(db, pid)


def por_id(db, pid):
    p = db.execute('SELECT * FROM pessoas WHERE id=?', (pid,)).fetchone()
    if not p:
        raise base.Erro(404, 'Ficha não encontrada.')
    return p


def mesmo_contato(db, p):
    return [r['id'] for r in db.execute('SELECT id FROM pessoas WHERE contato=? AND contato_tipo=? AND id<>? ORDER BY id', (p['contato'], p['contato_tipo'], p['id']))]


def juntar(db, destino, origem):
    """O fisioterapeuta confirmou que são a mesma pessoa. Todos os acessos antigos caem e sai um código novo, para ele entregar em mãos."""
    d, o = por_id(db, destino), por_id(db, origem)
    if destino == origem or (d['contato'], d['contato_tipo']) != (o['contato'], o['contato_tipo']):
        raise base.Erro(409, 'Só dá para juntar fichas com o mesmo contato.')
    for t in ('mensagens', 'envios', 'registros', 'alertas', 'fila', 'notas', 'saida', 'identidades'):
        db.execute(f'UPDATE {t} SET pessoa_id=? WHERE pessoa_id=?', (destino, origem))
    db.execute('INSERT OR IGNORE INTO plano SELECT ?,exercicio,dose FROM plano WHERE pessoa_id=?', (destino, origem))
    if 'pausada' in (d['situacao'], o['situacao']):
        db.execute("UPDATE pessoas SET situacao='pausada' WHERE id=?", (destino,))
    db.execute('DELETE FROM pessoas WHERE id=?', (origem,))
    base.auditar(db, f'ficha {origem} juntada à {destino}')
    return novo_acesso(db, destino)


def novo_acesso(db, pid):
    por_id(db, pid)
    cod = novo_codigo()
    db.execute('DELETE FROM sessoes WHERE pessoa_id=?', (pid,))
    db.execute('UPDATE pessoas SET codigo_hash=? WHERE id=?', (base.digere(_limpo(cod)), pid))
    base.auditar(db, f'código novo para a ficha {pid}')
    return {'codigo': cod}


def apagar(db, pid):
    por_id(db, pid)
    db.execute('DELETE FROM pessoas WHERE id=?', (pid,))
    base.auditar(db, f'ficha {pid} apagada')


def destino_externo(db, p):
    """(canal, endereço) para onde a resposta sai, ou None quando a pessoa lê no próprio site."""
    i = db.execute('SELECT canal,valor FROM identidades WHERE pessoa_id=? ORDER BY rowid DESC LIMIT 1', (p['id'],)).fetchone()
    if i:
        return i['canal'], i['valor']
    if contato.pode_enviar(p) and p['contato_tipo'] == 'email':
        return 'email', p['contato']
    return None
