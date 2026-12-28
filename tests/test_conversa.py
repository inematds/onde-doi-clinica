import unittest

from apoio import Caso
from clinica_app import base, biblioteca, conversa, exemplo, painel, pessoas, regras


class Conversa(Caso):
    def test_caminho_feliz_em_toda_regiao(self):
        for i, r in enumerate(regras.R['regioes']):
            pid, _ = self.pessoa(f'p{i}@exemplo.invalid')
            t = self.fala(pid, 'dói ' + r['busca'][0])
            self.assertIn('sinais', t['texto'])
            self.assertEqual(t['exercicios'], [])
            self.assertEqual(self.fala(pid, 'não')['exercicios'], [])
            t = self.fala(pid, '4')
            self.assertEqual(len(t['exercicios']), 2)
            self.assertTrue(all(biblioteca.achar(e)['regiao'] == r['id'] for e in t['exercicios']))

    def test_alerta_para_tudo_ate_o_fisio_liberar(self):
        pid, _ = self.pessoa()
        r = self.fala(pid, 'dói a lombar', 'sim')
        self.assertEqual(r['exercicios'], [])
        for t in ('dói o joelho', 'não', '3', 'me manda exercício'):
            self.assertEqual(self.fala(pid, t)['exercicios'], [], t)
        with self.assertRaises(base.Erro):
            conversa.do_fisio(self.db, pid, '', ['ponte'])
        with self.assertRaises(base.Erro):
            painel.liberar(self.db, pid)
        a = painel.resumo(self.db)['alertas'][0]
        with self.assertRaises(base.Erro):
            painel.resolver(self.db, a['id'], {'conduta': ' '})
        painel.resolver(self.db, a['id'], {'conduta': 'Avaliada na clínica', 'liberar': True})
        self.assertIn('sinais', self.fala(pid, 'dói a lombar')['texto'])  # a triagem é refeita

    def test_alerta_no_texto_em_qualquer_etapa(self):
        for i, antes in enumerate(([], ['dói o joelho'], ['dói o joelho', 'não'], ['dói o joelho', 'não', '3'])):
            pid, _ = self.pessoa(f'a{i}@exemplo.invalid')
            for t in antes:
                self.fala(pid, t)
            r = self.fala(pid, 'agora sinto dor no peito')
            self.assertIn('192', r['texto'])
            self.assertEqual(r['exercicios'], [])
            self.assertEqual(pessoas.por_id(self.db, pid)['situacao'], 'pausada')

    def test_triagem_por_numero_e_duvida(self):
        pid, _ = self.pessoa()
        self.assertIn('SIM ou NÃO', self.fala(pid, 'dói a lombar', 'acho que não')['texto'])
        self.assertIn('192', self.fala(pid, '4')['texto'])
        self.assertEqual(self.db.execute('SELECT nivel FROM alertas').fetchone()[0], 'urgente')

    def test_dor_alta_ou_subindo_pausa(self):
        pid, _ = self.pessoa()
        self.assertEqual(self.fala(pid, 'dói o ombro', 'não', '9')['exercicios'], [])
        self.assertEqual(pessoas.por_id(self.db, pid)['situacao'], 'pausada')
        pid, _ = self.pessoa('b@exemplo.invalid')
        self.fala(pid, 'dói o ombro', 'não', '3', 'fiz, dor 6')
        self.assertIn('subiu de 3 para 6', self.db.execute('SELECT texto FROM alertas WHERE pessoa_id=?', (pid,)).fetchone()[0])

    def test_volta_e_conta(self):
        pid, _ = self.pessoa()
        self.fala(pid, 'dói o joelho', 'não', '5', 'fiz os 2 exercícios, dor 3', 'não consegui fazer, dor 4')
        self.assertEqual([(r['dor'], r['fez']) for r in self.db.execute('SELECT * FROM registros')], [(5, None), (3, 1), (4, 0)])
        self.assertIn('fisioterapeuta', self.fala(pid, 'posso fazer de noite?')['texto'])
        self.assertEqual(len(painel.resumo(self.db)['fila']), 1)

    def test_nao_com_algo_a_mais_nao_libera(self):
        for i, t in enumerate(('não, estou sem ar', 'não, só dói quando piso e não tenho firmeza')):
            pid, _ = self.pessoa(f'n{i}@exemplo.invalid')
            self.fala(pid, 'dói o joelho', t)
            self.assertEqual(self.fala(pid, '5')['exercicios'], [], t)

    def test_nota_que_subiu_na_mesma_frase(self):
        pid, _ = self.pessoa()
        self.fala(pid, 'dói o joelho', 'não', '3', 'a dor foi de 2 para 9')
        self.assertEqual(pessoas.por_id(self.db, pid)['situacao'], 'pausada')
        pid, _ = self.pessoa('c@exemplo.invalid')
        self.assertIn('um número só', self.fala(pid, 'dói o joelho', 'não', '3', 'dor 2, às vezes 9')['texto'])

    def test_piorou_pausa_de_verdade(self):
        for i, t in enumerate(('piorou depois do exercício', 'fiz e está doendo mais', 'piorou, dor 5', 'não fiz, piorou')):
            pid, _ = self.pessoa(f'q{i}@exemplo.invalid')
            r = self.fala(pid, 'dói o joelho', 'não', '3', t)
            self.assertIn('não fazer os movimentos', r['texto'], t)
            for depois in ('outro exercício', 'me manda de novo', 'dói o joelho'):
                self.assertEqual(self.fala(pid, depois)['exercicios'], [], t)
        pid, _ = self.pessoa('z@exemplo.invalid')
        self.fala(pid, 'dói o joelho', 'não', '3', 'não piorou, dor 3')
        self.assertEqual(pessoas.por_id(self.db, pid)['situacao'], 'ativa')

    def test_plano_do_fisio_vence(self):
        pid, _ = self.pessoa()
        painel.plano(self.db, pid, {'itens': [{'exercicio': 'pendulo', 'dose': '1 vez ao dia'}]})
        self.assertEqual(self.fala(pid, 'dói a lombar', 'não', '3')['exercicios'], ['pendulo'])

    def test_nao_entendeu_vai_para_a_fila(self):
        pid, _ = self.pessoa()
        self.fala(pid, 'bom dia', 'dor de barriga')
        self.assertEqual(painel.resumo(self.db)['fila'][0]['motivo'], 'o sistema não entendeu onde dói')

    def test_exemplo_ficticio(self):
        exemplo.preencher(self.db)
        r = painel.resumo(self.db)
        self.assertEqual(len(r['pessoas']), 5)
        self.assertTrue(r['alertas'] and r['fila'])


