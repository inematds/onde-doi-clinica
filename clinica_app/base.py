"""Banco SQLite, senhas, tokens e utilidades. Todo dado fica na pasta de dados (padrão: ./dados, fora do Git)."""
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

ESQUEMA = '''
CREATE TABLE IF NOT EXISTS pessoas(id INTEGER PRIMARY KEY, nome TEXT, contato TEXT, contato_tipo TEXT, contato_validado INTEGER NOT NULL DEFAULT 0,
  origem TEXT NOT NULL, codigo_hash TEXT, consentiu_em TEXT, etapa TEXT NOT NULL DEFAULT 'dor', regiao TEXT, triagem_ok TEXT NOT NULL DEFAULT '',
  tentativas INTEGER NOT NULL DEFAULT 0, situacao TEXT NOT NULL DEFAULT 'ativa', criada_em TEXT NOT NULL, ultima_em TEXT);
CREATE TABLE IF NOT EXISTS identidades(canal TEXT, valor TEXT, pessoa_id INTEGER NOT NULL REFERENCES pessoas(id) ON DELETE CASCADE, PRIMARY KEY(canal,valor));
CREATE TABLE IF NOT EXISTS sessoes(token_hash TEXT PRIMARY KEY, pessoa_id INTEGER NOT NULL REFERENCES pessoas(id) ON DELETE CASCADE, criada_em TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS mensagens(id INTEGER PRIMARY KEY, pessoa_id INTEGER NOT NULL REFERENCES pessoas(id) ON DELETE CASCADE, quando TEXT NOT NULL,
  canal TEXT NOT NULL, autor TEXT NOT NULL, texto TEXT NOT NULL, exercicios TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS envios(id INTEGER PRIMARY KEY, pessoa_id INTEGER NOT NULL REFERENCES pessoas(id) ON DELETE CASCADE, exercicio TEXT NOT NULL, quando TEXT NOT NULL, por TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS registros(id INTEGER PRIMARY KEY, pessoa_id INTEGER NOT NULL REFERENCES pessoas(id) ON DELETE CASCADE, quando TEXT NOT NULL, dor INTEGER, fez INTEGER, regiao TEXT);
CREATE TABLE IF NOT EXISTS alertas(id INTEGER PRIMARY KEY, pessoa_id INTEGER NOT NULL REFERENCES pessoas(id) ON DELETE CASCADE, quando TEXT NOT NULL, nivel TEXT NOT NULL, texto TEXT NOT NULL, resolvido_em TEXT, conduta TEXT);
CREATE TABLE IF NOT EXISTS fila(id INTEGER PRIMARY KEY, pessoa_id INTEGER NOT NULL REFERENCES pessoas(id) ON DELETE CASCADE, quando TEXT NOT NULL, motivo TEXT NOT NULL, atendido_em TEXT);
CREATE TABLE IF NOT EXISTS plano(pessoa_id INTEGER NOT NULL REFERENCES pessoas(id) ON DELETE CASCADE, exercicio TEXT NOT NULL, dose TEXT, PRIMARY KEY(pessoa_id,exercicio));
CREATE TABLE IF NOT EXISTS notas(id INTEGER PRIMARY KEY, pessoa_id INTEGER NOT NULL REFERENCES pessoas(id) ON DELETE CASCADE, quando TEXT NOT NULL, texto TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS decisoes(id INTEGER PRIMARY KEY, exercicio TEXT NOT NULL, impressao TEXT NOT NULL, veredito TEXT NOT NULL, por TEXT NOT NULL, quando TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS saida(id INTEGER PRIMARY KEY, canal TEXT NOT NULL, destino TEXT NOT NULL, pessoa_id INTEGER REFERENCES pessoas(id) ON DELETE CASCADE, texto TEXT NOT NULL,
  exercicios TEXT NOT NULL DEFAULT '', quando TEXT NOT NULL, status TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS recebidas(canal TEXT, id TEXT, PRIMARY KEY(canal,id));
CREATE TABLE IF NOT EXISTS emails_recusados(id INTEGER PRIMARY KEY, quando TEXT NOT NULL, remetente TEXT NOT NULL, visto_em TEXT);
CREATE TABLE IF NOT EXISTS ajustes(chave TEXT PRIMARY KEY, valor TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS painel_sessoes(token_hash TEXT PRIMARY KEY, expira TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS auditoria(id INTEGER PRIMARY KEY, quando TEXT NOT NULL, acao TEXT NOT NULL);
'''


