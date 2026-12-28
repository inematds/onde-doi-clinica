"""Biblioteca de exercícios e o portão único: entregavel() decide o que pode chegar ao paciente, em qualquer canal."""
import hashlib
import json
import math
import re
import shutil
import subprocess
from pathlib import Path

from . import base, regras

RAIZ = regras.RAIZ
SEMENTE = json.loads((RAIZ / 'biblioteca/exercicios.json').read_text(encoding='utf-8'))
ID = re.compile(r'[a-z0-9]+(-[a-z0-9]+)*')
VISTAS = ('certo', 'erro', 'dentro')


def pasta():
    p = base.pasta_dados() / 'biblioteca'
    p.mkdir(exist_ok=True)
    return p


def rascunhos():
    l = []
    for a in sorted(pasta().glob('*.json')):
        try:
            e = json.loads(a.read_text(encoding='utf-8'))
            if a.stem == e.get('id') and not any(s['id'] == e['id'] for s in SEMENTE):
                e['status'] = 'rascunho'  # o arquivo não se aprova sozinho: quem aprova é o painel
                l.append(e)
        except (ValueError, AttributeError):
            continue
    return l


def impressao(e):
    """Muda se qualquer parte do exercício (texto, pose, fonte ou foto) mudar: aí a aprovação antiga deixa de valer."""
    h = hashlib.sha256(json.dumps({k: v for k, v in e.items() if k != 'status'}, sort_keys=True, ensure_ascii=False).encode())
    foto = arquivo(e['id'], 'foto')
    if foto and e.get('status') != 'semente':
        h.update(foto.read_bytes())
    return h.hexdigest()


def fonte_ok(e):
    f = e.get('fonte') or {}
    return bool(isinstance(f, dict) and str(f.get('nome') or '').strip() and re.match(r'https?://[^\s/]+\.[^\s]+$', str(f.get('url') or '')))


def situacao(db, e):
    d = db.execute('SELECT * FROM decisoes WHERE exercicio=? ORDER BY id DESC LIMIT 1', (e['id'],)).fetchone()
    if d and d['veredito'] == 'recusado':
        return 'recusado'
    if d and d['veredito'] == 'aprovado' and d['impressao'] == impressao(e):
        return 'aprovado'
    return 'semente' if e['status'] == 'semente' else 'rascunho'


def entregavel(db, e):
    return fonte_ok(e) and situacao(db, e) in ('semente', 'aprovado')


def todos():
    return SEMENTE + rascunhos()


def achar(ident):
    return next((e for e in todos() if e['id'] == ident), None)


def para_paciente(db, regiao=None):
    return [e for e in todos() if (regiao is None or e['regiao'] == regiao) and entregavel(db, e)]


def decidir(db, ident, veredito, por):
    e = achar(ident)
    if not e:
        raise base.Erro(404, 'Exercício não encontrado.')
    if veredito not in ('aprovado', 'recusado'):
        raise base.Erro(400, 'Veredito inválido.')
    if len((por or '').strip()) < 3:
        raise base.Erro(400, 'Escreva o nome de quem está decidindo.')
    if veredito == 'aprovado' and not fonte_ok(e):
        raise base.Erro(409, 'Este exercício está sem fonte. Sem fonte, não pode ser aprovado.')
    db.execute('INSERT INTO decisoes(exercicio,impressao,veredito,por,quando) VALUES (?,?,?,?,?)', (ident, impressao(e), veredito, por.strip()[:120], base.agora()))
    base.auditar(db, f'exercício {ident}: {veredito}')
    return situacao(db, e)


def arquivo(ident, tipo):
    """Caminho do desenho, GIF ou foto. tipo: certo, erro, dentro (com -parado), gif, foto."""
    if not ID.fullmatch(ident or ''):
        return None
    m = re.fullmatch(r'(certo|erro|dentro)(-parado)?', tipo)
    nome = {'gif': f'gif/{ident}.gif', 'foto': f'fotos/{ident}.jpg'}.get(tipo) or (f'svg/{ident}-{tipo}.svg' if m else None)
    if not nome:
        return None
    for raiz in (RAIZ / 'biblioteca', pasta()):
        if (raiz / nome).is_file():
            return raiz / nome
    return None


def cartao(e, dose=None):
    """O que a página mostra do exercício."""
    return {'id': e['id'], 'nome': e['nome'], 'regiao': e['regiao'], 'passos': e['passos'], 'dose': dose or e['dose'], 'evite': e['evite'], 'fonte': e.get('fonte'),
            'erro': e['erro']['texto'], 'dentro': {k: e['dentro'].get(k) for k in ('titulo', 'texto', 'base')}, 'foto': arquivo(e['id'], 'foto') is not None}


