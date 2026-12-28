"""A conversa: dor -> triagem de sinais de alerta -> nota da dor -> exercícios -> como foi. Tudo fica gravado."""
import os

from . import base, biblioteca, pessoas, regras

LIMITE_DOR = int(os.environ.get('CLINICA_LIMITE_DOR', '8'))
SUBIDA_DOR = int(os.environ.get('CLINICA_SUBIDA_DOR', '3'))
T = regras.R['textos']
AVISO = ('Oi! Aqui você conta onde dói e recebe exemplos de movimentos com fonte de saúde. ' + T['aviso'] +
         ' Para continuar, preciso guardar a nossa conversa, que é dado de saúde, para o fisioterapeuta acompanhar. Se concorda, responda ACEITO.')


def gravar(db, pid, canal, autor, texto, exercicios=()):
    q = base.agora()
    db.execute('INSERT INTO mensagens(pessoa_id,quando,canal,autor,texto,exercicios) VALUES (?,?,?,?,?,?)', (pid, q, canal, autor, texto, ','.join(exercicios)))
    if autor == 'pessoa':
        db.execute('UPDATE pessoas SET ultima_em=? WHERE id=?', (q, pid))


def muda(db, pid, **campos):
    db.execute(f"UPDATE pessoas SET {','.join(k + '=?' for k in campos)} WHERE id=?", (*campos.values(), pid))


def para_fila(db, pid, motivo):
    if not db.execute('SELECT 1 FROM fila WHERE pessoa_id=? AND motivo=? AND atendido_em IS NULL', (pid, motivo)).fetchone():
        db.execute('INSERT INTO fila(pessoa_id,quando,motivo) VALUES (?,?,?)', (pid, base.agora(), motivo))


def alertar(db, pid, nivel, texto):
    """Sinal de alerta: grava, põe na fila e para os exercícios até o fisioterapeuta liberar."""
    db.execute('INSERT INTO alertas(pessoa_id,quando,nivel,texto) VALUES (?,?,?,?)', (pid, base.agora(), nivel, texto[:400]))
    muda(db, pid, situacao='pausada', etapa='pausa')
    para_fila(db, pid, 'sinal de alerta')


def pergunta_triagem(regiao):
    itens = '\n'.join(f'{i}. {t}' for i, (t, _) in enumerate(regras.perguntas(regiao), 1))
    return f"Entendi: {regras.REGIOES[regiao]['nome'].lower()}. Antes de qualquer movimento, me diga se você tem algum destes sinais:\n{itens}\n\nResponda NÃO se não tem nenhum, ou SIM (ou o número) se tem algum."


def escolher(db, pid, regiao, quantos=2):
    """O plano do fisioterapeuta vem primeiro; sem plano, os da região que ainda não foram enviados."""
    plano = {r['exercicio']: r['dose'] for r in db.execute('SELECT * FROM plano WHERE pessoa_id=?', (pid,))}
    if plano:
        return [e for e in biblioteca.para_paciente(db) if e['id'] in plano]
    vistos = {r['exercicio'] for r in db.execute('SELECT exercicio FROM envios WHERE pessoa_id=?', (pid,))}
    l = biblioteca.para_paciente(db, regiao)
    return sorted(l, key=lambda e: e['id'] in vistos)[:quantos]


def enviar(db, pid, exercicios, por):
    q = base.agora()
    for e in exercicios:
        if not biblioteca.entregavel(db, e):
            raise base.Erro(409, f"{e['nome']} ainda não foi aprovado e não pode ir para o paciente.")
        db.execute('INSERT INTO envios(pessoa_id,exercicio,quando,por) VALUES (?,?,?,?)', (pid, e['id'], q, por))
    return [e['id'] for e in exercicios]


def registrar_dor(db, p, dor, fez):
    """Grava a nota e diz se ela pede pausa: (motivo ou None, nota anterior)."""
    antes = db.execute('SELECT dor FROM registros WHERE pessoa_id=? AND dor IS NOT NULL ORDER BY id DESC LIMIT 1', (p['id'],)).fetchone()
    db.execute('INSERT INTO registros(pessoa_id,quando,dor,fez,regiao) VALUES (?,?,?,?,?)', (p['id'], base.agora(), dor, None if fez is None else int(fez), p['regiao']))
    ant = antes['dor'] if antes else None
    if dor is not None and dor >= LIMITE_DOR:
        return f'dor {dor} de 10', ant
    if dor is not None and ant is not None and dor - ant >= SUBIDA_DOR:
        return f'dor subiu de {ant} para {dor}', ant
    return None, ant


