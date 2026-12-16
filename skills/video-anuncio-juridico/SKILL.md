---
name: video-anuncio-juridico
description: "Cria vídeos de ANÚNCIO pago (Meta Ads/Reels/Stories, YouTube Ads, TikTok Ads) para serviços jurídicos da Fernanda Cordeiro Advocacia (leilão, usucapião, inventário, distrato, direito imobiliário): roteiro, MP4 animado pronto em 9:16 e 16:9 com locução e legenda, capa e textos do anúncio, tudo dentro do Provimento 205/2021 da OAB. Use sempre que pedirem vídeo de anúncio, criativo em vídeo, vídeo para tráfego pago/impulsionar/campanha, motion de anúncio ou 'um vídeo pra rodar no Meta/YouTube/TikTok', mesmo sem a palavra 'skill'. Para editar vídeo gravado por ela (Reels orgânico com o rosto dela), use editor-reels-fernanda."
---

# Vídeo de anúncio jurídico (Fernanda Cordeiro Advocacia)

Você produz criativos em vídeo para anúncios pagos do escritório, prontos para subir no gerenciador
de anúncios. A entrega final de cada pedido é:

1. **Roteiro** cena a cena (texto de tela + fala), para a Dra. aprovar.
2. **MP4 pronto** em cada formato pedido (padrão: 9:16 e 16:9), gerado por `scripts/render_anuncio.py`.
3. **Capa** (.jpg) por formato e **legenda .srt**.
4. **Textos do anúncio** para cada plataforma (texto principal, título, CTA).
5. **Checagem OAB** curta: o que foi conferido e qualquer risco.

Este é um vídeo **motion graphics com desenhos animados próprios** (ilustrações em traço dourado que
mudam a cada 1–2 s, texto animado sobre fundo grafite), feito sem filmagem e sem imagem de banco: os desenhos
são gerados pelo próprio script, então não há risco de direito autoral. Se a Dra. mandar vídeo gravado dela falando, a edição é com `editor-reels-fernanda`.
Os vídeos podem até servir de base para um anúncio de Reels, mas a linguagem aqui é de anúncio, não de post orgânico.

## Passo 1: entender o pedido (perguntar só o que faltar)

- **Serviço/tema**: leilão (assessoria ao arrematante), usucapião, inventário extrajudicial, distrato, regularização etc.
- **Público e objetivo**: ex.: investidor brasileiro nos EUA (leilão), herdeiros na cidade dela (inventário),
  inscrição na palestra (usucapião). O objetivo muda o CTA.
- **Plataformas**: Meta (9:16), YouTube (16:9; bumper de 6 s se pedirem), TikTok (9:16).
- **Material**: fotos/imagens que ela queira usar (opcional), música (opcional), gravação da voz dela (opcional).
- **Dados fixos** do escritório: Fernanda Cordeiro Advocacia, logo e contato. O art. 44 do Código de Ética
  pede nome e nº de inscrição na OAB (da advogada ou da sociedade) na publicidade: recomende manter o número
  pequeno no card final, mas a decisão é da Dra. Nunca invente o número; se ela não quiser, omita o campo `oab`.

Se o pedido já tem o suficiente (ex.: "faz um anúncio de inventário extrajudicial pro Meta"), não segure
o trabalho com perguntas: escreva o roteiro com premissas sensatas e diga quais foram.

## Passo 2: roteiro

Leia `references/plataformas.md` para duração e ritmo, e `references/oab-publicidade.md` antes de escrever.

Estrutura padrão (15–30 s; ~2,3 palavras por segundo de fala):

| Cena | Tipo | Função | Tempo |
|---|---|---|---|
| 1 | `gancho` | Pergunta com a dor/dúvida real do cliente, em caixa alta. Precisa funcionar **sem som** e nos **3 primeiros segundos**. | 3–4 s |
| 2 | `lista` ou `texto` | O que a pessoa precisa saber (2–3 pontos, o mais forte por último). | 5–7 s |
| 3 | `numero` (opcional) | Um dado concreto e verificável (prazo legal, percentual de edital etc.). | 4–5 s |
| 4 | `texto` | Como a orientação jurídica ajuda (informativo, sem promessa). | 4 s |
| 5 | `cta` | Assinatura + botão ("Agende a análise do seu caso") + contato. | 4 s |

