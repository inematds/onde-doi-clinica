import http.client
import json
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
for k in list(os.environ):
    if k.startswith(('CLINICA_', 'EMAIL_', 'SMTP_', 'IMAP_', 'TELEGRAM_', 'EVOLUTION_', 'WHATSAPP_')) or k == 'PUBLIC_URL':
        del os.environ[k]
SENHA = 'senha-de-teste-123'


class Caso(unittest.TestCase):
    """Cada teste com pasta de dados própria e nenhum canal ligado."""
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        os.environ['CLINICA_DADOS'] = self._t.name
        from clinica_app import base
        self.db = base.abrir()
        self.addCleanup(self._t.cleanup)
        self.addCleanup(self.db.close)

    def pessoa(self, contato='ana@exemplo.invalid', nome='Ana'):
        from clinica_app import pessoas
        r = pessoas.cadastrar(self.db, contato, nome, True)
        return pessoas.da_sessao(self.db, r['token'])['id'], r

    def fala(self, pid, *textos, canal='site'):
        from clinica_app import conversa
        for t in textos:
            r = conversa.responder(self.db, pid, canal, t)[0]
        return r

    def ligar(self, **v):
        for k, x in v.items():
            os.environ[k] = x
            self.addCleanup(os.environ.pop, k, None)

    def rascunho(self, ident='teste-novo', fonte=True):
        from clinica_app import biblioteca
        e = json.loads(json.dumps(next(x for x in biblioteca.SEMENTE if x['id'] == 'ponte')))
        e.update(id=ident, nome='Exercício de teste', status='aprovado', fonte={'nome': 'Fonte X', 'url': 'https://exemplo.org/x'} if fonte else None)
        return biblioteca.guardar_rascunho(e)


class CasoWeb(Caso):
    def setUp(self):
        super().setUp()
        from clinica_app import base, servidor
        with self.db:
            base.definir_senha(self.db, SENHA)
        self.srv = servidor.criar(porta=0, dados=self._t.name)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)

    def pede(self, metodo, rota, corpo=None, **cab):
        c = http.client.HTTPConnection('127.0.0.1', self.srv.server_port, timeout=15)
        h = {k.replace('_', '-'): v for k, v in cab.items()}
        if corpo is not None:
            h.setdefault('Content-Type', 'application/json')
        c.request(metodo, rota, json.dumps(corpo) if isinstance(corpo, dict) else corpo, h)
        r = c.getresponse()
        b = r.read()
        c.close()
        self.cab = r.headers
        try:
            return r.status, json.loads(b)
        except ValueError:
            return r.status, b

    def entrar(self):
        s, _ = self.pede('POST', '/api/painel/entrar', {'senha': SENHA})
        self.assertEqual(s, 200)
        return self.cab['Set-Cookie'].split(';')[0]
