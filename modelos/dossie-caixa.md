# Modelo de dossiê — imóvel da CAIXA (extrajudicial) — referência: "VIABILIDADE ARAUCÁRIA"

Timbrado em todas as páginas (modelos/logo.png no topo, modelos/rodape.png no rodapé).
Fonte serifada, títulos sublinhados em negrito. Ordem fixa:

1. **IMÓVEL <CIDADE>:** foto da galeria da Caixa.
2. **ENDEREÇO:** completo, com CEP.
3. **<MODALIDADE> (ex.: LEILÃO SFI):** leiloeiro(a), data e hora do 1º e do 2º leilão.
4. **Print do card do anúncio da Caixa** (avaliação, mínimos, matrícula, comarca, ofício,
   inscrição imobiliária, formas de pagamento, regras de condomínio e tributos).
5. **ANTIGO PROPRIETÁRIO:** nome e CPF conforme a matrícula (casal: os dois).
6. **PROCESSOS:** JUSTIÇA ESTADUAL — cada processo: número, partes, do que trata e situação
   (extinto, acordo homologado, em andamento). JUSTIÇA FEDERAL — idem, ou "Não tem processos".
7. **IPTU + TAXA DE LIXO:** valores (e condomínio, se houver).
8. **IMÓVEIS PARA COMPARAR:** 3 anúncios da mesma região: fotos, valor, área, características, link.

O robô gera o rascunho (robo/dossie.py) com 1–4 preenchidos e 5–8 em "A APURAR".
O fechamento é com a skill `viabilidade-leilao-cliente` (planilha da Caixa + PDF final).