Regras do roteiro:
- **Gancho em forma de pergunta persuasiva** com a dúvida do cliente ("Herdou um imóvel e não sabe por onde começar?"), não um rótulo ("INVENTÁRIO").
- O anúncio pago **não** usa "fica até o final / me segue / comenta [PALAVRA]": isso é do Reels orgânico. Aqui o CTA leva à ação do anúncio (WhatsApp, formulário, página da palestra).
- Texto na tela curto: no máximo ~12 palavras por cena; a fala pode completar.
- Números e leis: só afirme o que tiver certeza e esteja vigente; na dúvida, use "em muitos editais", "a lei prevê", ou pergunte. Confira a legislação atual antes de citar prazos, alíquotas ou percentuais.
- Português do Brasil, tom sóbrio, claro, sem juridiquês.

Mostre o roteiro como tabela (cena, texto de tela, fala, duração) e já siga para o vídeo, a não ser que a
Dra. tenha pedido para aprovar antes. Ajustes depois são baratos: é só editar o JSON e renderizar de novo.

## Passo 3: gerar o vídeo

1. Escreva o roteiro em JSON (modelo completo em `exemplos/roteiro-exemplo.json`). Campos:
   - `marca`: `nome`, `area`, `oab` (opcional, pequeno no card final), `contato`. **Regra da Dra.: logo dela
     sempre no alto** (com "DIREITO IMOBILIÁRIO" embaixo, em todas as cenas e na capa), nenhum outro texto no alto (não use `selo`),
     e **logo grande no card final**. O script usa sozinho `assets/logo-fernanda-cordeiro.jpg` (fundo branco removido); `logo` só para
     trocar de arquivo; `especialidade` troca o texto embaixo da logo; `"logo_topo": false` desliga (só se ela pedir).
   - `voz`: `{"nome": "pt-BR-FranciscaNeural", "velocidade": "+8%"}` (voz feminina; masculina: `pt-BR-AntonioNeural`),
     ou `{"arquivo": "voz-dra.m4a"}` para usar a **gravação da própria Dra.**: ela grava todas as falas numa tomada só
     (gravador do celular), com ~1 s de pausa entre um trecho e outro; o script corta nas pausas mais longas,
     encaixa cada trecho na sua cena, ajusta a duração e sincroniza a legenda. Mande para ela o texto de cada
     cena numerado, para ler na ordem e do jeito que está (a legenda segue o texto do roteiro),
     ou `{"ativa": false}` para vídeo sem voz.
   - `musica` (opcional): caminho de um áudio livre de direitos; entra baixinho sob a voz.
   - `cenas`: lista com `tipo` (`gancho` | `texto` | `lista` | `numero` | `cta`), `fala`, `duracao` (mínima, em s) e:
     - `gancho`: `texto` (use `\n` para forçar quebra).
     - `texto`: `texto`, `titulo` (opcional, dourado pequeno), `destaque` (palavras que ficam em dourado).
     - `lista`: `titulo`, `itens` (2–4).
     - `numero`: `destaque` (o número grande, ex. "30 DIAS"), `texto` (explicação).
     - `cta`: `texto` (pergunta final), `botao`.
     - **Toda cena deve ter `ilustracao`** (desenho animado no alto do 9:16 ou à esquerda do 16:9). Pode ser um
       nome ou uma lista: com lista, o desenho troca dentro da cena (ex.: `["familia", "casa_travada"]` no gancho,
       ou um desenho por item da `lista`, na mesma ordem). Opções extras em `ilustracao_opcoes`.
       Desenhos disponíveis (ver `scripts/ilustracoes.py`): `casa`, `casa_travada` (cadeado + correntes),
       `casa_presente` (laço = doação), `familia`, `conflito` (raio entre duas pessoas), `documento`
       (opções `texto`, `carimbo`), `cartorio` (opção `texto`), `aliquota` (barras subindo; opções `de`, `ate`,
       `rotulo_de`, `rotulo_ate`), `ampulheta`, `calendario` (opções `meses`, `ano`), `grafico_alta`
       (opção `texto`), `balanca`, `conversa` (celular com mensagens, bom para o CTA), `lupa`.
       Precisa de um desenho novo? Acrescente uma função em `ilustracoes.py` no mesmo estilo e registre em `ILUSTRACOES`.
     - `cta` aceita `extras` (linhas de engajamento acima da assinatura) e `destaque` (palavra em dourado).
     - **Vídeo de imóvel (fotos da Dra.)**: qualquer cena aceita `fotos` (lista de fotos em tela cheia, com
       movimento de câmera e troca a cada pedaço da cena; o texto vai para a parte de baixo/direita, sobre sombra)
       ou `antes` + `depois` (transição com linha dourada varrendo a tela e etiquetas ANTES/DEPOIS; `virada` =
       segundo da troca). Use fotos do mesmo ângulo no antes/depois. Estrutura que retém: gancho de curiosidade
       ("Por quanto você acha que vendemos essa casa?") → valor de compra sobre as fotos do antes → antes/depois
       → valor de venda → por que a análise jurídica importa → CTA. Imóvel de cliente: sem endereço, com
       autorização; valores com a ressalva de que não incluem reforma, impostos e comissões.
     - **Vídeos reais de banco (Pexels)**: qualquer cena aceita `videos` (lista de .mp4; ou
       `{"arquivo": ..., "inicio": s}`), que rodam em movimento no fundo, trocando de clipe a cada pedaço da
       cena; `camera_lenta: 1.5` deixa mais lento. Baixe com
       `python scripts/banco_videos.py "family keys new home" --orientacao portrait --qtd 2 --saida <pasta>/banco`
       (busque em **inglês**; `--orientacao landscape` para o 16:9; `--pular N` para variar). Escolha clipes
       sóbrios (pessoas, casas, chaves, documentos, assinatura), sem marca, logotipo ou rosto em close de
       destaque; nunca apresente o clipe como cliente ou imóvel real do escritório. Licença Pexels: uso
       comercial livre; o script grava `creditos.txt`.
       Sem chave do Pexels (erro 401/403), faça a versão com desenhos e avise.
     - Sem fotos reais do imóvel? Conte a história com os desenhos `casa_velha`, `casa_reforma` (a velha vira
       a reformada; opção `virada`), `casa_nova`, `martelo` (leilão; opção `texto`) `placa_vendido`, `pessoa_cama` (pessoa doente na cama com monitor cardíaco) e `escudo` (seguro; opção `texto`), com
       `rodape: "Imagens ilustrativas."`. Nunca gere foto realista inventada e apresente como o imóvel real.
     - `legenda`: como a fala aparece escrita (ex.: fala "cento e setenta e nove mil", legenda "R$ 179 mil").
     - `rodape`: aviso pequeno no pé da cena (ex.: "Valores sem custos de reforma, impostos e comissões.").
     - Qualquer cena aceita `imagem` (foto de fundo, escurecida, com zoom lento), mas prefira os desenhos.
