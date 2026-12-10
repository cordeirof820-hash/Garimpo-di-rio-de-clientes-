---
name: garimpo-diario-clientes
description: "Garimpo diário automático de imóveis em leilão por cliente (robô sem IA, sem gasto de token): cadastrar, pausar ou ajustar clientes, ler o relatório do dia, acompanhar a meta de 3 opções viáveis por semana e mandar as melhores para a viabilidade."
---

# Garimpo diário por cliente (robô sem token)

O garimpo do dia a dia é feito pelo **robô** (`robo/garimpo.py`), um programa comum em Python que
**não usa IA e não gasta token**. Ele roda sozinho todo dia, baixa as listas públicas da Caixa
(todas as modalidades: Leilão SFI, Licitação Aberta, Venda Online, Venda Direta Online), aplica as
instruções de **cada cliente**, faz a pré-triagem de ROI e entrega o relatório (HTML + CSV por cliente,
e e-mail se ativado).

**Claude só entra em 3 momentos**, e de forma curta:
1. Cadastrar / ajustar / pausar cliente (escrever um arquivo pequeno).
2. Ler o relatório quando a Dra. pedir (ler só o CSV do cliente, nunca reprocessar tudo).
3. Mandar os imóveis escolhidos para a skill `viabilidade-leilao-cliente`.

Não refazer o garimpo "na mão" com WebSearch: isso é o que gasta token. Se o robô falhou, consertar o robô.

## Estrutura

```
clientes/_modelo.yaml          modelo comentado (ignorado pelo robô)
clientes/<cliente>.yaml        um arquivo por cliente = as instruções dele
config.yaml                    premissas de custo e e-mail (valem para todos)
robo/garimpo.py                o robô
dados/historico.json           o que já foi visto (não repete imóvel; reaparece se o preço cair)
relatorios/AAAA-MM-DD/         resumo.html + <cliente>.csv do dia
.github/workflows/...          agenda diária no GitHub (06:17, horário de Brasília)
rodar-garimpo.bat              alternativa: rodar no computador do escritório (Windows)
```

## 1. Cadastrar cliente novo

Quando a Dra. mandar um cliente novo (ou "entrou fulano, quer X"):

1. Montar o arquivo a partir de `clientes/_modelo.yaml`. Nome do arquivo: só minúsculas e hífen
   (ex.: `clientes/joao-silva.yaml`).
2. Traduzir as instruções do cliente para os campos. Obrigatórios: `nome`, `ufs`, `preco_max`.
   O que não vier, usar o padrão do modelo e **dizer em uma linha qual padrão foi usado**.
   Se faltar UF ou teto de lance, perguntar **uma vez, numa mensagem só**.
3. O que não cabe em campo (ex.: "não aceita ocupado", "quer perto do metrô") vai em `observacoes`
   e, se der para filtrar por texto, em `palavras_incluir` / `palavras_excluir`.
4. Imóvel rural 100% agrícola no Sul da BA / Norte do ES: além do arquivo, lembrar que existe a skill
   `busca-leilao-rural-sul-ba-norte-es` para fontes que não são da Caixa.
5. Salvar o arquivo no repositório do robô (commit) — a partir da próxima rodada o cliente já é garimpado.

Tipos reconhecidos na lista da Caixa: apartamento, casa, terreno, loja, sala, galpão, prédio,
imóvel rural, outros (o robô compara pelo começo da descrição).

## 2. Clientes ativos e encerrados

- Pausar / encerrar: `ativo: false` (não apagar o arquivo — o histórico continua valendo).
- Reativar: `ativo: true`.
- Mudou o perfil: editar só o campo que mudou.
- "Quais clientes estão ativos?": listar os `clientes/*.yaml` com `ativo: true` (ler só `nome` e `ativo`).

## 3. Meta: pelo menos 1 imóvel PRONTO PARA LANCE por semana, por cliente