def _exercicios(db, p, regiao, abertura):
    lista = escolher(db, p['id'], regiao)
    if not lista:
        para_fila(db, p['id'], 'sem exercício aprovado para esta região')
        return 'Ainda não tenho exemplo aprovado para essa região. Passei para o fisioterapeuta, que responde por aqui.', []
    if regiao not in p['triagem_ok'].split(','):
        muda(db, p['id'], etapa='triagem')
        return pergunta_triagem(regiao), []
    ids = enviar(db, p['id'], lista, 'sistema')
    muda(db, p['id'], etapa='acompanha')
    nomes = ' e '.join(e['nome'] for e in lista)
    return (f"{abertura} Separei: {nomes}. Veja o jeito certo, o erro comum e o que acontece por dentro. {T['aviso']}\n\n"
            'Depois de fazer, volte aqui e me conte: conseguiu? E a dor, de 0 a 10?'), ids


def responder(db, pid, canal, texto):
    """Uma mensagem entra, a resposta sai. Devolve [{texto, exercicios}] e grava os dois lados."""
    texto = (texto or '').strip()[:2000]
    if not texto:
        raise base.Erro(400, 'Escreva uma mensagem.')
    p = pessoas.por_id(db, pid)
    if not p['consentiu_em']:
        return _sem_aceite(db, p, canal, texto)
    gravar(db, pid, canal, 'pessoa', texto)
    r, ids = _decidir(db, p, texto)
    gravar(db, pid, canal, 'sistema', r, ids)
    return [{'texto': r, 'exercicios': ids}]


def _sem_aceite(db, p, canal, texto):
    """Quem chega por e-mail, Telegram ou WhatsApp ainda não aceitou: nada do que escreveu é guardado. Urgência é respondida mesmo assim."""
    n = regras.entender(texto)['nivel']
    if n in ('vida', 'urgente'):
        return [{'texto': T[n] + '\n\nSe quiser que o fisioterapeuta acompanhe por aqui, responda ACEITO.', 'exercicios': []}]
    if regras.limpa(texto).split()[:1] == ['aceito']:
        muda(db, p['id'], consentiu_em=base.agora())
        r = 'Combinado. Me conte com as suas palavras: onde dói?'
        gravar(db, p['id'], canal, 'pessoa', 'ACEITO')
        gravar(db, p['id'], canal, 'sistema', r)
        return [{'texto': r, 'exercicios': []}]
    return [{'texto': AVISO, 'exercicios': []}]


def _decidir(db, p, texto):
    pid, lido, limpo = p['id'], regras.entender(texto), ' ' + regras.limpa(texto) + ' '
    if lido['nivel']:
        alertar(db, pid, lido['nivel'], texto)
        fim = '' if lido['nivel'] == 'vida' else ' O fisioterapeuta já vê este aviso no painel, mas não espere por ele se piorar.'
        return T[lido['nivel']] + fim, []
    if any(f' {w} ' in limpo for w in ('apagar meus dados', 'apague meus dados', 'excluir meus dados', 'apaga meus dados')):
        para_fila(db, pid, 'pediu para apagar os dados')
        return 'Recebi o seu pedido para apagar os dados. O fisioterapeuta faz isso pelo painel.', []
    if any(w in limpo for w in (' fisioterapeuta ', ' atendente ', ' falar com alguem ', ' falar com uma pessoa ', ' quero falar com ')):
        para_fila(db, pid, 'pediu para falar com o fisioterapeuta')
        return 'Pronto, avisei o fisioterapeuta no painel. A resposta dele chega por aqui.', []
    if p['situacao'] == 'pausada':
        para_fila(db, pid, 'escreveu com os exercícios em pausa')
        return 'Os exercícios estão em pausa até o fisioterapeuta liberar. Guardei a sua mensagem para ele. Se piorar ou aparecer algo novo, procure atendimento; em urgência, ligue 192.', []

    etapa, regiao = p['etapa'], p['regiao']
    if etapa == 'triagem':
        return _triagem(db, p, texto, lido, limpo)
    if etapa == 'nota':
        dor = regras.nota_dor(texto, True)
        if dor is None:
            return 'Me diga só um número: de 0 (sem dor) a 10 (a pior dor), quanto dói agora?', []
        motivo, _ = registrar_dor(db, p, dor, None)
        if motivo:
            return _pausa_por_dor(db, pid, motivo)
        return _exercicios(db, p, regiao, f'Anotei: dor {dor} de 10.')
    if etapa == 'escolha' and not lido['regioes'] and limpo.split() and limpo.split()[0].isdigit():
        ops = (regiao or '').split(',')
        i = int(limpo.split()[0]) - 1
        if 0 <= i < len(ops):
            lido['regioes'] = [ops[i]]
    if etapa == 'acompanha':
        r = _acompanhar(db, p, texto, lido, limpo)
        if r:
            return r
    return _comecar(db, p, lido['regioes'])


