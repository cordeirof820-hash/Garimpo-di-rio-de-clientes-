// Coletor de imóveis de leilão/Caixa no portal Chaves na Mão (sem IA, sem token).
// O site da Caixa bloqueia acesso automático; o portal republica os imóveis da Caixa
// com o número oficial, endereço, modalidade, preço e regras de condomínio.
// Também guarda os anúncios comuns do mesmo bairro, que servem de comparáveis.
//
// Uso: node robo/coletar_anuncios.js <saida.json> <cidade-slug> [<cidade-slug> ...]
//   ex.: node robo/coletar_anuncios.js dados/anuncios/2026-12-14.json pr-curitiba pr-ponta-grossa
// Opções por variável de ambiente: PAGINAS_BAIRRO (padrão 2), TIPOS (padrão "casas,apartamentos").
const { chromium } = require('playwright');
const fs = require('fs');

const BASE = 'https://www.chavesnamao.com.br';
const PAG = parseInt(process.env.PAGINAS_BAIRRO || '2', 10);
const TIPOS = (process.env.TIPOS || 'casas,apartamentos').split(',');
const LEILAO = /Leil[aã]o|Licita[cç][aã]o|Venda Direta|Venda Online|Caixa venda|Oferta da Caixa/i;

function numBR(s) { return s ? parseFloat(s.replace(/\./g, '').replace(',', '.')) : null; }

function lerCard(t, h) {
  const preco = (t.match(/R\$ ?([\d.]+)(?!\S*\/m)/) || [])[1];
  const area = (t.match(/(\d+(?:,\d+)?) ?m²/) || [])[1];
  const q = (t.match(/(\d) quartos?/) || [])[1];
  return { titulo: t.slice(0, 200), link: h, preco: numBR(preco), area: numBR(area),
           quartos: q ? +q : null, leilao: LEILAO.test(t) };
}

function lerDetalhe(t, u, foto) {
  const s = t.replace(/\s+/g, ' ');
  const g = (rx) => { const m = s.match(rx); return m ? m : null; };
  const mod = g(/(Leilão|Licitação Aberta|Venda Direta Online|Venda Online)R\$ ?([\d.]+)/);
  const end = g(/Baixar (?:edital e anexos|matrícula do imóvel)([A-ZÀ-Ú0-9][^]*? - (?:PARANA|SANTA CATARINA))/);
  const util = g(/(\d+(?:,\d+)?) m² úteis/), tot = g(/(\d+(?:,\d+)?) m² totais/);
  const areas = [util && numBR(util[1]), tot && numBR(tot[1])].filter(Boolean);
  const cond = g(/Condomínio: ([^.]*)\./);
  const trib = g(/Tributos: ([^.]*)\./);
  const ref = g(/IMCX(\d{13})/);
  const desc = g(/Descrição(.*?)(?:\.Baixar|Baixar)/);
  return {
    id_caixa: ref ? ref[1] : null,
    modalidade: mod ? mod[1] : '',
    preco: mod ? numBR(mod[2]) : null,
    endereco: end ? end[1].replace(/\s+/g, ' ').trim() : '',
    area: areas.length ? Math.min(...areas) : null,          // casa: construída; apto: útil
    area_maior: areas.length ? Math.max(...areas) : null,    // casa: terreno; apto: total
    quartos: +((s.match(/(\d) quartos?/) || [])[1] || 0) || null,
    vagas: +((s.match(/(\d) vagas?/) || [])[1] || 0) || null,
    regra_condominio: cond ? cond[1] : '',
    regra_tributos: trib ? trib[1] : '',
    gravame: /penhora|gravame|indisponibilidade/i.test(s),
    ocupado: /im[óo]vel ocupado|\bocupad[oa]\b/i.test(s) ? true : (/desocupad/i.test(s) ? false : null),
    fgts: /Permite utilização de FGTS/i.test(s),
    so_a_vista: /Exclusivamente à vista/i.test(s),
    descricao: desc ? desc[1].trim().slice(0, 300) : '',
    foto: foto || null,
    link: u,
    link_caixa: ref ? `https://venda-imoveis.caixa.gov.br/sistema/detalhe-imovel.asp?hdnimovel=${ref[1]}` : null,
  };
}

