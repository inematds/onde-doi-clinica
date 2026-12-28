# Falhas

| data | o que quebrou | menor correção | prompt \| infra |
|---|---|---|---|
| 27/12/2026 | Guia reprovado foi ao ar por alguns minutos: `git reset origin/main` falhou (ref inexistente) e o push da mesma linha seguiu | Encadear reset, commit e push com `set -e` e conferir `git diff --stat` antes do push | prompt |
| 27/12/2026 | "Piorou" mandava parar, mas a ficha seguia ativa e "outro exercício" enviava | Piora declarada pausa e gera alerta, como a dor alta | prompt |
| 27/12/2026 | "Não, estou sem ar" passava como "não" na triagem; "não seguro mais o xixi" e "perna fraca" não davam alerta | O "não" só vale limpo (lista de palavras permitidas); palavras novas em `regras.json`, cada uma com teste | prompt |
| 27/12/2026 | "A dor foi de 2 para 9" era lida como 2 | Só vale "de X para Y" ou "agora Y"; duas notas soltas → pergunta de novo | prompt |
| 27/12/2026 | Em pausa, os exercícios antigos continuavam na conversa | `/api/conversa` não devolve exercício com a ficha em pausa | prompt |
| 27/12/2026 | E-mail aceitava o remetente declarado | Exige `dmarc=pass` do provedor configurado em `EMAIL_AUTENTICADOR` | prompt |
| 27/12/2026 | Exercício gerado pela IA desenhou o músculo de trás da coxa na frente do osso | Regra do "lado" do músculo no pedido (`clinica_app/gerar.py`); rascunho continua exigindo conferência | prompt |
| 27/12/2026 | Duas fotos com postura duvidosa (joelho sem cruzar, cotovelo dobrado) | Pedido refeito dizendo o lado de cada perna e "elbow completely straight"; fotos trocadas | prompt |
| 27/12/2026 | Músculo da lombar desenhado na barriga nas poses de bruços e de lado | Sinal do `lado` invertido nesses dois exercícios; folha de conferência olhada pose a pose | prompt |
