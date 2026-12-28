"""E-mail, Telegram e WhatsApp. Tudo DESLIGADO por padrão: a resposta fica na tabela "saida" como simulada.
Cada canal só liga com CLINICA_<CANAL>=ligado e as variáveis dele (ver .env.exemplo)."""
import base64
import hmac
import html
import json
import os
import re
import secrets
import smtplib
import urllib.request
from email import message_from_bytes, policy
from email.message import EmailMessage
from email.utils import make_msgid, parseaddr

from . import base, biblioteca, conversa, pessoas

V = os.environ.get
PRECISA = {'email': ('EMAIL_ENDERECO', 'EMAIL_USUARIO', 'EMAIL_SENHA', 'SMTP_SERVIDOR', 'EMAIL_AUTENTICADOR'), 'telegram': ('TELEGRAM_TOKEN', 'TELEGRAM_SEGREDO'),
           'whatsapp': ('EVOLUTION_URL', 'EVOLUTION_API_KEY', 'EVOLUTION_INSTANCIA', 'WHATSAPP_SEGREDO')}


def ligado(canal):
    return V('CLINICA_' + canal.upper()) == 'ligado' and all(V(n) for n in PRECISA[canal])


def legenda(e, dose=None):
    passos = '\n'.join(f'{i}. {p}' for i, p in enumerate(e['passos'], 1))
    r = f"{e['nome']}\n{passos}\nQuanto: {dose or e['dose']}\nCuidado: {e['evite']}\nErro comum: {e['erro']['texto']}\nPor dentro (ilustração, não promessa): {e['dentro']['texto']}\nFonte: {e['fonte']['nome']} {e['fonte']['url']}"
    if V('PUBLIC_URL'):
        r += f"\nVer animado: {V('PUBLIC_URL').rstrip('/')}/exercicio/{e['id']}"
    return r


# ---------- saída ----------
def despachar(db, pid, canal, destino, texto, ids):
    """Portão de saída: confere de novo se cada exercício pode ir, entrega (ou simula) e grava o resultado."""
    exs = [e for e in (biblioteca.achar(i) for i in ids) if e and biblioteca.entregavel(db, e)]
    if len(exs) != len(ids):
        raise base.Erro(409, 'Há exercício sem aprovação nesta mensagem.')
    doses = {r['exercicio']: r['dose'] for r in db.execute('SELECT * FROM plano WHERE pessoa_id=?', (pid,))}
    status = 'simulado'
    if ligado(canal):
        try:
            {'email': _smtp, 'telegram': _telegram, 'whatsapp': _whatsapp}[canal](destino, texto, exs, doses)
            status = 'enviado'
        except Exception as e:  # rede fora: fica pendente e aparece no painel; o texto do erro não leva credencial
            status = 'falhou: ' + type(e).__name__
    db.execute('INSERT INTO saida(canal,destino,pessoa_id,texto,exercicios,quando,status) VALUES (?,?,?,?,?,?,?)', (canal, destino, pid, texto, ','.join(ids), base.agora(), status))
    return status


def montar_email(destino, texto, exs, doses=None):
    """E-mail com a foto e o GIF de cada exercício dentro da mensagem."""
    m = EmailMessage()
    m['Subject'] = 'Onde Dói Clínica: resposta da sua conversa'
    m['From'], m['To'] = V('EMAIL_ENDERECO', 'clinica@exemplo.invalid'), destino
    m['Message-ID'] = make_msgid(domain='onde-doi-clinica.invalid')
    m['Auto-Submitted'] = 'auto-replied'
    doses = doses or {}
    m.set_content('\n\n'.join([texto] + [legenda(e, doses.get(e['id'])) for e in exs]))
    h, partes = f"<p>{html.escape(texto).replace(chr(10), '<br>')}</p>", []
    for e in exs:
        h += f"<hr><h2>{html.escape(e['nome'])}</h2>"
        for tipo, sub in (('foto', 'jpeg'), ('gif', 'gif')):
            a = biblioteca.arquivo(e['id'], tipo)
            if a:
                cid = f"{secrets.token_hex(8)}@clinica"
                partes.append((a, sub, cid, f"{e['id']}.{'jpg' if tipo == 'foto' else 'gif'}"))
                h += f'<p><img src="cid:{cid}" alt="{html.escape(e["nome"])}" style="max-width:100%"></p>'
        h += '<p>' + html.escape(legenda(e, doses.get(e['id']))).replace('\n', '<br>') + '</p>'
    m.add_alternative(f'<div style="font-family:sans-serif;font-size:16px;line-height:1.5">{h}</div>', subtype='html')
    for a, sub, cid, nome in partes:
        m.get_payload()[1].add_related(a.read_bytes(), 'image', sub, cid=f'<{cid}>', filename=nome)
    return m


