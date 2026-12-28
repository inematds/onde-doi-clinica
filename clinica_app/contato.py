"""Ponto único da validação de contato (FASE 2, ainda não ligada).

Hoje o cadastro aceita e-mail ou telefone sem confirmar que é da pessoa. Por isso:
  - quem digita um contato que já existe NÃO vê o histórico: abre uma ficha nova e vazia (ver pessoas.cadastrar);
  - nada de saúde é enviado para um contato que só foi digitado (pode_enviar devolve False).

Na fase 2, esta é a única peça que muda:
  1. iniciar(db, pessoa) manda um código de 6 números pelo canal (e-mail ou WhatsApp) e guarda só o resumo dele, com prazo;
  2. confirmar(db, pessoa, codigo) marca pessoas.contato_validado = 1;
  3. pode_enviar passa a deixar sair mensagem para o contato validado.
"""


def pode_enviar(pessoa):
    return bool(pessoa['contato_validado'])


def iniciar(db, pessoa):
    raise NotImplementedError('Fase 2: ver ROADMAP.md')


def confirmar(db, pessoa, codigo):
    raise NotImplementedError('Fase 2: ver ROADMAP.md')
