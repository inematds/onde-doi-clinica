import json
import threading
from email import message_from_bytes, policy
from http.server import BaseHTTPRequestHandler, HTTPServer

from apoio import RAIZ, Caso
from clinica_app import base, canais, painel, pessoas

EML = (RAIZ / 'tests/fixtures/dor.eml').read_bytes()


def eml(corpo, ident, de='Bia <bia@exemplo.invalid>', extra=''):
    return f'From: {de}\r\nTo: clinica@exemplo.invalid\r\nSubject: Re: oi\r\nMessage-ID: <{ident}@x>\r\n{extra}Content-Type: text/plain; charset=utf-8\r\n\r\n{corpo}\r\n'.encode()


class Email(Caso):
    def saidas(self):
        return [dict(r) for r in self.db.execute('SELECT * FROM saida ORDER BY id')]

    def test_aceite_antes_de_guardar_e_conversa_inteira(self):
        pid = canais.receber_email(self.db, EML)
        self.assertIn('ACEITO', self.saidas()[-1]['texto'])
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM mensagens').fetchone()[0], 0)
        self.assertEqual(painel.resumo(self.db)['pessoas'], [])
        for i, t in enumerate(('ACEITO', 'dói embaixo nas costas\n\nEm seg., 1 de jan. de 2027, Clínica escreveu:\n> dor no peito', 'não', '4')):
            self.assertEqual(canais.receber_email(self.db, eml(t, i)), pid)
        s = self.saidas()[-1]
        self.assertEqual((s['canal'], s['status'], len(s['exercicios'].split(','))), ('email', 'simulado', 2))
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM alertas').fetchone()[0], 0)  # o texto citado não conta

    def test_urgencia_responde_mesmo_sem_aceite(self):
        canais.receber_email(self.db, eml('estou com dor no peito', 'u'))
        self.assertIn('192', self.saidas()[-1]['texto'])
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM mensagens').fetchone()[0], 0)

    def test_ignora_repetida_e_automatica(self):
        self.assertIsNotNone(canais.receber_email(self.db, EML))
        self.assertIsNone(canais.receber_email(self.db, EML))
        self.assertIsNone(canais.receber_email(self.db, eml('x', 'a', extra='Auto-Submitted: auto-replied\r\n')))
        self.assertIsNone(canais.receber_email(self.db, eml('x', 'b', de='no-reply@exemplo.invalid')))

    def test_email_do_canal_nao_entra_na_ficha_do_site(self):
        a, _ = self.pessoa('bia@exemplo.invalid')
        self.assertNotEqual(canais.receber_email(self.db, eml('oi', 1)), a)

    def test_mensagem_leva_foto_e_gif(self):
        from clinica_app import biblioteca
        m = message_from_bytes(canais.montar_email('a@b.com', 'Oi <b>', [biblioteca.achar('ponte')]).as_bytes(), policy=policy.default)
        tipos = [p.get_content_type() for p in m.walk()]
        self.assertIn('image/jpeg', tipos)
        self.assertIn('image/gif', tipos)
        h = m.get_body(('html',)).get_content()
        self.assertIn('Oi &lt;b&gt;', h)
        cids = [p['Content-ID'][1:-1] for p in m.walk() if p.get_content_maintype() == 'image']
        self.assertTrue(all('cid:' + c in h for c in cids))
        self.assertIn('Fonte: ', m.get_body(('plain',)).get_content())

    def test_caixa_de_entrada_simulada(self):
        with self.assertRaises(base.Erro):
            canais.buscar_emails(self.db)
        self.ligar(CLINICA_EMAIL='ligado', EMAIL_ENDERECO='clinica@exemplo.invalid', EMAIL_USUARIO='u', EMAIL_SENHA='s', SMTP_SERVIDOR='127.0.0.1', SMTP_PORTA='1', IMAP_SERVIDOR='x', EMAIL_AUTENTICADOR='mx.exemplo.invalid')

        class Falso:
            vistas = []
            def login(self, *a): pass
            def select(self, *a): pass
            def search(self, *a): return 'OK', [b'1']
            def fetch(self, *a): return 'OK', [(b'1', b'Authentication-Results: mx.exemplo.invalid; spf=pass; dmarc=pass\r\n' + EML)]
            def store(self, i, *a): self.vistas.append(i)
            def logout(self): pass
        self.assertEqual(canais.buscar_emails(self.db, Falso()), 1)
        self.assertEqual(Falso.vistas, [b'1'])
        for falso in (b'', b'Authentication-Results: outro.invalid; dmarc=pass\r\n', b'Authentication-Results: mx.exemplo.invalid; dmarc=fail\r\nAuthentication-Results: mx.exemplo.invalid; dmarc=pass\r\n'):
            self.assertEqual(canais.receber_email(self.db, falso + eml('oi', 'z')), canais.RECUSADO)  # remetente sem o carimbo do provedor
        self.assertEqual([e['remetente'] for e in painel.resumo(self.db)['emails_recusados']], ['bia@exemplo.invalid'])
        Falso.fetch = lambda *a: ('OK', [(b'1', eml('encaminhada', 'y'))])
        self.assertEqual((canais.buscar_emails(self.db, Falso()), Falso.vistas), (0, [b'1']))  # recusada continua não lida
        self.assertTrue(self.saidas()[-1]['status'].startswith('falhou'))  # servidor fora: fica registrado, não some