Funil: de cada 5–6 viáveis na pré-triagem, em geral só 1 sobrevive à análise do POP
(matrícula, processos, débitos). Por isso o robô persegue **6 viáveis por semana por cliente**
(`meta_semanal`) para garantir **1 participação** (`meta_participacao`). Busca ativa e massiva:
quanto mais fontes, mais folga no funil.

### Só leiloeiro registrado na Junta Comercial
Regra do escritório: só entram lotes de **leiloeiro oficial matriculado na Junta Comercial**
(JUCEPAR no PR). A relação oficial fica em `dados/leiloeiros_junta.csv`
(colunas: nome;matricula;junta;situacao;site) e deve ser atualizada todo mês. Leiloeiro fora da
relação = não viável. Sem a relação, o relatório avisa que o registro NÃO foi conferido.

### Meta antiga (referência)

- **Viável** = passou nos filtros do cliente **e** ROI estimado ≥ `roi_min` (padrão 30%, regra do escritório).
- O robô conta as viáveis por semana (segunda a domingo) e mostra "X de 3" no relatório.
- A partir de quinta-feira, se o cliente estiver abaixo da meta, o relatório traz um **alerta**.
  Quando a Dra. pedir para resolver, sugerir **uma** mudança por vez, nesta ordem:
  1. ampliar cidades vizinhas; 2. aceitar mais um tipo; 3. subir `preco_max` até o capital do cliente;
  4. baixar `desconto_min`. Nunca baixar `roi_min` abaixo de 30 sem ordem expressa da Dra.

## 4. Ler o relatório (barato)

Ao pedido "o que saiu hoje para fulano?":
- Ler **só** `relatorios/<data>/<cliente>.csv` (as linhas com `viavel = sim` vêm primeiro).
- Responder em tabela curta: cidade/bairro, tipo/m², lance, avaliação, ROI estimado, lance máx. para 30%, link.
- Deixar claro que é **pré-triagem automática**: ROI calculado sobre a avaliação da Caixa com 10% de
  desconto de liquidez e custos padrão do `config.yaml`. Não é viabilidade.

## 5. Da pré-triagem para a viabilidade (dossiê)

Dois modelos de dossiê, conforme a modalidade (ver pasta `modelos/`):
- **Caixa / extrajudicial** → `modelos/dossie-caixa.md` (modelo "Viabilidade Araucária").
  O robô já gera sozinho, para cada imóvel viável, um **rascunho em PDF com o timbrado**
  em `relatorios/<data>/dossies/<cliente>/`: foto, endereço, leilão, dados do anúncio
  (matrícula, inscrição, FGTS, regras de condomínio e tributos). Ficam em vermelho "A APURAR":
  antigo proprietário, processos (TJPR + eproc), IPTU/lixo e comparáveis.
- **Leilão judicial** → `modelos/dossie-judicial.md` (relatório de 06/11/2026), feito com a
  skill `advogado-leilao-judicial` a partir da íntegra do processo.

### Passagem para a skill de viabilidade

Para cada imóvel que a Dra. escolher, chamar a skill **`viabilidade-leilao-cliente`** (planilha + PDF)
levando: link, nº do imóvel, dados do CSV e as `observacoes` do cliente. A análise de edital,
matrícula, processos e ocupação é feita lá (e na `advogado-leilao-judicial`), nunca aqui.
Lembrar do limite de 10 viabilidades por contrato (skill `garimpo-imoveis-leilao`).

## Alinhamento com o POP – Análise de Imóveis em Leilão (20/11/2026)

O garimpo é só a porta de entrada do POP. O robô já aplica:
- **Custos da Etapa 7** na pré-triagem: comissão 5% (venda direta = 0), assessoria 6%, ITBI sobre o
  lance (Curitiba 2,7%; demais cidades no `config.yaml`), custas/registro fixos de R$ 10.000,
  corretagem 6% e IR 15% sobre o lucro.
- **Prazo do POP**: imóvel com leilão em menos de 5 dias úteis não conta como viável (não há tempo de
  concluir a análise 3 dias úteis antes).
