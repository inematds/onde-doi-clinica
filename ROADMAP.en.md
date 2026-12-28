# What comes next

## Phase 1 (done)

Sign-up with an unconfirmed email or phone number, chat, triage, 20 animated exercises, dashboard, draft with approval,
public demo and channels switched off.

## Phase 2: confirming the contact

Today the system takes the typed email or phone number on trust, so it sends nothing to it and does not open an old conversation for
it. Confirmation changes a single piece, `clinica_app/contato.py`:

1. the person types in their contact and receives a 6-digit code by email or WhatsApp;
2. the system stores only a digest of the code, with a 10-minute expiry and 5 attempts;
3. correct code → `contato_validado = 1`, and from then on the reply can also be sent to that contact;
4. with the contact confirmed, the person can recover the conversation without the return code, and duplicate records can be merged.

It depends on switching on a real channel. Anyone arriving via Telegram, WhatsApp or email is already identified by the channel itself.

## Phase 3: use in a clinic

- Review of the library and the warning words by a physiotherapist.
- Testing with patients, with their consent, and adjusting whatever confuses them.
- More than one professional, each with their own access.
- Optional reminder for those who don't send any news.
- Warning alerts outside the dashboard.
- Encrypted database and a time limit for deleting old data.
- Screens in English and Spanish (the system's screens are currently in Portuguese).