class QuemE(Caso):
    def test_contato(self):
        self.assertEqual(base.ler_contato(' ANA@Exemplo.com '), ('email', 'ana@exemplo.com'))
        for t in ('11 91234-5678', '+55 (11) 91234-5678', '5511912345678'):
            self.assertEqual(base.ler_contato(t), ('telefone', '5511912345678'))
        for t in ('', 'ana', 'ana@', '123', 'a@b', 'x"y@z.com'):
            with self.assertRaises(base.Erro):
                base.ler_contato(t)

    def test_sem_aceite_nao_cadastra(self):
        for a in (False, None, 'sim', 1):
            with self.assertRaises(base.Erro):
                pessoas.cadastrar(self.db, 'a@b.com', '', a)

    def test_mesmo_contato_nao_abre_historico(self):
        a, r1 = self.pessoa('x@exemplo.invalid')
        self.fala(a, 'dói o joelho')
        b, r2 = self.pessoa('x@exemplo.invalid')
        self.assertNotEqual(a, b)
        self.assertEqual(set(r1), set(r2))  # a resposta não conta que o contato já existia
        self.assertEqual(painel.ficha(self.db, b)['mensagens'], [])
        self.assertEqual(painel.ficha(self.db, b)['mesmo_contato'], [a])

    def test_codigo_abre_e_juntar_derruba_acessos(self):
        a, r1 = self.pessoa('x@exemplo.invalid')
        b, r2 = self.pessoa('x@exemplo.invalid')
        self.assertEqual(pessoas.da_sessao(self.db, pessoas.voltar(self.db, r1['codigo'].lower())['token'])['id'], a)
        novo = pessoas.juntar(self.db, a, b)
        for f in (lambda: pessoas.da_sessao(self.db, r1['token']), lambda: pessoas.da_sessao(self.db, r2['token']), lambda: pessoas.voltar(self.db, r1['codigo']), lambda: pessoas.voltar(self.db, r2['codigo'])):
            with self.assertRaises(base.Erro):
                f()
        self.assertEqual(pessoas.da_sessao(self.db, pessoas.voltar(self.db, novo['codigo'])['token'])['id'], a)
        c, _ = self.pessoa('outro@exemplo.invalid')
        with self.assertRaises(base.Erro):
            pessoas.juntar(self.db, a, c)

    def test_apagar_leva_tudo(self):
        a, _ = self.pessoa()
        self.fala(a, 'dói o joelho', 'não', '3', 'dor no peito')
        painel.anotar(self.db, a, {'texto': 'x'})
        pessoas.apagar(self.db, a)
        for t in ('mensagens', 'envios', 'registros', 'alertas', 'fila', 'notas', 'sessoes', 'pessoas'):
            self.assertEqual(self.db.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0], 0, t)


if __name__ == '__main__':
    unittest.main()
