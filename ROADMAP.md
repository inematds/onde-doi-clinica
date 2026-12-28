# O que vem depois

## Fase 1 (pronta)

Cadastro com e-mail ou telefone sem confirmar, conversa, triagem, 20 exercícios animados, painel, rascunho com aprovação,
demonstração pública e canais desligados.

## Fase 2: confirmar o contato

Hoje o sistema acredita no e-mail ou telefone digitado, e por isso não envia nada para ele nem abre conversa antiga com
ele. A confirmação muda uma peça só, `clinica_app/contato.py`:

1. a pessoa digita o contato e recebe um código de 6 números por e-mail ou WhatsApp;
2. o sistema guarda só o resumo do código, com prazo de 10 minutos e 5 tentativas;
3. código certo → `contato_validado = 1`, e a partir daí a resposta também pode sair pelo contato;
4. com o contato confirmado, a pessoa recupera a conversa sem o código de volta, e as fichas repetidas podem ser juntadas.

Depende de ligar um canal de verdade. Quem chega por Telegram, WhatsApp ou e-mail já vem identificado pelo próprio canal.

## Fase 3: uso em clínica

- Revisão da biblioteca e das palavras de alerta por um fisioterapeuta.
- Teste com pacientes, com aceite, e ajuste do que confundir.
- Mais de um profissional, cada um com o seu acesso.
- Lembrete opcional para quem não dá notícia.
- Aviso de alerta fora do painel.
- Banco cifrado e prazo para apagar dados antigos.
- Telas em inglês e espanhol.