Tudo o que o POP manda verificar (Etapas 2 a 6: matrícula, débitos, processos, regra das 3 tentativas,
intimações/consolidação) é feito **depois**, só nos imóveis que a Dra. escolher, nas skills
`advogado-leilao-judicial` e `viabilidade-leilao-cliente`. No relatório do robô, isso aparece como
pendência, nunca como "ok".

## 6. Como o robô roda (sem token)

**Opção A — GitHub (recomendada, nada fica ligado no escritório):** repositório privado com esta pasta;
o arquivo `.github/workflows/garimpo-diario.yml` roda todo dia às 06:17 e salva o relatório no próprio
repositório. Botão "Run workflow" roda na hora. Para receber por e-mail: criar senha de app no Gmail,
cadastrar como segredo `GARIMPO_SMTP_SENHA` no repositório e pôr `email.ativo: true` no `config.yaml`.

**Opção B — computador do escritório (Windows):** instalar Python, e no Agendador de Tarefas criar uma
tarefa diária que executa `rodar-garimpo.bat`.

Se o site da Caixa bloquear o GitHub (o relatório mostra "Falhas na coleta"), usar a Opção B.

Comandos úteis:
```
python robo/garimpo.py                 # rodada normal
python robo/garimpo.py --cliente joao-silva
python robo/garimpo.py --sem-detalhe   # mais rápido, não abre a página de cada imóvel
```

## Limites do robô (dizer à Dra. quando for relevante)

- Fonte automática hoje: **Caixa** (lista pública oficial, estável). Portais de leiloeiros e leilões
  judiciais (TJ, TRF, TRT) mudam de layout e bloqueiam robôs: entram como fontes novas só quando a
  Dra. pedir, uma por vez, cada uma com seu leitor em `robo/`.
- Data do leilão, FGTS, financiamento e ocupação são lidos da página do imóvel em "melhor esforço":
  se vier "—", conferir no link.
- Nunca inventar número. ROI do robô é **estimativa**; o número que vai ao cliente sai da viabilidade.

## 7. Formato de entrega ao cliente (desde 10/12/2026)

Três degraus, para não gastar viabilidade em leilão que some:

1. **Radar semanal** (sem token): `robo/coletar_anuncios.js` coleta os imóveis de leilão/Caixa
   (via Chaves na Mão, que republica a Caixa com o número oficial) e os anúncios comuns do
   bairro; `robo/leiloeiros.py` coleta os LEILOEIROS do PR (Mega Leilões e Portal Zuk), já com
   data das praças, foto, área e ocupação, e busca comparáveis SÓ do mesmo bairro
   (`robo/comparaveis.js`); `robo/radar.py` junta tudo e gera um PDF por cliente com até 8 imóveis: foto, descrição,
   endereço + mapa, link da Caixa e do anúncio, valor de venda conservador: anúncios do mesmo bairro e
   mesma metragem, sempre ABAIXO do anunciado (P25 do R$/m² e mais 10% na conta; mínimo 6 anúncios), lance máximo para o ROI do cliente, ROI no preço, capital total e alertas.
   - Só entra imóvel PRÉ-VIÁVEL: ROI no preço atual >= mínimo do cliente e NUNCA abaixo de 30%.
   - Apartamento da Caixa: reserva de 10% da avaliação para condomínio (regra do edital);
     se o edital diz condomínio integral, alerta para consultar o TJPR.
2. **Pré-viabilidade de 1 página**: só nos imóveis que o cliente marcar (edital, matrícula,
   ocupação, 3 comparáveis, eproc/TJPR rápido) -> segue ou descarta.
3. **Viabilidade completa / dossiê**: 7 a 3 dias antes do leilão, depois de conferir que o
   leilão continua ativo.

Tarefa agendada: segunda-feira 06h47 (Brasília) roda o radar e envia os PDFs.

## 8. Regras de estilo (obrigatórias)
Ver `modelos/estilo.md`: maiúscula depois de dois-pontos; relatório sempre pronto, sem
"a completar"/"A APURAR"/pendências; timbrado só quando for do escritório.