def _smtp(destino, texto, exs, doses):
    with smtplib.SMTP_SSL(V('SMTP_SERVIDOR'), int(V('SMTP_PORTA', '465')), timeout=20) as s:
        s.login(V('EMAIL_USUARIO'), V('EMAIL_SENHA'))
        s.send_message(montar_email(destino, texto, exs, doses))


def _post(url, corpo, tipo='application/json', cab=None):
    req = urllib.request.Request(url, data=corpo if isinstance(corpo, bytes) else json.dumps(corpo).encode(), headers={'Content-Type': tipo, **(cab or {})}, method='POST')
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read()


def _telegram(destino, texto, exs, doses):
    raiz = V('TELEGRAM_API_URL', 'https://api.telegram.org').rstrip('/') + '/bot' + V('TELEGRAM_TOKEN')
    _post(raiz + '/sendMessage', {'chat_id': destino, 'text': texto[:4096]})
    for e in exs:
        for tipo, metodo, campo, mime in (('foto', 'sendPhoto', 'photo', 'image/jpeg'), ('gif', 'sendAnimation', 'animation', 'image/gif')):
            a = biblioteca.arquivo(e['id'], tipo)
            if a:
                lim = '----clinica' + secrets.token_hex(12)
                corpo = b''.join([f'--{lim}\r\nContent-Disposition: form-data; name="chat_id"\r\n\r\n{destino}\r\n'.encode(),
                                  f'--{lim}\r\nContent-Disposition: form-data; name="{campo}"; filename="{a.name}"\r\nContent-Type: {mime}\r\n\r\n'.encode(), a.read_bytes(), f'\r\n--{lim}--\r\n'.encode()])
                _post(f'{raiz}/{metodo}', corpo, 'multipart/form-data; boundary=' + lim)
        _post(raiz + '/sendMessage', {'chat_id': destino, 'text': legenda(e, doses.get(e['id']))[:4096]})


def _whatsapp(destino, texto, exs, doses):
    raiz, inst, cab = V('EVOLUTION_URL').rstrip('/'), V('EVOLUTION_INSTANCIA'), {'apikey': V('EVOLUTION_API_KEY')}
    _post(f'{raiz}/message/sendText/{inst}', {'number': destino, 'text': texto}, cab=cab)
    for e in exs:
        leg = legenda(e, doses.get(e['id']))
        a = biblioteca.arquivo(e['id'], 'foto') or biblioteca.arquivo(e['id'], 'gif')
        if a:
            _post(f'{raiz}/message/sendMedia/{inst}', {'number': destino, 'mediatype': 'image', 'mimetype': 'image/jpeg' if a.suffix == '.jpg' else 'image/gif',
                                                      'fileName': a.name, 'media': base64.b64encode(a.read_bytes()).decode(), 'caption': leg}, cab=cab)
        else:
            _post(f'{raiz}/message/sendText/{inst}', {'number': destino, 'text': leg}, cab=cab)


# ---------- entrada ----------
def nova(db, canal, ident):
    """False se esta mensagem já foi tratada (os serviços reenviam)."""
    return db.execute('INSERT OR IGNORE INTO recebidas VALUES (?,?)', (canal, str(ident)[:300])).rowcount == 1


def receber(db, canal, valor, nome, texto):
    """Mensagem de quem já vem identificado pelo canal."""
    p = pessoas.do_canal(db, canal, valor, nome)
    for r in conversa.responder(db, p['id'], canal, texto):
        despachar(db, p['id'], canal, valor, r['texto'], r['exercicios'])
    return p['id']


def corta_citacao(t):
    """Tira do e-mail a resposta citada e a assinatura."""
    fora = []
    for l in t.replace('\r', '').split('\n'):
        if re.match(r'^\s*(>|--\s*$|_{8,}|-{4,}\s*(mensagem original|original message))', l, re.I) or re.match(r'^\s*(em|on)\b.{5,200}(escreveu|wrote):\s*$', l, re.I) or re.match(r'^\s*(de|from):\s.+@', l, re.I):
            break
        fora.append(l)
    return '\n'.join(fora).strip()


RECUSADO = 'recusado'


def remetente_confere(m):
    """O remetente de um e-mail é fácil de falsificar. Só vale o carimbo do SEU provedor (EMAIL_AUTENTICADOR), que é o primeiro cabeçalho
    Authentication-Results, com dmarc=pass. Isso confere o DOMÍNIO de quem mandou, não a pessoa."""
    quem, _, resto = str((m.get_all('Authentication-Results') or [''])[0]).partition(';')
    return quem.split()[:1] == [V('EMAIL_AUTENTICADOR')] and re.search(r'\bdmarc=pass\b', resto, re.I) is not None


