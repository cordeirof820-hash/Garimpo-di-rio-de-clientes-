// Coletor da Topo Leilões (Curitiba): judiciais, extrajudiciais e venda direta.
// O site é um app em JS e bloqueia chamadas diretas; por isso o robô abre as páginas
// como um visitante e só lê os dados que o próprio site carrega (sem login, sem captcha).
//
// Uso: node robo/topo.js <saida.json> PR:curitiba PR:matinhos SC:joinville ...
//   (cidade sem acento, minúscula; a saída é uma lista no formato do leiloeiros.py)
const { chromium } = require('playwright');
const fs = require('fs');

const BASE = 'https://topoleiloes.com.br';
const norm = s => (s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().trim();

function tipoDe(t) {
  const s = norm(t);
  if (/parte ideal|fracao ideal|direitos|terreno|lote de terras|imovel rural|box|vaga de garagem|sala comercial|galpao|barracao/.test(s.split(' - ')[0])) return null;
  if (/apartamento|\bapto\b|cobertura/.test(s)) return 'Apartamento';
  if (/casa|sobrado|residencia|residencial|edificacao|alvenaria/.test(s)) return 'Casa';
  return null;
}

function semHtml(h) { return (h || '').replace(/<[^>]+>/g, ' ').replace(/&nbsp;/g, ' ').replace(/\s+/g, ' ').trim(); }
function numBR(s) { return s ? parseFloat(s.replace(/\./g, '').replace(',', '.')) : null; }

(async () => {
  const [saida, ...alvos] = process.argv.slice(2);
  const alvo = new Set(alvos.map(a => { const [uf, c] = a.split(':'); return uf.toUpperCase() + '|' + norm(c.replace(/-/g, ' ')); }));
  const ufs = new Set([...alvo].map(a => a.split('|')[0]));
  const naCidade = loc => loc && alvo.has((loc.uf || '').toUpperCase() + '|' + norm(loc.city));

  const b = await chromium.launch(process.env.HTTPS_PROXY ? { proxy: { server: process.env.HTTPS_PROXY } } : {});
  const p = await b.newPage({ userAgent: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36' });
  await p.route(/r2\.dev|\.(png|jpe?g|webp|gif|svg|mp3|woff2?)(\?|$)|cloudflareinsights|challenges\.cloudflare|google|facebook/, r => r.abort());
  // abre a página e devolve a resposta da operação GraphQL que o próprio site pediu
  const ler = async (url, op) => {
    let dado = null;
    const h = async r => {
      if (!/\/go\/graphql/.test(r.url())) return;
      if (!(r.request().postData() || '').includes(`"operationName":"${op}"`)) return;
      try { dado = JSON.parse(await r.text()).data; } catch (e) { /* ignora */ }
    };
    p.on('response', h);
    try { await p.goto(url, { timeout: 60000, waitUntil: 'networkidle' }); } catch (e) { /* segue com o que veio */ }
    await p.waitForTimeout(800);
    p.off('response', h);
    return dado;
  };

  // 1) leilões abertos: judiciais, extrajudiciais e venda direta
  const leiloes = new Map();
  for (const [pag, op, campo] of [['judiciais', 'LeiloesPorTipo', 'leiloesPorTipo'], ['extra', 'LeiloesPorTipo', 'leiloesPorTipo'],
                                  ['venda-direta', 'VendaDireta', 'vendaDireta']]) {
    for (let n = 1; n <= 60; n++) {
      const d = await ler(`${BASE}/${pag}${n > 1 ? '?page=' + n : ''}`, op);
      const x = d && d[campo];
      if (!x || !x.items || !x.items.length) break;
      x.items.forEach(l => leiloes.set(l.id, l));
      if (!x.pagination || !x.pagination.hasMore) break;
    }
    console.error(`${pag}: ${leiloes.size} leilões até aqui`);
  }

  // 2) lotes nas cidades dos clientes
  const lotes = [];
  for (const l of leiloes.values()) {
    if (!l.location || !ufs.has((l.location.uf || '').toUpperCase())) continue;
    if ((l.lotesCount || 0) <= 1) {
      if (l.primaryLote && naCidade(l.primaryLote.location || l.location)) lotes.push({ lote: l.primaryLote, leilao: l });
      continue;
    }
    for (let n = 1; n <= 10; n++) {
      const d = await ler(`${BASE}/leilao/${l.id}/${l.slug}${n > 1 ? '?page=' + n : ''}`, 'LeilaoPage');
      const its = d && d.leilaoEntity && d.leilaoEntity.lotes && d.leilaoEntity.lotes.items;
      if (!its || !its.length) break;
      its.filter(x => naCidade(x.location || l.location)).forEach(x => lotes.push({ lote: x, leilao: l }));
      if (its.length < 16) break;
    }
  }
  console.error(`lotes nas cidades: ${lotes.length}`);
  if (process.env.TOPO_DEBUG) lotes.forEach(({ lote }) => console.error('  ', lote.status, lote.titulo));

  // 3) detalhe de cada casa/apartamento
  const out = [];
  for (const { lote, leilao } of lotes) {
    if (lote.status && lote.status !== 'ATIVO') continue;
    if (!tipoDe(lote.titulo) && !/im[oó]vel/i.test(lote.titulo)) continue;
    const d = await ler(`${BASE}/lote/${lote.id}/${lote.slug}`, 'LoteDetail');
    const x = d && d.lote;
    if (!x) continue;
    const desc = semHtml(x.descricao || x.descriptionHtml);
    const tipo = tipoDe(x.titulo) || (/im[oó]vel/i.test(x.titulo)
      ? (/apartamento/i.test(desc) ? 'Apartamento' : (/casa|alvenaria|resid[êe]ncia|sobrado|edifica/i.test(desc) ? 'Casa' : null)) : null);
    if (!tipo) continue;
    const pr = (x.pracasContext || []).filter(c => !c.realizado && c.valor > 0);
    if (!pr.length) continue;
    const ativa = pr.find(c => c.ativa) || pr[pr.length - 1];
    const s = norm(desc);
    const constr = desc.match(/(?:constru[íi]da|edifica[çc][ãa]o|alvenaria|casa|resid[êe]ncia)[^.;]{0,80}?([\d.]+(?:,\d+)?) ?m²/i);
    const priv = desc.match(/[áa]rea (?:privativa|[úu]til)[^.;]{0,30}?([\d.]+(?:,\d+)?) ?m²/i);
    const terr = desc.match(/[áa]rea (?:total )?(?:de )?(?:terreno )?(?:de )?([\d.]+(?:,\d+)?) ?m²/i);
    const q = s.match(/(\d) (?:quartos?|dormitorios?)/);
    const partes = x.titulo.split(' - ').map(t => t.trim());
    // cidade/UF: o fim do título ("... - Ponta Grossa/PR") é o dado mais confiável
    const fim = x.titulo.match(/([^-–]+)\/(PR|SC|SP|RS)\s*$/);
    const loc = fim ? { city: fim[1].trim(), uf: fim[2] } : (lote.location || leilao.location);
    if (!naCidade(loc)) continue;
    const judicial = (leilao.tipo === 'JUDICIAL') || !!(x.processo && /vara|ju[ií]zo|tribunal/i.test(x.processo.vara || ''));
    out.push({
      chave: 'topo-' + x.id, uf: (loc.uf || '').toUpperCase(), fonte: 'Topo Leilões',
      vendedor: 'Topo Leilões' + (leilao.comitente ? ' · ' + leilao.comitente.nome : ''),
      tipo, cidade: loc.city, bairro: partes.length >= 3 && !/^(rua|r\.|av|avenida|rodovia|estrada|travessa|al\.|alameda)\b|,/i.test(partes[partes.length - 2]) ? partes[partes.length - 2] : '',
      titulo: x.titulo, endereco: partes.slice(1, -1).join(' - '),
      modalidade: (leilao.modalidade === 'VENDA_DIRETA' ? 'Venda direta ' : 'Leilão ') + (judicial ? 'Judicial' : 'Extrajudicial'),
      preco: Math.min(...pr.map(c => c.valor)), avaliacao: x.avaliacao || null,
      data_leilao: pr.map(c => `${c.label}: ${c.date}`).join('; '),
      area: numBR((priv || constr || [])[1]), area_maior: numBR((terr || [])[1]),
      quartos: q ? +q[1] : null, vagas: null,
      regra_condominio: /condom/.test(s) ? 'condomínio: conferir no edital' : '',
      gravame: false,
      ocupado: /desocupad/.test(s) ? false : (/ocupad/.test(s) ? true : null),
      parcelamento: !!(x.forms && x.forms.showParcelamento),
      processo: x.processo ? `${x.processo.numero} · ${x.processo.vara}` : null,
      comissao: x.comissaoText || null,
      descricao: desc.slice(0, 350), foto: x.coverImageUrl || lote.coverImageUrl || null,
      link: `${BASE}/lote/${x.id}/${x.slug}`, link_caixa: null, id_caixa: null, comparaveis: [],
    });
  }
  fs.writeFileSync(saida, JSON.stringify(out, null, 1));
  console.error(`OK: ${out.length} casas/apartamentos da Topo -> ${saida}`);
  await b.close();
})();