class Erro(Exception):
    def __init__(self, status, texto):
        super().__init__(texto)
        self.status, self.texto = status, texto


def agora():
    return datetime.now().isoformat(timespec='seconds')


def pasta_dados():
    p = Path(os.environ.get('CLINICA_DADOS') or Path(__file__).resolve().parent.parent / 'dados')
    p.mkdir(parents=True, exist_ok=True)
    os.chmod(p, 0o700)
    return p


def abrir(pasta=None):
    arq = Path(pasta or pasta_dados()) / 'clinica.db'
    db = sqlite3.connect(arq, timeout=15)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    db.executescript(ESQUEMA)
    os.chmod(arq, 0o600)
    return db


def digere(t):
    return hashlib.sha256(t.encode()).hexdigest()


def _scrypt(senha, sal):
    return hashlib.scrypt(senha.encode(), salt=sal, n=2 ** 14, r=8, p=1).hex()


def definir_senha(db, senha):
    if len(senha or '') < 10:
        raise Erro(400, 'A senha do painel precisa de pelo menos 10 caracteres.')
    sal = secrets.token_bytes(16)
    db.execute('INSERT OR REPLACE INTO ajustes VALUES (?,?)', ('senha', sal.hex() + ':' + _scrypt(senha, sal)))
    db.execute('DELETE FROM painel_sessoes')


def tem_senha(db):
    return db.execute("SELECT 1 FROM ajustes WHERE chave='senha'").fetchone() is not None


def entrar_painel(db, senha):
    r = db.execute("SELECT valor FROM ajustes WHERE chave='senha'").fetchone()
    if not r:
        raise Erro(503, 'Painel sem senha. Rode ./clinica senha no computador da clínica.')
    sal, certo = r['valor'].split(':')
    if not hmac.compare_digest(_scrypt(str(senha or ''), bytes.fromhex(sal)), certo):
        raise Erro(401, 'Senha errada.')
    t = secrets.token_urlsafe(32)
    db.execute('DELETE FROM painel_sessoes WHERE expira<?', (agora(),))
    db.execute('INSERT INTO painel_sessoes VALUES (?,?)', (digere(t), (datetime.now() + timedelta(hours=12)).isoformat(timespec='seconds')))
    return t


def painel_ok(db, token):
    return bool(token) and db.execute('SELECT 1 FROM painel_sessoes WHERE token_hash=? AND expira>?', (digere(token), agora())).fetchone() is not None


def ler_contato(texto):
    """("email"|"telefone", valor normalizado). Só confere o formato: ver contato.py para a validação da fase 2."""
    t = (texto or '').strip()
    if '@' in t:
        t = t.lower()
        if len(t) > 254 or not re.fullmatch(r'[^@\s<>"]+@[^@\s<>"]+\.[a-z0-9-]{2,}', t):
            raise Erro(400, 'Esse e-mail não parece completo. Confira e tente de novo.')
        return 'email', t
    if re.search(r'[a-zA-Z]', t):
        raise Erro(400, 'Digite um e-mail ou um telefone com DDD.')
    n = re.sub(r'\D', '', t)
    if n.startswith('55') and len(n) in (12, 13):
        n = n[2:]
    if len(n) not in (10, 11):
        raise Erro(400, 'Digite o telefone com DDD, por exemplo 11 91234-5678.')
    return 'telefone', '55' + n


def auditar(db, acao):
    db.execute('INSERT INTO auditoria(quando,acao) VALUES (?,?)', (agora(), acao))