# ---------- entrada de rascunho ----------
def _ponto(v, n=2):
    return isinstance(v, list) and len(v) == n and all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and -100 <= x <= 500 for x in v)


def _pose(p, livre):
    if not isinstance(p, dict) or len(p) > 24:
        return False
    for k, v in p.items():
        if not re.fullmatch(r'[a-z]{1,9}\d?', k):
            return False
        if isinstance(v, list):
            if not _ponto(v, 4 if k.startswith('obj') else 2):
                return False
        elif isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or abs(v) > 500:
            return False
    return all(k in p for k in (() if livre else ('q', 'm1', 'm2', 'p1', 'p2'))) and (livre or 't' in p or 'om' in p)


def conferir(e):
    """Lista de problemas do JSON vindo da IA. Vazia = pode virar rascunho."""
    r = []
    if not isinstance(e, dict):
        return ['não é um objeto JSON']
    txt = lambda v, n: isinstance(v, str) and 0 < len(v.strip()) <= n
    if not (txt(e.get('id'), 60) and ID.fullmatch(e['id'])):
        r.append('id: minúsculas, números e hífens')
    if e.get('regiao') not in regras.REGIOES:
        r.append('regiao: uma de ' + ', '.join(regras.REGIOES))
    for k, n in (('nome', 80), ('dose', 160), ('evite', 200)):
        if not txt(e.get(k), n):
            r.append(f'{k}: texto de até {n} letras')
    if not (isinstance(e.get('passos'), list) and 2 <= len(e['passos']) <= 6 and all(txt(p, 200) for p in e['passos'])):
        r.append('passos: de 2 a 6 frases')
    if e.get('vista') not in ('lado', 'frente'):
        r.append('vista: lado ou frente')
    if not (isinstance(e.get('poses'), list) and 2 <= len(e['poses']) <= 4 and all(_pose(p, False) for p in e['poses'])):
        r.append('poses: de 2 a 4, com q, m1, m2, p1, p2 e t (ou om)')
    er, de = e.get('erro'), e.get('dentro')
    if not (isinstance(er, dict) and txt(er.get('texto'), 200) and isinstance(er.get('muda', []), list) and all(_pose(p, True) for p in er.get('muda', []))):
        r.append('erro: {texto, muda}')
    if not (isinstance(de, dict) and de.get('tipo') in ('alonga', 'fortalece', 'mobiliza') and txt(de.get('titulo'), 80) and txt(de.get('texto'), 240)):
        r.append('dentro: {tipo, titulo, texto, musculos}')
    if e.get('foco') not in ('cabeca', 'mao1', 'mao2', 'meio', 'quadril', 'joelho1', 'joelho2', 'pe1', 'pe2'):
        r.append('foco: a junta que mais se move')
    f = e.get('fonte')
    if f is not None and not (isinstance(f, dict) and all(isinstance(f.get(k, ''), str) and len(f.get(k, '')) <= 400 for k in ('nome', 'url'))):
        r.append('fonte: {nome, url}')
    return r


CAMPOS = ('id', 'nome', 'regiao', 'passos', 'dose', 'evite', 'fonte', 'vista', 'foco', 'poses', 'cena', 'rotulos', 'semSeta', 'setaDy', 'segurar', 'olha', 'erro', 'dentro', 'feito_por')


def guardar_rascunho(e):
    erros = conferir(e)
    if erros:
        raise base.Erro(422, 'O exemplo veio incompleto: ' + '; '.join(erros))
    if any(s['id'] == e['id'] for s in todos()):
        raise base.Erro(409, f'Já existe um exercício com o id {e["id"]}.')
    e = {k: e[k] for k in CAMPOS if k in e}
    e['status'] = 'rascunho'
    arq = pasta() / (e['id'] + '.json')
    arq.write_text(json.dumps(e, ensure_ascii=False, indent=1), encoding='utf-8')
    try:
        if not shutil.which('node'):
            raise base.Erro(500, 'Para desenhar um exemplo novo é preciso ter o Node instalado.')
        r = subprocess.run(['node', str(RAIZ / 'desenho/gerar.js'), str(arq), str(pasta() / 'svg')], capture_output=True, text=True, timeout=60)
        if r.returncode:
            raise base.Erro(422, 'O desenho não fechou: ' + ((r.stderr.strip().splitlines() or ['erro'])[0])[:200])
    except Exception:
        arq.unlink(missing_ok=True)
        raise
    return e