class Falsa(BaseHTTPRequestHandler):
    def do_POST(self):
        self.server.pedidos.append((self.path, self.headers.get('Content-Type'), self.rfile.read(int(self.headers['Content-Length']))))
        self.send_response(200); self.end_headers(); self.wfile.write(b'{}')

    def log_message(self, *a): pass


class Mensageiros(Caso):
    def setUp(self):
        super().setUp()
        self.s = HTTPServer(('127.0.0.1', 0), Falsa)
        self.s.pedidos = []
        threading.Thread(target=self.s.serve_forever, daemon=True).start()
        self.addCleanup(self.s.server_close)
        self.addCleanup(self.s.shutdown)
        self.url = f'http://127.0.0.1:{self.s.server_port}'

    def test_desligados_por_padrao(self):
        for f in (canais.webhook_telegram, canais.webhook_whatsapp):
            with self.assertRaises(base.Erro) as x:
                f(self.db, {}, {})
            self.assertEqual(x.exception.status, 404)

    def test_telegram(self):
        self.ligar(CLINICA_TELEGRAM='ligado', TELEGRAM_TOKEN='T', TELEGRAM_SEGREDO='seg', TELEGRAM_API_URL=self.url)
        cab, n = {'X-Telegram-Bot-Api-Secret-Token': 'seg'}, [0]
        with self.assertRaises(base.Erro):
            canais.webhook_telegram(self.db, {}, {})

        def manda(t, tipo='private'):
            n[0] += 1
            canais.webhook_telegram(self.db, cab, {'update_id': n[0], 'message': {'chat': {'id': 77, 'type': tipo, 'first_name': 'Leo'}, 'text': t}})
        manda('oi', 'group')
        self.assertEqual(self.s.pedidos, [])
        for t in ('/start', 'aceito', 'dói o joelho', 'não', '3'):
            manda(t)
        self.assertEqual([p[0].split('/')[-1] for p in self.s.pedidos][-7:], ['sendMessage', 'sendPhoto', 'sendAnimation', 'sendMessage', 'sendPhoto', 'sendAnimation', 'sendMessage'])
        self.assertEqual(self.db.execute('SELECT status FROM saida ORDER BY id DESC').fetchone()[0], 'enviado')
        pid = pessoas.do_canal(self.db, 'telegram', '77')['id']
        self.assertEqual(painel.enviar(self.db, pid, {'texto': 'Como passou?'})['status'], 'enviado')

    def test_whatsapp(self):
        self.ligar(CLINICA_WHATSAPP='ligado', EVOLUTION_URL=self.url, EVOLUTION_API_KEY='k', EVOLUTION_INSTANCIA='i', WHATSAPP_SEGREDO='seg')
        for i, t in enumerate(('oi', 'aceito', 'dói o ombro', 'não', '3', '3')):
            canais.webhook_whatsapp(self.db, {'X-Clinica-Segredo': 'seg'}, {'event': 'messages.upsert', 'data': {'key': {'id': min(i, 4), 'remoteJid': '5511900000000@s.whatsapp.net'}, 'pushName': 'Leo', 'message': {'conversation': t}}})
        self.assertEqual(len(self.s.pedidos), 7)  # 5 respostas + 2 fotos; a repetida não conta
        self.assertEqual(json.loads(self.s.pedidos[-1][2])['mediatype'], 'image')
