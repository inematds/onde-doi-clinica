"""Entende o que a pessoa escreveu. As listas ficam em biblioteca/regras.json, a mesma que a demo usa (app/regras.js)."""
import json
import re
import unicodedata
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
R = json.loads((RAIZ / 'biblioteca/regras.json').read_text(encoding='utf-8'))
REGIOES = {r['id']: r for r in R['regioes']}
ORDEM = {'avaliar': 1, 'urgente': 2, 'vida': 3}
NUMEROS = {'zero': 0, 'um': 1, 'dois': 2, 'tres': 3, 'quatro': 4, 'cinco': 5, 'seis': 6, 'sete': 7, 'oito': 8, 'nove': 9, 'dez': 10}


def sem_acento(t):
    t = unicodedata.normalize('NFD', (t or '').lower())
    return re.sub(r'[\u0300-\u036f]', '', t)


def limpa(t):
    return re.sub(r'[^a-z0-9]+', ' ', sem_acento(t)).strip()


def _sem_ignorados(t):
    t = ' ' + t + ' '
    for f in R['ignorar']:
        t = t.replace(' ' + f + ' ', ' ')
    return t


def _pedacos(texto):
    t = re.sub(r'[,.;:!?\n\r()]+', '|', sem_acento(texto))
    t = re.sub(r'\b(mas|porem|e|so que|agora)\b', '|', t)
    return [p for p in (_sem_ignorados(limpa(x)) for x in t.split('|')) if p.strip()]


def alertas(texto):
    """[(palavra, nível)] dos sinais de alerta afirmados. "Não tenho febre" não conta; "não consigo mexer" conta."""
    achados, negou = [], False
    for p in _pedacos(texto):
        palavras = p.split()
        herda = negou and len(palavras) <= 2 and not any(w in R['firmes'] for w in palavras)
        for a in R['palavras']:
            i = p.find(' ' + a['t'] + (' ' if a.get('inteiro') else ''))
            if i < 0:
                continue
            if not a.get('firme'):
                antes = p[:i].split()[-4:]
                if herda or any(w in R['negadores'] for w in antes):
                    continue
            achados.append((a['t'], a['nivel']))
        negou = (len(palavras) > 1 and any(w in R['negadores'] for w in palavras)) or herda
    return achados


def nivel(achados):
    return max((n for _, n in achados), key=ORDEM.get, default=None)


def regioes(texto):
    t = _sem_ignorados(limpa(texto))
    t = re.sub(r' nervo do dente ', ' dente ', t)
    tem = lambda w: ' ' + limpa(w) + ' ' in t
    achou = [r['id'] for r in R['regioes'] if any(tem(b) for b in r['busca'])]
    if tem('entre os ombros'):
        achou = [r for r in achou if r != 'ombro']
    if any(tem(w) for w in ('costas', 'costa', 'coluna', 'espinhaco')) and not {'lombar', 'costas'} & set(achou):
        if re.search(r' (embaixo|baixo|final) ', t):
            achou.append('lombar')
        elif re.search(r' (cima|alto|alta) ', t):
            achou.append('costas')
        else:
            achou += ['lombar', 'costas']
    if not achou and any(tem(w) for w in ('perna', 'pernas', 'coxa')):
        achou = ['quadril', 'joelho', 'tornozelo']
    if not achou and any(tem(w) for w in ('braco', 'cotovelo')):
        achou = ['ombro', 'punho']
    return achou


def entender(texto):
    a = alertas(texto)
    return {'regioes': regioes(texto), 'alertas': [x for x, _ in a], 'nivel': nivel(a)}


def perguntas(regiao):
    """Lista da triagem: [(texto, nível)]. Primeiro os sinais gerais, depois os da região."""
    r = REGIOES[regiao]
    return ([(t, 'urgente' if i in R['alertaGeralUrgente'] else 'avaliar') for i, t in enumerate(R['alertaGeral'])]
            + [(t, 'urgente' if i in r['urgente'] else 'avaliar') for i, t in enumerate(r['alerta'])])


NAO = set('nao n nenhum nenhuma nada negativo tenho desses destes deles disso dessas destas sinto sinal sinais nem um dos da lista obrigado obrigada gracas a deus claro que felizmente senti tive'.split())


def sim_ou_nao(texto):
    """True, False ou None (pergunta de novo). O "não" que libera exercício só vale limpo: qualquer palavra a mais ("não, estou sem ar") volta como dúvida."""
    w = limpa(texto).split()
    if not w:
        return None
    if set(w) & {'so', 'mas', 'talvez', 'acho', 'vezes', 'pouco', 'menos', 'exceto', 'sei'}:
        return None
    if set(w) <= NAO and set(w) & {'nao', 'n', 'nenhum', 'nenhuma', 'nada', 'negativo'}:
        return False
    if 'nao' in w:
        return None
    if w[0] in ('sim', 's', 'tenho', 'positivo', 'sinto') or 'sim' in w:
        return True
    return None


def nota_dor(texto, esperando=False):
    """Nota de 0 a 10, a de AGORA. Fora da pergunta da nota, só vale com "dor", "nota" ou "/10" por perto.
    Duas notas na mesma frase: só vale em "de X para Y" ou "agora Y"; sem isso, None (pergunta de novo)."""
    t = sem_acento(texto)
    t = re.sub(r'\b(10|\d)\s*(?:/|de|em)\s*10\b', r'nota \1', t)
    t = re.sub(r'\b\d+\s*(dias?|semanas?|mes(es)?|anos?|vezes|x|horas?|h|min(utos)?|series?|segundos?|repeticoes|exercicios?|movimentos?)\b(\s+de\s+\d+)?', ' ', t)
    m = (re.search(r'(?<![\d,.])(?:10|\d)\s+(?:para|pra)\s+(?:a\s+|o\s+)?(10|\d)(?!\d|[,.]\d)', t)
         or re.search(r'\bagora,?\s+(?:(?:a|e|esta|ta|dor|nota|em|de|deu)\s+){0,4}(10|\d)(?!\d|[,.]\d)', t))
    perto = re.search(r'\b(dor|nota|doi|doendo)\b', t)
    if m and (esperando or perto):
        return int(m[1])
    if re.search(r'\b(sem|nenhuma|zero) dor\b', t):
        return 0
    if not esperando and not perto:
        return None
    m = re.search(r'\b(?:dor|nota)\b(.*)', t, re.S)
    for trecho in ([m[1]] if m else []) + ([t] if esperando else []):
        n = [int(x) for x in re.findall(r'(?<![\d,.-])(10|\d)(?!\d|[,.]\d)', trecho)]
        if n:
            return n[0] if len(set(n)) == 1 else None
    if not esperando:
        return None
    p = [w for w in limpa(t).split() if w in NUMEROS and (w != 'um' or len(t.split()) == 1)]
    return NUMEROS[p[0]] if len(set(p)) == 1 else None


def piorou(texto):
    t = ' ' + limpa(texto) + ' '
    return bool(re.search(r' (piorou|piorando|piora|doendo mais|doi mais|aumentou|mais forte) ', t)) and not re.search(r' (nao|nem|nunca|sem) ((esta|ta|to|estou|ficou|me|a dor|teve) )?(piorou|piorando|piora|doendo mais|doi mais|aumentou|mais forte) ', t)


def fez(texto):
    t = ' ' + limpa(texto) + ' '
    if re.search(r' (nao (fiz|consegui|deu|pude)|esqueci|sem tempo) ', t):
        return False
    if re.search(r' (fiz|consegui|fazendo|pratiquei|completei) ', t):
        return True
    return None