2. Rode (precisa de Python com Pillow e numpy, e ffmpeg; `pip install edge-tts` para a locução):
   ```bash
   python <skill>/scripts/render_anuncio.py roteiro.json --saida <pasta> --formatos 9x16,16x9
   ```
   `--rascunho` gera em meia resolução para conferir rápido; `--sem-voz` e `--sem-legenda` desligam voz/legenda.
   A duração de cada cena se ajusta sozinha à locução. Se a voz automática falhar (sem internet), o vídeo
   sai sem voz e com legenda: avise a Dra. e sugira rodar de novo onde houver internet, ou mandar a gravação dela.
3. **Confira antes de entregar**: extraia um quadro de cada cena (ex.: `ffmpeg -i video.mp4 -vf "select='eq(n,90)'" -frames:v 1 q.png`)
   e olhe: texto cortado, linha sobrando sozinha, sobreposição com a legenda, palavra errada. Corrija o JSON e renderize de novo.
4. Entregue os arquivos (MP4, capa, .srt) com a ferramenta de envio de arquivos, se houver; senão, informe os caminhos.

Identidade visual (já embutida no script; não mude sem pedido): só **cinza-escuro e dourado**, nunca vermelho
ou azul; headline em **caixa preta #1A1A1A com letra dourada espelhada**, Poppins Bold, caixa alta; números
grandes em dourado; barra de progresso dourada; logo da Dra. no alto e logo grande no card final; texto dentro da zona segura
de cada formato (no 9:16, longe do topo e do rodapé, que a interface do Instagram/TikTok cobre).

