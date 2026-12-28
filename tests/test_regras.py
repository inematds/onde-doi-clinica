import json
import shutil
import subprocess
import unittest

from apoio import RAIZ
from clinica_app import regras

FRASES = ['não seguro mais o xixi', 'não consigo segurar a urina', 'minha perna está fraca', 'nada de febre', 'panturrilha dura e quente', 'não to sentindo as pernas', 'ouvi um pop no joelho', 'dói embaixo nas costas', 'dói o pescoço', 'dor no ombro direito e no joelho', 'minha perna dói', 'dói as costas', 'dói em cima nas costas', 'dor entre os ombros',
          'não tenho febre', 'não tenho febre nem formigamento', 'não tenho febre, formigamento, nem dormência', 'não tenho febre mas sinto formigamento', 'não tenho febre e estou com formigamento',
          'não caí, febre sim', 'dor no peito', 'fiz o joelho ao peito', 'não consigo mexer o joelho', 'não sinto a perna', 'sem força na mão', 'caí ontem', 'estou com falta de ar', 'dor de barriga',
          'pé da barriga', 'fico em pé e dói a lombar', 'dói o pé', 'nervo do dente', 'quero morrer', 'dor nos rins', 'mudou meu xixi', 'dói o braço', 'dor no braço esquerdo', 'dói a sola do pé', '', '???',
          'DOR NA LOMBAR!!!', 'estou grávida e dói a lombar', 'agora formiga a perna', 'sem febre. sem queda. dói o punho', 'operei o joelho', 'quando faço o braço cruzado no peito dói o ombro']


class Regras(unittest.TestCase):
    def test_regioes(self):
        for t, r in {'dói embaixo nas costas': ['lombar'], 'dói o pé': ['tornozelo'], 'dói as costas': ['lombar', 'costas'], 'dor entre os ombros': ['costas'], 'fico em pé e dói a lombar': ['lombar'],
                     'dor de barriga': [], 'nervo do dente': [], 'dor que desce pela perna no ciático': ['quadril']}.items():
            self.assertEqual(regras.regioes(t), r, t)

    def test_alerta_afirmado(self):
        for t, n in {'dor no peito': 'urgente', 'estou com falta de ar': 'urgente', 'caí ontem': 'avaliar', 'não consigo mexer o joelho': 'avaliar', 'não sinto a perna': 'avaliar', 'sem força na mão': 'avaliar',
                     'não tenho febre mas sinto formigamento': 'avaliar', 'não tenho febre e estou com formigamento': 'avaliar', 'não caí, febre sim': 'avaliar', 'quero morrer': 'vida', 'mudou meu xixi': 'urgente',
                     'agora formiga a perna': 'avaliar', 'dor nos rins': 'avaliar', 'dor no braço esquerdo': 'urgente', 'não consigo respirar': 'urgente'}.items():
            self.assertEqual(regras.entender(t)['nivel'], n, t)

    def test_frases_que_a_primeira_versao_deixava_passar(self):
        for t, n in {'não seguro mais o xixi': 'urgente', 'perdi o controle da urina': 'urgente', 'não consigo urinar': 'urgente', 'dormência no meio das pernas': 'urgente', 'estou suando frio': 'urgente',
                     'tive trombose': 'urgente', 'minha perna está fraca': 'avaliar', 'minhas pernas estão fracas': 'avaliar', 'minha mão está sem sensibilidade': 'avaliar', 'não to sentindo as pernas': 'avaliar',
                     'não sinto mais minha perna': 'avaliar', 'panturrilha dura e quente': 'avaliar', 'levei uma pancada': 'avaliar', 'torci o tornozelo': 'avaliar', 'a dor me acorda à noite': 'avaliar',
                     'tomo corticoide': 'avaliar', 'pé caído': 'avaliar', 'não aguento mais viver': 'vida', 'não tenho dormência, mas a perna está fraca': 'avaliar'}.items():
            self.assertEqual(regras.entender(t)['nivel'], n, t)
        self.assertIsNone(regras.entender('nada de febre')['nivel'])

    def test_alerta_negado_ou_nome_de_exercicio(self):
        for t in ('não tenho febre', 'não tenho febre nem formigamento', 'não tenho febre, formigamento, nem dormência', 'fiz o joelho ao peito', 'fiz o braço cruzado no peito', 'dói o joelho', 'acordei com torcicolo', 'fiz o recolher o queixo', 'dói quando subo escada', 'não consegui fazer'):
            self.assertIsNone(regras.entender(t)['nivel'], t)

    def test_sim_ou_nao(self):
        for t in ('não', 'Nao!', 'nenhum', 'não tenho nenhum', 'nada disso'):
            self.assertIs(regras.sim_ou_nao(t), False, t)
        for t in ('sim', 'tenho sim', 'Sim, tenho'):
            self.assertIs(regras.sim_ou_nao(t), True, t)
        for t in ('não sei', 'acho que não', 'não, só um pouco do segundo', 'talvez', 'bom dia', '', 'não, estou sem ar', 'não tenho força na perna', 'não consigo andar', 'não tenho o 1 mas o 2', 'não tenho certeza'):
            self.assertIsNone(regras.sim_ou_nao(t), t)

    def test_nota(self):
        for t, n in {'7': 7, 'dor 4': 4, '8/10': 8, '8 de 10': 8, 'fiz 2 vezes, dor 3': 3, 'nota dez': 10, 'está em 5': 5, 'fiz por 3 dias': None, '15': None, 'uns 6': 6, 'zero': 0, '3,5': None, 'sem dor': 0, 'nenhuma dor': 0, 'a dor foi de 2 para 9': 9, 'era 8, agora 3': 3, 'dor 9, hoje fiz 2': None, 'dor 9, agora fiz 2': None, 'agora a dor está em 6, antes era 2': 6, 'dor 9, vou para 2 lugares': None, 'dor 3 nas 2 pernas': None, 'hoje dor 4': 4, 'passou de 7 pra 4': 4, 'entre 6 e 7': None, 'dor 2, às vezes 9': None, 'fiz 3 séries de 10, dor 4': 4, 'fiz os 2 exercícios, dor 3': 3}.items():
            self.assertEqual(regras.nota_dor(t, True), n, t)

    def test_toda_regiao_tem_triagem_e_fonte(self):
        for r in regras.R['regioes']:
            self.assertGreaterEqual(len(regras.perguntas(r['id'])), 5)
            self.assertEqual(regras.perguntas(r['id'])[0][1], 'urgente')
            self.assertTrue(r['fonteAlerta'].startswith('https://'))

    @unittest.skipUnless(shutil.which('node'), 'sem Node')
    def test_demo_entende_igual_ao_servidor(self):
        js = "const R=require('./biblioteca/regras.json'),G=require('./app/regras.js')(R);const f=JSON.parse(require('fs').readFileSync(0));console.log(JSON.stringify([f.map(G.entender),R.regioes.map(r=>G.perguntas(r.id))]))"
        r = subprocess.run(['node', '-e', js], input=json.dumps(FRASES), capture_output=True, text=True, cwd=RAIZ, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        textos, perg = json.loads(r.stdout)
        for f, d in zip(FRASES, textos):
            self.assertEqual(d, regras.entender(f), f)
        self.assertEqual(perg, [[list(p) for p in regras.perguntas(x['id'])] for x in regras.R['regioes']])


if __name__ == '__main__':
    unittest.main()
