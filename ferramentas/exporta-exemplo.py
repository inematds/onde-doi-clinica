#!/usr/bin/env python3
"""Refaz app/painel/exemplo.json: roda as pessoas FICTÍCIAS num banco temporário e guarda o que o painel mostraria."""
import json
import os
import sys
import tempfile
from pathlib import Path

raiz = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(raiz))
with tempfile.TemporaryDirectory() as d:
    os.environ['CLINICA_DADOS'] = d
    from clinica_app import base, exemplo, painel
    db = base.abrir()
    with db:
        exemplo.preencher(db)
    r = painel.resumo(db)
    s = {'resumo': r, 'fichas': {p['id']: painel.ficha(db, p['id']) for p in r['pessoas']}, 'biblioteca': {'exercicios': painel.acervo(db)}}
    db.close()
(raiz / 'app/painel/exemplo.json').write_text(json.dumps(s, ensure_ascii=False), encoding='utf-8')
print('ok', len(r['pessoas']), 'pessoas,', len(r['alertas']), 'alertas,', len(r['fila']), 'na fila')