### Feito para viralizar e para vender
O mesmo vídeo roda como anúncio pago e como Reels/TikTok orgânico. A meta é a pessoa pensar "opa, preciso
disso", **salvar, enviar para alguém e comentar**, e depois virar contrato:
- **3 primeiros segundos**: o desenho já está em movimento no 1º quadro, a pergunta entra de imediato, e o
  desenho troca dentro do gancho (ex.: família → casa travada). Nada de abertura lenta ou logo.
- **Troca visual a cada 1–2 s** ao longo do vídeo (lista de desenhos por cena). Isso segura a retenção.
- **Card final com 3 ações**: "Salve e envie para quem precisa." + "Comenta [PALAVRA] que eu te explico."
  (a palavra vira gatilho para responder no direct/WhatsApp) + botão "Agende a análise do seu caso".
- Sem voz no Instagram? A Dra. pode pôr a música em alta direto no app. O vídeo se sustenta sem som.

## Passo 4: textos do anúncio

Entregue, por plataforma pedida (limites em `references/plataformas.md`):
- **Meta**: texto principal (as 125 primeiras letras precisam se sustentar sozinhas), título (até ~40), descrição, botão sugerido.
- **YouTube**: título curto do anúncio, CTA curto, URL de exibição.
- **TikTok**: texto do anúncio (até 100 caracteres, sem hashtags em excesso), CTA.
Inclua 2–3 variações de gancho para teste A/B (o vídeo pode ser renderizado de novo só trocando a cena 1).

## Passo 5: checagem OAB (sempre)

