# Qué viene después

## Fase 1 (lista)

Registro con correo electrónico o teléfono sin confirmar, conversación, triaje, 20 ejercicios animados, panel, borrador con aprobación,
demostración pública y canales desactivados.

## Fase 2: confirmar el contacto

Hoy el sistema confía en el correo electrónico o el teléfono que se escribe, y por eso no envía nada a ese contacto ni abre una conversación antigua con
él. La confirmación cambia una sola pieza, `clinica_app/contato.py`:

1. la persona escribe su contacto y recibe un código de 6 números por correo electrónico o WhatsApp;
2. el sistema guarda solo el resumen del código, con un plazo de 10 minutos y 5 intentos;
3. código correcto → `contato_validado = 1`, y a partir de ahí la respuesta también puede salir por ese contacto;
4. con el contacto confirmado, la persona recupera la conversación sin el código de regreso, y las fichas repetidas se pueden unir.

Depende de activar un canal de verdad. Quien llega por Telegram, WhatsApp o correo electrónico ya viene identificado por el propio canal.

## Fase 3: uso en clínica

- Revisión de la biblioteca y de las palabras de alerta por un fisioterapeuta.
- Prueba con pacientes, con su consentimiento, y ajuste de lo que genere confusión.
- Más de un profesional, cada uno con su propio acceso.
- Recordatorio opcional para quien no da noticias.
- Aviso de alerta fuera del panel.
- Base de datos cifrada y plazo para borrar datos antiguos.
- Pantallas en inglés y español.
