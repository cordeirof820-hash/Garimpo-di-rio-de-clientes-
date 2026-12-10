// Comparáveis do bairro (Chaves na Mão) para imóveis de leiloeiros. Sem IA, sem token.
// Uso: node robo/comparaveis.js pedidos.json saida.json
// pedidos.json: [{chave, urls: [url_do_bairro, url_da_cidade]}] -> saida: {chave: [cards]}
const { chromium } = require('playwright');
const fs = require('fs');

function numBR(s) { return s ? parseFloat(s.replace(/\./g, '').replace(',', '.')) : null; }

(async () => {
  const [entrada, saida] = process.argv.slice(2);
  const pedidos = JSON.parse(fs.readFileSync(entrada, 'utf8'));
  const opts = process.env.HTTPS_PROXY ? { proxy: { server: process.env.HTTPS_PROXY } } : {};
  const b = await chromium.launch(opts);
  const p = await b.newPage({ userAgent: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36' });
  await p.route(/cdn\.chavesnamao|api\.chavesnamao|observability|clarity\.ms|cloudflareinsights|google|facebook|doubleclick|\.(png|jpe?g|webp|gif|svg|woff2?)(\?|$)/, r => r.abort());
  const cache = {}; const out = {};
  for (const ped of pedidos) {
    let cards = [];
    for (const u of ped.urls) {
      if (!cache[u]) {
        cache[u] = [];
        for (let pg = 1; pg <= 2; pg++) {
          try {
            await p.goto(pg > 1 ? `${u}?pg=${pg}` : u, { timeout: 45000, waitUntil: 'domcontentloaded' });
            await p.waitForTimeout(1500);
            const cs = await p.$$eval('a', as => as.map(a => ({ h: a.href, t: a.innerText.replace(/\s+/g, ' ').trim() }))
              .filter(x => /R\$/.test(x.t) && x.t.length < 500 && /\/imovel\//.test(x.h)));
            cs.forEach(c => {
              const slugP = (c.h.match(/-RS(\d+)/) || [])[1];   // preço no link do anúncio (mais confiável)
              const preco = slugP ? slugP : (c.t.match(/R\$ ?([\d.]+)/) || [])[1];
              const area = (c.t.match(/(\d+(?:,\d+)?) ?m²/) || [])[1];
              const q = (c.t.match(/(\d) quartos?/) || [])[1];
              cache[u].push({ titulo: c.t.slice(0, 200), link: c.h, preco: slugP ? +slugP : numBR(preco), area: numBR(area),
                quartos: q ? +q : null, leilao: /Leil[aã]o|Licita|Venda Direta/i.test(c.t) });
            });
            if (cs.length < 20) break;
          } catch (e) { break; }
        }
      }
      cards = cache[u];
      if (cards.filter(c => !c.leilao).length >= 12) break;   // bairro com anúncios suficientes
    }
    out[ped.chave] = cards;
  }
  fs.writeFileSync(saida, JSON.stringify(out));
  await b.close();
})();