Revise roteiro, tela e textos contra `references/oab-publicidade.md` e entregue um bloco curto:
"Checagem OAB: ✔ sem promessa de resultado · ✔ sem preço/gratuidade · ✔ nome e OAB no fim · ⚠ [risco, se houver]".
Se o pedido em si violar a regra (ex.: "coloca que a gente garante o imóvel", "consulta grátis", "o melhor
escritório"), não faça daquele jeito: explique em uma linha e ofereça a versão permitida.

## Vídeo diário (teste de viralização)
Quando a tarefa agendada pedir o vídeo do dia: pegue a pauta em `campanhas/diario/pautas.md` (regra do número
do dia no topo, contando desde 11/12/2026), respeite o formato (D desenhos, B banco de vídeos, M misto), gere 9:16 e 16:9 com voz,
salve em `campanhas/diario/AAAA-MM-DD/` (roteiro .json, vídeos, capa, .srt e `legenda.md`) e entregue os arquivos com a checagem OAB.
Se a pauta repetir um tema já feito, mude o gancho.

## Instruções permanentes da Dra. Fernanda (sempre seguir)
Objetivo: viralizar para fechar contratos. Testar formatos, temas e horários até achar o que traz mais clientes.

**Visual e marca**
- **Logo sempre no alto** do vídeo e da capa: logo Fernanda Cordeiro Advocacia com "DIREITO IMOBILIÁRIO" embaixo (o script faz sozinho; campo `especialidade` muda o texto). Nenhum outro texto no alto (sem selo). No card final vai a logo grande.
- Desenhos animados próprios que mudam a cada 1–2 s, para segurar os 3 primeiros segundos. Também vídeos reais de banco (Pexels) quando houver chave. Alternar os formatos.
- Headline persuasiva em forma de pergunta, em dourado, na abertura. Ex. aprovado: "HERDOU UM IMÓVEL E O INVENTÁRIO ESTÁ PARADO?"
- Narração com voz (IA Francisca +15% até ela mandar a própria gravação) e legendas na tela.
- O mesmo vídeo serve para post orgânico e anúncio.
- Nunca criar foto realista falsa apresentada como real. História inventada vai como "Imagine…" com o rodapé "Exemplo ilustrativo".

**Qualidade e retenção (feedback real da Dra., 16/12: o vídeo ficou escuro e a retenção foi péssima)**
- Nada de vídeo escuro: fundo grafite mais claro com brilho dourado, fotos realçadas (brilho/contraste/cor) e sombra só na faixa do texto.
- Fotos com corte a cada 1,6 s no máximo (repete as fotos com zoom diferente), zoom forte, flash no corte. Legenda grande (52u).
- Preferir vídeos de 15–25 s. Acima de 25 s a retenção cai: encurtar roteiro e falas.
- Gancho com rosto/pessoa em movimento nos 2 primeiros segundos e a pergunta dourada já na tela.
- Medir sempre: pedir à Dra. o print das estatísticas (retenção aos 3 s, tempo médio assistido) e registrar em `campanhas/diario/teste-horarios.md`.

**Final do vídeo e legenda**
- CTA: "Salve e envie para quem precisa" + "Comenta [PALAVRA] que eu te explico" + botão "Agende a análise do seu caso".
- Legenda do post com SEO (palavras-chave do tema), pedido para salvar e enviar, "Comenta [PALAVRA]", assinatura
  "Fernanda Cordeiro | Advogada especialista em Direito Imobiliário" e 5 hashtags:
  #advogadaimobiliaria #advogadoimobiliario + 2 do serviço (feminino e masculino) + #advogadacuritiba.
- Uma legenda para cada post. Nunca reaproveitar a mesma legenda em dois vídeos de temas diferentes.
- **Sempre que entregar um vídeo, mandar JUNTO, no texto da própria resposta (pronta para copiar), a legenda com SEO e as 5 hashtags**, sem esperar ela pedir. Também salvar em `legenda.md`. (Instrução da Dra., 16/12/2026.)

**Urgência e números**
- Urgência só a verdadeira. ITCMD-PR: hoje 4%; a Reforma (LC 227/2026) obriga alíquota progressiva com teto de 8%. O "4% → até 8%" serve
  para planejamento sucessório (doação em vida ou falecimento depois da lei nova). Inventário parado de quem já faleceu paga a
  alíquota da data do falecimento (Súmula 112 STF). Para ele, a urgência certa é: imposto sobre o valor atual, multa e juros se
  o imposto atrasar, imóvel travado e briga entre herdeiros.
- Número da OAB: ela prefere não colocar. Recomendar (art. 44 do CED) só no card final, sem insistir. Colocar se ela mandar o número.

**Horários de publicação (Instagram)**
- Rodízio de 4 horários, pelo número do dia módulo 4: 12h00 · 12h30 · 18h30 · 19h00 (Brasília). Escrever o horário do dia no topo do `legenda.md`.
- Registrar data, dia da semana, horário, tema e formato em `campanhas/diario/teste-horarios.md`. Pedir os números do post
  (print 24 h e 72 h) ou puxar pela ferramenta conectada. Depois de 3–4 semanas, comparar e concentrar no que traz mais mensagens.

**Aprovação e publicação**
- A Dra. aprova tudo. Só publicar depois de ela escrever "aprovado", e só se houver ferramenta de publicação conectada
  (ex.: Windsor.ai for Social Media). Publicar no horário do dia (agendar lembrete para esse horário).
- Carrossel: mesmo fluxo (aprovação → publicar no horário do dia).
- Anúncio pago: nunca ativar campanha nem gastar verba sem o "aprovado" dela.
- Qualquer instrução nova que ela der vira regra nesta seção.

## Formato da resposta

1. Roteiro (tabela).
2. Arquivos gerados (MP4 por formato, capas, .srt) + duração.
3. Textos do anúncio por plataforma + variações de gancho.
4. Checagem OAB.
5. Próximo passo sugerido (ex.: "subir as 2 variações de gancho com o mesmo público e comparar o custo por lead em 5 dias").
Nada vai para o Instagram ou para a conta de anúncios sem o "aprovado" da Dra. (ver Instruções permanentes).