def _pausa_por_dor(db, pid, motivo):
    alertar(db, pid, 'avaliar', motivo)
    return (f'Anotei: {motivo}. Com a dor assim, o melhor é não fazer os movimentos agora. Avisei o fisioterapeuta no painel. '
            'Se for a pior dor que já sentiu ou se aparecer algo novo, procure atendimento hoje; em urgência, ligue 192.'), []


def _comecar(db, p, rs):
    pid = p['id']
    if len(rs) == 1:
        muda(db, pid, regiao=rs[0], etapa='triagem', tentativas=0)
        return pergunta_triagem(rs[0]), []
    if len(rs) > 1:
        muda(db, pid, regiao=','.join(rs), etapa='escolha')
        return 'Onde dói mais? Responda com o número:\n' + '\n'.join(f"{i}. {regras.REGIOES[r]['nome']}" for i, r in enumerate(rs, 1)), []
    if p['tentativas'] >= 1:
        muda(db, pid, tentativas=0)
        para_fila(db, pid, 'o sistema não entendeu onde dói')
        return 'Não consegui entender o lugar da dor. Passei a sua mensagem para o fisioterapeuta, que responde por aqui.', []
    muda(db, pid, tentativas=p['tentativas'] + 1, etapa='dor')
    return 'Me diga em que parte do corpo dói. Tenho exemplos para pescoço, ombro, costas, lombar, quadril, joelho, tornozelo e punho.', []


def _triagem(db, p, texto, lido, limpo):
    pid, regiao = p['id'], p['regiao']
    itens, w = regras.perguntas(regiao), limpo.split()
    if w and all(x.isdigit() or x in ('e', 'o', 'a', 'numero', 'item', 'sim') for x in w) and any(x.isdigit() for x in w):
        marcados = [itens[int(x) - 1] for x in w if x.isdigit() and 1 <= int(x) <= len(itens)]
        if not marcados:
            return f'Os números vão de 1 a {len(itens)}. Responda NÃO se não tem nenhum desses sinais.', []
        n = 'urgente' if any(m[1] == 'urgente' for m in marcados) else 'avaliar'
        alertar(db, pid, n, 'Na triagem, marcou: ' + '; '.join(m[0] for m in marcados))
        return T[n], []
    r = regras.sim_ou_nao(texto)
    if r is True:
        # não disse qual: a lista tem item urgente, então a orientação é a mais segura
        alertar(db, pid, 'urgente', f"Na triagem de {regras.REGIOES[regiao]['nome'].lower()}, disse que tem algum dos sinais: {texto}")
        return ('Obrigado por dizer. ' + T['avaliar'] + ' Se for dor no peito, falta de ar, dormência na região genital ou mudança para urinar ou evacuar, ligue 192 agora.'), []
    if r is None:
        if lido['regioes'] and regiao not in lido['regioes']:
            return _comecar(db, p, lido['regioes'])
        return 'Preciso de uma resposta clara antes de mostrar qualquer movimento. Você tem algum dos sinais da lista? Responda SIM ou NÃO.', []
    ok = set(filter(None, p['triagem_ok'].split(','))) | {regiao}
    muda(db, pid, etapa='nota', triagem_ok=','.join(sorted(ok)))
    return 'Que bom. De 0 (sem dor) a 10 (a pior dor), quanto dói agora?', []


