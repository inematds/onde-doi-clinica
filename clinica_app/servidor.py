"""HTTP em cima da biblioteca padrão. Uma transação por pedido."""
import json
import mimetypes
import re
import sys
import threading
import time
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit

from . import base, biblioteca, canais, conversa, painel, pessoas, regras

RAIZ = regras.RAIZ
TRAVA = threading.Lock()
PAGINAS = {'/': 'web/index.html', '/painel': 'web/painel.html', '/web/comum.css': 'web/comum.css', '/web/comum.js': 'web/comum.js', '/web/chat.js': 'web/chat.js',
           '/web/painel.js': 'web/painel.js', '/web/painel.css': 'web/painel.css', '/web/exercicio.js': 'web/exercicio.js', '/demo/': 'app/index.html', '/demo/demo.js': 'app/demo.js', '/demo/regras.js': 'app/regras.js'}
CSP = "default-src 'none'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
LIMITES = {'entrar': (8, 300), 'cadastro': (10, 600), 'codigo': (8, 600), 'mensagem': (30, 60)}


class Freio:
    """Conta tentativas por endereço. Na memória: reiniciar zera."""
    def __init__(self):
        self.v, self.t = {}, threading.Lock()

    def passar(self, tipo, quem):
        n, janela = LIMITES[tipo]
        with self.t:
            q = time.monotonic()
            l = [x for x in self.v.get((tipo, quem), []) if q - x < janela]
            if len(l) >= n:
                raise base.Erro(429, 'Muitas tentativas. Espere alguns minutos.')
            self.v[(tipo, quem)] = l + [q]


def publico(db, metodo, rota, b, h):
    if metodo == 'POST' and rota == '/api/cadastro':
        h.freio('cadastro')
        r = pessoas.cadastrar(db, b.get('contato') if isinstance(b.get('contato'), str) else '', b.get('nome') if isinstance(b.get('nome'), str) else '', b.get('aceito'))
        pid = pessoas.da_sessao(db, r['token'])['id']
        conversa.gravar(db, pid, 'site', 'sistema', 'Oi! Me conte com as suas palavras: onde dói?')
        return r
    if metodo == 'POST' and rota == '/api/voltar':
        h.freio('codigo')
        return pessoas.voltar(db, b.get('codigo'))
    if metodo == 'GET' and rota == '/api/conversa':
        p = pessoas.da_sessao(db, h.token())
        ids, ms = set(), []
        for m in db.execute('SELECT quando,autor,texto,exercicios FROM mensagens WHERE pessoa_id=? ORDER BY id', (p['id'],)):
            l = [i for i in m['exercicios'].split(',') if i]
            ids |= set(l)
            ms.append({'quando': m['quando'], 'autor': m['autor'], 'texto': m['texto'], 'exercicios': l})
        doses = {r['exercicio']: r['dose'] for r in db.execute('SELECT * FROM plano WHERE pessoa_id=?', (p['id'],))}
        exs = {i: biblioteca.cartao(e, doses.get(i)) for i in ids if p['situacao'] != 'pausada' and (e := biblioteca.achar(i)) and biblioteca.entregavel(db, e)}
        return {'mensagens': ms, 'exercicios': exs, 'pausada': p['situacao'] == 'pausada'}
    if metodo == 'POST' and rota == '/api/mensagem':
        h.freio('mensagem')
        p = pessoas.da_sessao(db, h.token())
        conversa.responder(db, p['id'], 'site', b.get('texto') if isinstance(b.get('texto'), str) else '')
        return {'ok': True}
    if metodo == 'POST' and rota == '/api/sair':
        db.execute('DELETE FROM sessoes WHERE token_hash=?', (base.digere(h.token()),))
        return {'ok': True}
    m = re.fullmatch(r'/api/exercicio/([a-z0-9-]+)', rota)
    if metodo == 'GET' and m:
        e = biblioteca.achar(m[1])
        if not e or not biblioteca.entregavel(db, e):
            raise base.Erro(404, 'Exercício não encontrado.')
        return biblioteca.cartao(e)
    if metodo == 'GET' and rota == '/api/saude':
        return {'ok': True}
    if metodo == 'POST' and rota == '/webhook/telegram':
        canais.webhook_telegram(db, h.headers, b)
        return {'ok': True}
    if metodo == 'POST' and rota == '/webhook/whatsapp':
        canais.webhook_whatsapp(db, h.headers, b)
        return {'ok': True}
    return None