def receber_email(db, bruto):
    m = message_from_bytes(bruto, policy=policy.default)
    if ligado('email') and not remetente_confere(m):
        # não entra em ficha nenhuma; o painel avisa e a mensagem continua não lida na caixa, para alguém conferir
        if nova(db, 'email-recusado', m.get('Message-ID') or base.digere(bruto.decode('utf-8', 'replace'))):
            db.execute('INSERT INTO emails_recusados(quando,remetente) VALUES (?,?)', (base.agora(), parseaddr(str(m.get('From', '')))[1][:200] or 'sem remetente'))
        return RECUSADO
    nome, de = parseaddr(str(m.get('From', '')))
    de = de.lower()
    auto = str(m.get('Auto-Submitted', 'no')).lower() != 'no' or m.get('List-Id') or str(m.get('Precedence', '')).lower() in ('bulk', 'list', 'junk')
    if auto or re.match(r'(no-?reply|mailer-daemon|postmaster)@?', de) or de == V('EMAIL_ENDERECO', '').lower():
        return None
    try:
        tipo, de = base.ler_contato(de)
    except base.Erro:
        return None
    if tipo != 'email' or not nova(db, 'email', m.get('Message-ID') or base.digere(bruto.decode('utf-8', 'replace'))):
        return None
    corpo = m.get_body(('plain', 'html'))
    t = corpo.get_content() if corpo else ''
    if corpo and corpo.get_content_type() == 'text/html':
        t = html.unescape(re.sub(r'<[^>]+>', ' ', re.sub(r'(?is)<(script|style).*?</\1>|<blockquote.*', ' ', re.sub(r'(?i)<br\s*/?>|</p>|</div>', '\n', t))))
    t = corta_citacao(t) or str(m.get('Subject', '')).strip()
    return receber(db, 'email', de, nome, t) if t else None


def buscar_emails(db, imap=None):
    """Uma volta na caixa de entrada: só lê as não lidas. Precisa do canal ligado."""
    if not ligado('email') or not V('IMAP_SERVIDOR'):
        raise base.Erro(409, 'O e-mail está desligado. Veja .env.exemplo.')
    if imap is None:
        import imaplib
        imap = imaplib.IMAP4_SSL(V('IMAP_SERVIDOR'), int(V('IMAP_PORTA', '993')), timeout=30)
    n = 0
    try:
        imap.login(V('EMAIL_USUARIO'), V('EMAIL_SENHA'))
        imap.select(V('IMAP_PASTA', 'INBOX'))
        _, d = imap.search(None, 'UNSEEN')
        for i in (d[0] or b'').split()[:50]:
            _, msg = imap.fetch(i, '(BODY.PEEK[])')
            with db:
                r = receber_email(db, msg[0][1])
            if r != RECUSADO:
                n += r is not None
                imap.store(i, '+FLAGS', '\\Seen')
    finally:
        imap.logout()
    return n


def _igual(a, b):
    return bool(b) and hmac.compare_digest(str(a or '').encode(), b.encode())


def webhook_telegram(db, cab, b):
    if not ligado('telegram'):
        raise base.Erro(404, 'Canal desligado.')
    if not _igual(cab.get('X-Telegram-Bot-Api-Secret-Token'), V('TELEGRAM_SEGREDO')):
        raise base.Erro(401, 'Segredo inválido.')
    m = b.get('message') if isinstance(b.get('message'), dict) else {}
    chat = m.get('chat') if isinstance(m.get('chat'), dict) else {}
    if chat.get('type') != 'private' or not isinstance(m.get('text'), str) or not m['text'].strip() or not nova(db, 'telegram', b.get('update_id')):
        return
    texto = 'oi' if m['text'].startswith('/start') else m['text']
    receber(db, 'telegram', str(chat['id']), str(chat.get('first_name') or ''), texto)


def webhook_whatsapp(db, cab, b):
    if not ligado('whatsapp'):
        raise base.Erro(404, 'Canal desligado.')
    if not _igual(cab.get('X-Clinica-Segredo'), V('WHATSAPP_SEGREDO')):
        raise base.Erro(401, 'Segredo inválido.')
    d = b.get('data') if isinstance(b.get('data'), dict) else {}
    k = d.get('key') if isinstance(d.get('key'), dict) else {}
    jid, msg = str(k.get('remoteJid') or ''), d.get('message') if isinstance(d.get('message'), dict) else {}
    texto = msg.get('conversation') or (msg.get('extendedTextMessage') or {}).get('text')
    m = re.fullmatch(r'(\d{8,15})(:\d+)?@s\.whatsapp\.net', jid)
    if str(b.get('event', '')).lower().replace('_', '.') != 'messages.upsert' or k.get('fromMe') or not m or not isinstance(texto, str) or not texto.strip() or not nova(db, 'whatsapp', k.get('id')):
        return
    receber(db, 'whatsapp', m[1], str(d.get('pushName') or ''), texto)