(async () => {
  const [saida, ...cidades] = process.argv.slice(2);
  if (!saida || !cidades.length) { console.error('uso: node coletar_anuncios.js saida.json pr-cidade sc-cidade ...'); process.exit(2); }
  const opts = process.env.HTTPS_PROXY ? { proxy: { server: process.env.HTTPS_PROXY } } : {};
  const b = await chromium.launch(opts);
  const p = await b.newPage({ userAgent: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36' });
  // o JS do CDN reidrata a página e encolhe a lista: carregar só o HTML do servidor
  await p.route(/cdn\.chavesnamao|api\.chavesnamao|observability|clarity\.ms|cloudflareinsights|google|facebook|doubleclick|\.(png|jpe?g|webp|gif|svg|woff2?)(\?|$)/, r => r.abort());
  const abrir = async (u) => { await p.goto(u, { timeout: 45000, waitUntil: 'domcontentloaded' }); await p.waitForTimeout(2000); };
  const cards = async () => p.$$eval('a', as => as.map(a => ({ h: a.href, t: a.innerText.replace(/\s+/g, ' ').trim() }))
    .filter(x => /R\$/.test(x.t) && x.t.length < 500 && /\/imovel\//.test(x.h)));

  const achados = new Map(); const falhas = [];
  for (const cid of cidades) {
    for (const tipo of TIPOS) {
      const raiz = `${BASE}/${tipo}-a-venda/${cid}/`;
      let bairros = [];
      try {
        await abrir(raiz);
        bairros = await p.$$eval('a', (as, pre) => as.map(a => a.getAttribute('href') || '')
          .filter(h => h.startsWith(pre) && h.split('/').length === 5), `/${tipo}-a-venda/${cid}/`);
      } catch (e) { falhas.push(`${raiz}: ${e.message.slice(0, 80)}`); }
      const alvos = [raiz, ...[...new Set(bairros)].map(h => BASE + h)];
      for (const alvo of alvos) {
        const comps = [];
        const daqui = [];
        for (let pg = 1; pg <= PAG; pg++) {
          try {
            await abrir(pg > 1 ? `${alvo}?pg=${pg}` : alvo);
            const cs = (await cards()).map(c => lerCard(c.t, c.h));
            cs.forEach(c => (c.leilao ? daqui : comps).push(c));
            if (cs.length < 20) break;
          } catch (e) { falhas.push(`${alvo} pg${pg}: ${e.message.slice(0, 80)}`); break; }
        }
        for (const c of daqui) {
          const k = c.link.match(/id-(\d+)/)?.[1] || c.link;
          if (!achados.has(k)) achados.set(k, { card: c, tipo, cidade_slug: cid, bairro_slug: alvo.split('/').slice(-2)[0], comparaveis: [] });
          const a = achados.get(k);
          const vistos = new Set(a.comparaveis.map(x => x.link));
          comps.filter(x => !vistos.has(x.link)).forEach(x => a.comparaveis.push(x));
        }
        console.log(`${tipo} ${alvo.replace(BASE, '')}: ${daqui.length} leilão, ${comps.length} comparáveis`);
      }
    }
  }
  const out = [];
  for (const [k, a] of achados) {
    try {
      await abrir(a.card.link);
      const foto = await p.$eval('meta[property="og:image"]', m => m.content).catch(() => null);
      let t = await p.innerText('main').catch(() => p.innerText('body'));
      t = t.split('{\n  "@context"')[0];
      const d = lerDetalhe(t, a.card.link, foto);
      if (!d.preco) d.preco = a.card.preco;
      if (!d.quartos) d.quartos = a.card.quartos;
      const tit = a.card.titulo.match(/(Casa|Apartamento|Sobrado|Terreno|Cobertura)[^—|]*? no ([^,]+), ([^-]+) - (PR|SC)/);
      out.push({ chave: k, fonte: 'chavesnamao', uf: a.cidade_slug.slice(0, 2).toUpperCase(), tipo: a.tipo === 'casas' ? 'Casa' : 'Apartamento',
        cidade: tit ? tit[3].trim() : '', bairro: tit ? tit[2].trim() : a.bairro_slug, titulo: a.card.titulo,
        ...d, comparaveis: a.comparaveis.slice(0, 80) });
    } catch (e) { falhas.push(`${a.card.link}: ${e.message.slice(0, 80)}`); }
  }
  fs.mkdirSync(require('path').dirname(saida), { recursive: true });
  fs.writeFileSync(saida, JSON.stringify({ coletado_em: new Date().toISOString(), cidades, imoveis: out, falhas }, null, 1));
  console.log(`OK: ${out.length} imóveis de leilão; ${falhas.length} falhas -> ${saida}`);
  await b.close();
})();