def _acompanhar(db, p, texto, lido, limpo):
    pid = p['id']
    dor, fez = regras.nota_dor(texto, True), regras.fez(texto)
    novas = [r for r in lido['regioes'] if r != p['regiao']]
    if novas and p['regiao'] not in lido['regioes'] and dor is None:
        return _comecar(db, p, novas)
    if dor is not None:
        motivo, antes = registrar_dor(db, p, dor, fez)
        if motivo:
            return _pausa_por_dor(db, pid, motivo)
        comp = '' if antes is None else (f' Da outra vez era {antes}.' if antes != dor else ' Igual à última vez.')
        feito = {True: ' Anotei que você fez os movimentos.', False: ' Anotei que não deu para fazer. Tudo bem, tente quando puder.', None: ''}[fez]
        return f'Anotei: dor {dor} de 10.{comp}{feito} O fisioterapeuta acompanha pelo painel. Quando quiser, volte e conte de novo, ou peça "outro exercício".', []
    if fez is not None:
        db.execute('INSERT INTO registros(pessoa_id,quando,dor,fez,regiao) VALUES (?,?,?,?,?)', (pid, base.agora(), None, int(fez), p['regiao']))
        return ('Boa! ' if fez else 'Tudo bem, anotei. ') + 'E a dor agora, de 0 a 10?', []
    if any(w in limpo for w in (' dor ', ' nota ')) and any(c.isdigit() for c in limpo):
        return 'Não quero anotar errado. Me diga um número só: de 0 a 10, quanto dói agora?', []
    if any(w in limpo for w in (' piorou ', ' pior ', ' doendo mais ', ' doi mais ', ' aumentou ')):
        para_fila(db, pid, 'disse que piorou')
        return 'Então pare os movimentos por enquanto. Avisei o fisioterapeuta no painel. De 0 a 10, quanto dói agora?', []
    if any(w in limpo for w in (' outro ', ' outros ', ' mais exercicio', ' de novo ', ' exercicio', ' movimento', ' alongamento')):
        return _exercicios(db, p, p['regiao'], 'Aqui vai.')
    if lido['regioes']:
        return 'Anotei. Me diga um número: de 0 a 10, quanto dói agora?', []
    if any(w in limpo for w in (' obrigad', ' valeu ', ' ok ', ' certo ', ' beleza ')):
        return 'Por nada. Volte quando fizer os movimentos e me conte a dor de 0 a 10.', []
    para_fila(db, pid, 'mensagem para o fisioterapeuta ler')
    return 'Guardei a sua mensagem e passei para o fisioterapeuta. A resposta dele chega por aqui.', []


def do_fisio(db, pid, texto, ids, doses=None):
    """Mensagem ou exercícios enviados pelo fisioterapeuta. Exercício só vai com a ficha liberada."""
    p = pessoas.por_id(db, pid)
    texto = (texto or '').strip()[:4000]
    lista = [biblioteca.achar(i) for i in ids]
    if None in lista:
        raise base.Erro(404, 'Exercício não encontrado.')
    if not texto and not lista:
        raise base.Erro(400, 'Escreva uma mensagem ou escolha um exercício.')
    if lista and p['situacao'] == 'pausada':
        raise base.Erro(409, 'Os exercícios desta pessoa estão em pausa por alerta. Resolva o alerta e libere antes.')
    if not p['consentiu_em']:
        raise base.Erro(409, 'Esta pessoa ainda não aceitou o aviso de dados de saúde.')
    enviar(db, pid, lista, 'fisioterapeuta')
    texto = texto or 'Separei estes exercícios para você.'
    gravar(db, pid, 'painel', 'fisio', texto, [e['id'] for e in lista])
    if lista:
        muda(db, pid, etapa='acompanha', regiao=p['regiao'] if p['regiao'] in regras.REGIOES else lista[0]['regiao'])
    db.execute('UPDATE fila SET atendido_em=? WHERE pessoa_id=? AND atendido_em IS NULL AND motivo<>?', (base.agora(), pid, 'pediu para apagar os dados'))
    return {'texto': texto, 'exercicios': [e['id'] for e in lista]}