def do_painel(db, metodo, rota, b):
    if metodo == 'GET':
        if rota == '/api/painel/resumo':
            return painel.resumo(db)
        if rota == '/api/painel/biblioteca':
            return {'exercicios': painel.acervo(db)}
        m = re.fullmatch(r'/api/painel/pessoa/(\d+)', rota)
        if m:
            return painel.ficha(db, int(m[1]))
        return None
    m = re.fullmatch(r'/api/painel/pessoa/(\d+)/(enviar|plano|nota|liberar|juntar|codigo|apagar)', rota)
    if m:
        pid, acao = int(m[1]), m[2]
        if acao == 'juntar':
            if b.get('confirmo') is not True or not isinstance(b.get('outra'), int):
                raise base.Erro(400, 'Confirme que as duas fichas são da mesma pessoa.')
            return pessoas.juntar(db, pid, b['outra'])
        if acao == 'apagar':
            if b.get('confirmo') is not True:
                raise base.Erro(400, 'Confirme antes de apagar.')
            pessoas.apagar(db, pid)
            return {'ok': True}
        return {'enviar': lambda: painel.enviar(db, pid, b), 'plano': lambda: painel.plano(db, pid, b), 'nota': lambda: painel.anotar(db, pid, b),
                'liberar': lambda: painel.liberar(db, pid), 'codigo': lambda: pessoas.novo_acesso(db, pid)}[acao]()
    m = re.fullmatch(r'/api/painel/alerta/(\d+)', rota)
    if m:
        return painel.resolver(db, int(m[1]), b)
    m = re.fullmatch(r'/api/painel/fila/(\d+)', rota)
    if m:
        db.execute('UPDATE fila SET atendido_em=? WHERE id=?', (base.agora(), int(m[1])))
        return {'ok': True}
    if rota == '/api/painel/emails-vistos':
        db.execute('UPDATE emails_recusados SET visto_em=? WHERE visto_em IS NULL', (base.agora(),))
        return {'ok': True}
    m = re.fullmatch(r'/api/painel/biblioteca/([a-z0-9-]+)', rota)
    if m:
        return {'situacao': biblioteca.decidir(db, m[1], b.get('veredito'), b.get('por') if isinstance(b.get('por'), str) else '')}
    return None


