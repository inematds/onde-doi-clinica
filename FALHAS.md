# Falhas

| data | o que quebrou | menor correção | prompt \| infra |
|---|---|---|---|
| 27/12/2026 | Exercício gerado pela IA desenhou o músculo de trás da coxa na frente do osso | Regra do "lado" do músculo no pedido (`clinica_app/gerar.py`); rascunho continua exigindo conferência | prompt |
| 27/12/2026 | Duas fotos com postura duvidosa (joelho sem cruzar, cotovelo dobrado) | Pedido refeito dizendo o lado de cada perna e "elbow completely straight"; fotos trocadas | prompt |
| 27/12/2026 | Músculo da lombar desenhado na barriga nas poses de bruços e de lado | Sinal do `lado` invertido nesses dois exercícios; folha de conferência olhada pose a pose | prompt |
