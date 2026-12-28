// Ponta a ponta no navegador: cadastro -> dor -> exercícios -> painel -> resposta -> demo. Sobe e derruba o próprio servidor, em pasta temporária.
// Uso: ODC_PLAYWRIGHT=/caminho/playwright/index.mjs node tests/navegador.mjs [pasta-das-fotos]   (ou: npm i -D playwright && npx playwright install chromium)
import { spawn, execFileSync } from 'node:child_process';
import { mkdtempSync, mkdirSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
const { chromium } = await import(process.env.ODC_PLAYWRIGHT || 'playwright').catch(() => { console.error('Playwright não encontrado. Veja o começo deste arquivo.'); process.exit(2); });
const raiz = new URL('..', import.meta.url).pathname, fotos = process.argv[2] || '', d = mkdtempSync(tmpdir() + '/odc-'), P = 18790, B = `http://127.0.0.1:${P}`;
if (fotos) mkdirSync(fotos, { recursive: true });
const env = { ...process.env, CLINICA_DADOS: d };
execFileSync('python3', ['clinica', 'senha', '--da-entrada'], { cwd: raiz, env, input: 'senha-de-teste-123\n' });
execFileSync('python3', ['clinica', 'exemplo'], { cwd: raiz, env });
const srv = spawn('python3', ['clinica', 'abrir', '--porta', String(P)], { cwd: raiz, env, stdio: 'ignore' }), estatico = spawn('python3', ['-m', 'http.server', String(P + 1), '--bind', '127.0.0.1'], { cwd: raiz, stdio: 'ignore' });
await new Promise(r => setTimeout(r, 1500));
let falhas = 0; const ok = (c, m) => { console.log((c ? 'ok    ' : 'FALHA ') + m); if (!c) falhas++; };
const b = await chromium.launch(process.env.CHROMIUM ? { executablePath: process.env.CHROMIUM } : {});
const nova = async (w, h) => { const p = await (await b.newContext({ viewport: { width: w, height: h } })).newPage(); p.on('pageerror', e => ok(false, 'erro de script: ' + e.message)); p.on('console', m => m.type() === 'error' && !/401|429/.test(m.text()) && ok(false, 'console: ' + m.text())); p.on('dialog', x => x.accept()); return p; };
const foto = (p, n, full = true) => fotos && p.screenshot({ path: `${fotos}/${n}.png`, fullPage: full });
const semRolar = async (p, n) => ok(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth), n + ' sem rolagem de lado');
try {
  const c = await nova(390, 844);
  await c.goto(B + '/'); await semRolar(c, 'entrada 390'); await foto(c, 'entrada');
  await c.fill('#contato', 'teste@exemplo.invalid'); await c.fill('#nome', 'Teste <b>x</b>'); await c.check('#aceito'); await c.click('#novo button');
  await c.waitForSelector('#guarda:not([hidden])'); const cod = await c.textContent('#cod'); ok(/^[A-Z2-9]{5}-[A-Z2-9]{5}$/.test(cod), 'entrega o código'); await c.click('#ok');
  const diz = async t => { const n = await c.locator('.m').count(); await c.fill('#texto', t); await c.click('#caixa button'); await c.waitForFunction(x => document.querySelectorAll('.m').length >= x + 2, n); };
  await diz('dói embaixo nas costas'); ok(await c.locator('.ex').count() === 0, 'triagem antes de qualquer exercício');
  await c.click('text=Não tenho nenhum'); await c.waitForSelector('#rapidas >> text=10');
  await c.locator('#rapidas button', { hasText: /^5$/ }).click(); await c.waitForSelector('.ex');
  ok(await c.locator('.ex').count() === 2, 'recebe dois exercícios');
  for (const v of ['Jeito certo', 'Erro comum', 'Por dentro', 'Foto']) { await c.locator('.ex').first().getByRole('button', { name: v }).click(); await c.waitForTimeout(250); ok(await c.locator('.ex img').first().evaluate(i => i.complete && i.naturalWidth > 0), 'imagem carrega: ' + v); }
  await c.locator('.ex').first().getByRole('button', { name: 'Jeito certo' }).click(); await semRolar(c, 'conversa 390'); await foto(c, 'conversa');
  await diz('fiz, dor 3');
  const p = await nova(1366, 900); await p.goto(B + '/painel'); await p.waitForSelector('#senha'); await p.fill('#senha', 'errada-errada'); await p.click('text=Entrar'); await p.waitForSelector('text=Senha errada');
  await p.fill('#senha', 'senha-de-teste-123'); await p.click('text=Entrar'); await p.waitForSelector('text=Precisa de você'); await foto(p, 'painel-hoje');
  await p.click('nav >> text=Pessoas'); await p.waitForSelector('text=Teste <b>x</b>'); ok(true, 'nome aparece como texto, não como HTML'); await foto(p, 'painel-pessoas');
  await p.locator('.item', { hasText: 'Teste <b>x</b>' }).getByRole('button').click(); await p.waitForSelector('svg.dor'); ok(await p.locator('svg.dor circle').count() === 2, 'gráfico com as duas notas');
  await p.fill('textarea[aria-label="Resposta para a pessoa"]', 'Muito bem, continue.'); await p.click('text=Mandar exercícios junto'); await p.check('input[name=env][value=gato]'); await p.getByRole('button', { name: 'Enviar' }).click(); await p.waitForSelector('text=Enviado (no site)');
  await c.waitForSelector('.m.fisio', { timeout: 9000 }); ok(await c.locator('.ex').count() === 3, 'resposta e exercício do fisioterapeuta chegam no chat');
  await p.click('text=← Voltar'); await p.locator('.item', { hasText: 'Marina' }).getByRole('button').click(); await p.waitForSelector('svg.dor'); await foto(p, 'painel-ficha');
  await p.click('nav >> text=Hoje'); await p.locator('.item', { hasText: 'Célia' }).getByRole('button', { name: 'Abrir ficha' }).click(); await p.fill('textarea[aria-label="O que você fez"]', 'Orientada a ser avaliada'); await p.check('text=Liberar os exercícios'); await p.click('text=Resolver alerta'); await p.waitForSelector('text=Alerta resolvido e registrado'); ok(await p.locator('text=Liberada').count() > 0, 'alerta resolvido com conduta');
  await p.click('nav >> text=Biblioteca'); await p.waitForSelector('.bib .ex'); ok(await p.locator('.bib .ex').count() === 20, 'biblioteca mostra os 20'); await foto(p, 'painel-biblioteca', false);
  await p.setViewportSize({ width: 390, height: 844 }); await semRolar(p, 'biblioteca 390'); await p.click('nav >> text=Hoje'); await p.waitForSelector('.nums'); await semRolar(p, 'painel 390');
  const v = await nova(390, 844); await v.goto(B + '/'); await v.fill('#codigo', cod.toLowerCase()); await v.click('#volta button'); await v.waitForSelector('.m.fisio'); ok(true, 'o código abre a conversa em outro aparelho');
  for (const [n, u] of [['demo no servidor', B + '/demo/'], ['demo estática', `http://127.0.0.1:${P + 1}/app/`]]) {
    const e = await nova(1100, 900); await e.goto(u); await e.waitForSelector('#ops button'); await e.fill('#t', 'dói o joelho'); await e.click('#f button'); await e.waitForSelector('.sinais, .acoes'); ok(await e.locator('.ex').count() === 0, n + ': triagem primeiro');
    if (n === 'demo estática') await foto(e, 'demo-triagem'); await e.click('text=Não tenho nenhum desses'); await e.waitForSelector('.ex'); await e.waitForTimeout(400); ok(await e.locator('.ex img').evaluateAll(l => l.every(i => i.naturalWidth > 0)), n + ': desenhos carregam'); if (n === 'demo estática') await foto(e, 'demo-exemplos');
    await e.fill('#t', 'dor no peito'); await e.click('#f button'); await e.waitForSelector('.alerta'); ok(await e.locator('.ex').count() === 0, n + ': alerta tira os exercícios'); await e.setViewportSize({ width: 360, height: 740 }); await semRolar(e, n + ' 360');
  }
  const x = await nova(1366, 900); await x.goto(`http://127.0.0.1:${P + 1}/app/painel/`); await x.waitForSelector('text=Painel de exemplo, com pessoas fictícias'); await foto(x, 'painel-exemplo', false); await x.click('nav >> text=Biblioteca'); await x.waitForSelector('.bib .ex'); await x.waitForTimeout(400); ok(await x.locator('.bib .ex img').first().evaluate(i => i.naturalWidth > 0), 'painel de exemplo abre sem servidor');
} catch (e) { ok(false, e.message.split('\n').slice(0, 3).join(' ')); } finally { await b.close(); srv.kill(); estatico.kill(); rmSync(d, { recursive: true, force: true }); }
console.log(falhas ? `${falhas} FALHA(S)` : 'TUDO CERTO'); process.exit(falhas ? 1 : 0);