class Pedido(BaseHTTPRequestHandler):
    server_version, sys_version = 'OndeDoiClinica', ''
    timeout = 30

    def log_message(self, *a):  # nada de endereço ou texto de paciente no log
        pass

    def freio(self, tipo):
        self.server.freio.passar(tipo, self.client_address[0])

    def token(self):
        c = self.headers.get('Authorization', '')
        return c[7:] if c.startswith('Bearer ') else ''

    def cookie(self):
        try:
            c = SimpleCookie(self.headers.get('Cookie', '')).get('painel')
            return c.value if c else ''
        except Exception:
            return ''

    def mandar(self, status, corpo, tipo='application/json; charset=utf-8', cab=None):
        if not isinstance(corpo, bytes):
            corpo = json.dumps(corpo, ensure_ascii=False).encode()
        self.send_response(status)
        padrao = {'Content-Type': tipo, 'Content-Length': str(len(corpo)), 'X-Content-Type-Options': 'nosniff', 'Referrer-Policy': 'no-referrer', 'Content-Security-Policy': CSP, 'Cache-Control': 'no-store'}
        for k, v in {**padrao, **(cab or {})}.items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(corpo)

    def estatico(self, db, rota):
        if re.fullmatch(r'/exercicio/[a-z0-9-]+', rota):
            arq = RAIZ / 'web/exercicio.html'
        elif rota in PAGINAS:
            arq = RAIZ / PAGINAS[rota]
        elif rota == '/demo':
            return self.mandar(302, b'', cab={'Location': '/demo/'})
        elif rota in ('/biblioteca/regras.json', '/biblioteca/exercicios.json'):
            arq = RAIZ / rota[1:]
        else:
            m = re.fullmatch(r'/biblioteca/(?:svg|gif|fotos)/([a-z0-9-]+?)(?:-((?:certo|erro|dentro)(?:-parado)?))?\.(svg|gif|jpg)', rota)
            arq = biblioteca.arquivo(m[1], {'svg': m[2] or '', 'gif': 'gif', 'jpg': 'foto'}[m[3]]) if m else None
            if arq:  # desenho de rascunho só aparece para quem entrou no painel
                e = biblioteca.achar(m[1])
                if not e or not (biblioteca.entregavel(db, e) or base.painel_ok(db, self.cookie())):
                    arq = None
        if not arq or not arq.is_file():
            raise base.Erro(404, 'Página não encontrada.')
        tipo = mimetypes.guess_type(arq.name)[0] or 'application/octet-stream'
        self.mandar(200, arq.read_bytes(), tipo + ('; charset=utf-8' if tipo.startswith('text/') or 'javascript' in tipo or 'json' in tipo else ''), {'Cache-Control': 'no-cache'})

    def tratar(self):
        rota, db = unquote(urlsplit(self.path).path), None
        try:
            b = {}
            if self.command == 'POST':
                n = int(self.headers.get('Content-Length') or 0)
                if n > 200_000 or n < 0:
                    raise base.Erro(413, 'Mensagem grande demais.')
                if self.headers.get('Content-Type', '').split(';')[0].strip() != 'application/json':
                    raise base.Erro(415, 'Envie JSON.')  # também barra formulário vindo de outro site
                bruto = self.rfile.read(n)
                b = json.loads(bruto or b'{}')
                if not isinstance(b, dict):
                    raise base.Erro(400, 'Envie um objeto JSON.')
            db = base.abrir(self.server.dados)
            if self.command in ('GET', 'HEAD') and not rota.startswith('/api/'):
                return self.estatico(db, rota)
            cab = {}
            with TRAVA, db:
                if self.command == 'POST' and rota == '/api/painel/entrar':
                    self.freio('entrar')
                    t = base.entrar_painel(db, b.get('senha'))
                    seguro = '; Secure' if self.server.https else ''
                    r, cab = {'ok': True}, {'Set-Cookie': f'painel={t}; HttpOnly; SameSite=Strict; Path=/; Max-Age=43200{seguro}'}
                elif rota.startswith('/api/painel/'):
                    if not base.painel_ok(db, self.cookie()):
                        raise base.Erro(401, 'Entre com a senha do painel.')
                    if rota == '/api/painel/sair' and self.command == 'POST':
                        db.execute('DELETE FROM painel_sessoes WHERE token_hash=?', (base.digere(self.cookie()),))
                        r, cab = {'ok': True}, {'Set-Cookie': 'painel=; Max-Age=0; Path=/'}
                    else:
                        r = do_painel(db, self.command, rota, b)
                else:
                    r = publico(db, self.command, rota, b, self)
            if r is None:
                raise base.Erro(404, 'Endereço não encontrado.')
            self.mandar(200, r, cab=cab)
        except base.Erro as e:
            self.mandar(e.status, {'erro': e.texto})
        except (ValueError, UnicodeDecodeError):
            self.mandar(400, {'erro': 'Pedido inválido.'})
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:
            print('erro interno:', type(e).__name__, file=sys.stderr)
            self.mandar(500, {'erro': 'Algo deu errado aqui. Tente de novo.'})
        finally:
            if db:
                db.close()

    do_GET = do_POST = do_HEAD = tratar


def criar(host='127.0.0.1', porta=8090, dados=None, https=False):
    s = ThreadingHTTPServer((host, porta), Pedido)
    s.daemon_threads, s.dados, s.freio, s.https = True, dados or base.pasta_dados(), Freio(), https
    return s
