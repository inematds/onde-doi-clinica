from apoio import SENHA, CasoWeb
from clinica_app import biblioteca


class Web(CasoWeb):
    def cadastro(self, contato='ana@exemplo.invalid'):
        s, r = self.pede('POST', '/api/cadastro', {'contato': contato, 'nome': 'Ana', 'aceito': True})
        self.assertEqual(s, 200, r)
        return r

    def fala(self, tok, t):
        self.assertEqual(self.pede('POST', '/api/mensagem', {'texto': t}, Authorization='Bearer ' + tok)[0], 200)
        return self.pede('GET', '/api/conversa', Authorization='Bearer ' + tok)[1]

    def test_ponta_a_ponta(self):
        t = self.cadastro()['token']
        for f in ('dói embaixo nas costas', 'não'):
            self.assertEqual(self.fala(t, f)['exercicios'], {})
        d = self.fala(t, '5')
        self.assertEqual(len(d['exercicios']), 2)
        for i in d['exercicios']:
            for a in (f'svg/{i}-certo.svg', f'svg/{i}-erro.svg', f'svg/{i}-dentro.svg', f'fotos/{i}.jpg', f'gif/{i}.gif'):
                self.assertEqual(self.pede('GET', '/biblioteca/' + a)[0], 200, a)
        self.fala(t, 'fiz, dor 3')
        c = self.entrar()
        r = self.pede('GET', '/api/painel/resumo', Cookie=c)[1]
        self.assertEqual(r['pessoas'][0]['dores'], [5, 3])
        pid = r['pessoas'][0]['id']
        self.assertEqual(self.pede('POST', f'/api/painel/pessoa/{pid}/enviar', {'texto': 'Continue assim', 'exercicios': ['gato']}, Cookie=c)[1], {'status': 'no site'})
        m = self.pede('GET', '/api/conversa', Authorization='Bearer ' + t)[1]['mensagens'][-1]
        self.assertEqual((m['autor'], m['exercicios']), ('fisio', ['gato']))

    def test_pausa_esconde_os_exercicios_ja_enviados(self):
        t = self.cadastro()['token']
        for f in ('dói o joelho', 'não', '3'):
            d = self.fala(t, f)
        self.assertEqual(len(d['exercicios']), 2)
        d = self.fala(t, 'agora formiga a perna')
        self.assertTrue(d['pausada'])
        self.assertEqual(d['exercicios'], {})

    def test_painel_exige_senha(self):
        for m, r in (('GET', 'resumo'), ('GET', 'biblioteca'), ('GET', 'pessoa/1'), ('POST', 'pessoa/1/enviar'), ('POST', 'pessoa/1/apagar'), ('POST', 'biblioteca/ponte')):
            for cab in ({}, {'Cookie': 'painel=x'}):
                self.assertEqual(self.pede(m, '/api/painel/' + r, {} if m == 'POST' else None, **cab)[0], 401, r)
        self.assertEqual(self.pede('POST', '/api/painel/entrar', {'senha': 'errada'})[0], 401)
        c = self.entrar()
        self.assertIn('HttpOnly; SameSite=Strict', self.cab['Set-Cookie'])
        self.pede('POST', '/api/painel/sair', {}, Cookie=c)
        self.assertEqual(self.pede('GET', '/api/painel/resumo', Cookie=c)[0], 401)

    def test_historico_nao_abre_so_com_o_contato(self):
        t = self.cadastro()['token']
        self.fala(t, 'segredo: dói o joelho')
        outro = self.cadastro()
        d = self.pede('GET', '/api/conversa', Authorization='Bearer ' + outro['token'])
        self.assertNotIn('segredo', str(d))
        self.assertEqual(self.pede('GET', '/api/conversa')[0], 401)
        for x in ('ana@exemplo.invalid', '', None, 'AAAAA-AAAAA'):
            self.assertEqual(self.pede('POST', '/api/voltar', {'codigo': x})[0], 401)

    def test_rascunho_so_no_painel(self):
        e = self.rascunho()
        self.assertEqual(self.pede('GET', f'/biblioteca/svg/{e["id"]}-certo.svg')[0], 404)
        self.assertEqual(self.pede('GET', '/api/exercicio/' + e['id'])[0], 404)
        c = self.entrar()
        self.assertEqual(self.pede('GET', f'/biblioteca/svg/{e["id"]}-certo.svg', Cookie=c)[0], 200)
        self.assertEqual(self.pede('POST', '/api/painel/biblioteca/' + e['id'], {'veredito': 'aprovado', 'por': 'Dra. Teste'}, Cookie=c)[1], {'situacao': 'aprovado'})
        self.assertEqual(self.pede('GET', '/api/exercicio/' + e['id'])[0], 200)

    def test_pedidos_ruins(self):
        self.assertEqual(self.pede('POST', '/api/cadastro', 'contato=a', Content_Type='application/x-www-form-urlencoded')[0], 415)
        self.assertEqual(self.pede('POST', '/api/cadastro', '[1]')[0], 400)
        self.assertEqual(self.pede('POST', '/api/cadastro', '{')[0], 400)
        for r in ('/dados/clinica.db', '/../clinica', '/web/../.env', '/biblioteca/../clinica', '/%2e%2e/.env', '/.env', '/api/nada', '/biblioteca/svg/../../clinica'):
            self.assertEqual(self.pede('GET', r)[0], 404, r)

    def test_freio_na_senha(self):
        l = [self.pede('POST', '/api/painel/entrar', {'senha': 'x'})[0] for _ in range(9)]
        self.assertEqual((l[0], l[-1]), (401, 429))
        self.assertEqual(self.pede('POST', '/api/painel/entrar', {'senha': SENHA})[0], 429)

    def test_paginas(self):
        for r in ('/', '/painel', '/demo/', '/demo/demo.js', '/web/comum.js', '/web/chat.js', '/web/painel.js', '/exercicio/ponte', '/biblioteca/regras.json', '/api/saude'):
            self.assertEqual(self.pede('GET', r)[0], 200, r)
        self.assertIn("script-src 'self'", self.cab['Content-Security-Policy'])
