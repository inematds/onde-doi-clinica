import json
import os
import re
import stat
import xml.etree.ElementTree as ET
from pathlib import Path

from apoio import RAIZ, Caso
from clinica_app import base, biblioteca, canais, conversa, gerar, painel, regras


class Semente(Caso):
    def test_completa(self):
        fontes = (RAIZ / 'FONTES.md').read_text(encoding='utf-8')
        self.assertEqual(len(biblioteca.SEMENTE), 20)
        for e in biblioteca.SEMENTE:
            with self.subTest(e['id']):
                self.assertTrue(biblioteca.fonte_ok(e))
                self.assertIn(e['fonte']['url'], fontes)
                self.assertIn(e['regiao'], regras.REGIOES)
                for t in ('gif', 'foto', *(v + p for v in biblioteca.VISTAS for p in ('', '-parado'))):
                    self.assertIsNotNone(biblioteca.arquivo(e['id'], t), t)
                self.assertNotRegex(json.dumps(e, ensure_ascii=False).lower(), r'\bcura\b|\bcurar\b|garantid|elimina a dor|hérnia')
        for r in regras.REGIOES:
            self.assertGreaterEqual(len(biblioteca.para_paciente(self.db, r)), 2, r)

    def test_desenhos_validos_e_se_mexem(self):
        for e in biblioteca.SEMENTE:
            for v in biblioteca.VISTAS:
                t = biblioteca.arquivo(e['id'], v).read_text()
                ET.fromstring(t)
                self.assertIn('<animate', t)
                self.assertNotRegex(t, r'NaN|undefined|<script|Infinity')
                self.assertNotIn('<animate', biblioteca.arquivo(e['id'], v + '-parado').read_text())
            self.assertIn('Ilustração simplificada', biblioteca.arquivo(e['id'], 'dentro').read_text())

    def test_caminho_nao_escapa(self):
        for i in ('../x', 'a/b', '', 'A', '..', 'ponte.svg'):
            self.assertIsNone(biblioteca.arquivo(i, 'certo'))
        self.assertIsNone(biblioteca.arquivo('ponte', '../../x'))


class Rascunho(Caso):
    def test_nao_chega_ao_paciente_em_canal_nenhum(self):
        e = self.rascunho()
        pid, _ = self.pessoa()
        self.assertEqual(biblioteca.situacao(self.db, biblioteca.achar(e['id'])), 'rascunho')  # o "aprovado" escrito no arquivo não vale
        self.assertNotIn(e['id'], [x['id'] for x in biblioteca.para_paciente(self.db)])
        for f in (lambda: conversa.do_fisio(self.db, pid, 'x', [e['id']]), lambda: painel.plano(self.db, pid, {'itens': [{'exercicio': e['id']}]}),
                  *(lambda c=c: canais.despachar(self.db, pid, c, 'x', 'x', [e['id']]) for c in canais.PRECISA)):
            with self.assertRaises(base.Erro) as x:
                f()
            self.assertEqual(x.exception.status, 409)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM envios').fetchone()[0], 0)

    def test_aprovar_e_mudar_derruba_a_aprovacao(self):
        e = self.rascunho()
        with self.assertRaises(base.Erro):
            biblioteca.decidir(self.db, e['id'], 'aprovado', '')
        self.assertEqual(biblioteca.decidir(self.db, e['id'], 'aprovado', 'Dra. Teste'), 'aprovado')
        self.assertTrue(biblioteca.entregavel(self.db, biblioteca.achar(e['id'])))
        a = biblioteca.pasta() / (e['id'] + '.json')
        a.write_text(a.read_text().replace('Exercício de teste', 'Outro nome'))
        self.assertFalse(biblioteca.entregavel(self.db, biblioteca.achar(e['id'])))

    def test_foto_nova_derruba_a_aprovacao(self):
        e = self.rascunho()
        biblioteca.decidir(self.db, e['id'], 'aprovado', 'Dra. Teste')
        (biblioteca.pasta() / 'fotos').mkdir()
        (biblioteca.pasta() / 'fotos' / (e['id'] + '.jpg')).write_bytes(b'x')
        self.assertFalse(biblioteca.entregavel(self.db, biblioteca.achar(e['id'])))

    def test_sem_fonte_nao_aprova(self):
        e = self.rascunho(fonte=False)
        with self.assertRaises(base.Erro) as x:
            biblioteca.decidir(self.db, e['id'], 'aprovado', 'Dra. Teste')
        self.assertEqual(x.exception.status, 409)

    def test_tirar_de_uso_vale_para_a_semente(self):
        biblioteca.decidir(self.db, 'ponte', 'recusado', 'Dra. Teste')
        self.assertNotIn('ponte', [e['id'] for e in biblioteca.para_paciente(self.db, 'lombar')])

    def test_json_ruim_nao_entra(self):
        bom = json.loads(json.dumps(next(x for x in biblioteca.SEMENTE if x['id'] == 'ponte')))
        self.assertEqual(biblioteca.conferir(bom), [])
        for k, v in {'id': '../x', 'regiao': 'figado', 'passos': [], 'poses': [{'q': [1, 'a']}], 'vista': 'livre', 'erro': None, 'dentro': {'tipo': 'cura'}, 'foco': 'constructor'}.items():
            self.assertTrue(biblioteca.conferir({**bom, k: v}), k)


class Gerador(Caso):
    def falso(self, resposta, nome='claude'):
        d = Path(self._t.name) / 'bin'
        d.mkdir(exist_ok=True)
        (d / 'r.txt').write_text(resposta)
        a = d / nome
        a.write_text(f'#!/bin/sh\ncat > {d}/pedido.txt\necho "chave=$ANTHROPIC_API_KEY$OPENAI_API_KEY" > {d}/amb.txt\npwd >> {d}/amb.txt\ncat {d}/r.txt\n')
        a.chmod(a.stat().st_mode | stat.S_IEXEC)
        self.ligar(PATH=str(d) + ':' + os.environ['PATH'], ANTHROPIC_API_KEY='nao-usar', OPENAI_API_KEY='nao-usar')
        return d

    def test_vira_rascunho_sem_usar_chave(self):
        caminho = os.environ['PATH']
        self.addCleanup(os.environ.__setitem__, 'PATH', caminho)
        e = json.loads(json.dumps(next(x for x in biblioteca.SEMENTE if x['id'] == 'ponte')))
        e.update(id='ponte-curta', status='aprovado', regiao='joelho')
        for nome in ('claude', 'codex'):
            e['id'] = 'ponte-' + nome
            d = self.falso('Aqui está:\n```json\n' + json.dumps(e) + '\n```', nome)
            r = gerar.gerar('ponte mais curta', 'lombar', nome)
            self.assertEqual((r['status'], r['regiao']), ('rascunho', 'lombar'))
            amb = (d / 'amb.txt').read_text()
            self.assertIn('chave=\n', amb)
            self.assertNotIn(str(RAIZ), amb)
            self.assertIsNotNone(biblioteca.arquivo(r['id'], 'dentro'))
            self.assertFalse(biblioteca.entregavel(self.db, biblioteca.achar(r['id'])))
        self.falso('não consegui')
        with self.assertRaises(base.Erro):
            gerar.gerar('x', 'lombar')
