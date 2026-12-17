---
name: programa-indicacao-clientes
description: "Programa de indicação de clientes da Fernanda Cordeiro Advocacia: desenhar recompensas, calcular o CAC por indicação, criar pesquisa no Google Forms para clientes, controlar indicações e pagamentos, sempre checando o risco ético (EOAB art. 34, III e IV; CED art. 7º; Provimento 205/2021)."
---

# Programa de indicação de clientes

Usar quando a Dra. pedir: programa de indicação, recompensa por indicação, pesquisa com clientes
sobre prêmio, CAC de indicação, controle de quem indicou quem.

## 1. Regra ética primeiro (sempre avisar, em 2 linhas)

| Ponto | Risco |
|---|---|
| Dinheiro por cliente que **fechar** (comissão a leigo) | **Alto**: pode ser lido como agenciador remunerado (EOAB art. 34, III) e captação por terceiro (art. 34, IV; CED art. 7º) |
| Viagem/brinde de alto valor condicionado ao fechamento | **Médio/alto**: mesma lógica, só muda a forma do pagamento |
| Brinde/agradecimento modesto, **não** condicionado e **não** anunciado | Baixo |
| Crédito/desconto em honorários para o próprio cliente que indicou | Baixo/médio: não remunera terceiro, mas evitar divulgar como "oferta" |
| Doação a instituição em nome de quem indicou | Baixo |

- Nunca anunciar o programa em rede social, site ou anúncio (Provimento 205/2021: vedada mercantilização e oferta de vantagem).
- Comunicação só individual, para quem já é cliente, em tom de agradecimento — não de "campanha".
- A decisão é da Dra.; Claude aponta o risco e segue com o que ela escolher.

## Regra de validade

A recompensa só vale quando o indicado **contratar assessoria em leilão, usucapião, inventário ou distrato imobiliário (rescisão de contrato de imóvel adquirido na planta)** (tickets altos). Isenção de IR e demais serviços: agradecimento simples, sem prêmio.

**Quando pagar:** só depois que o escritório **receber** os honorários do indicado. Caso com honorários de êxito
(ex.: quitação de financiamento): só após o êxito e o recebimento; se não houver êxito, não há recompensa.
Contrato parcelado: entregar após a 1ª parcela ou ao fim, conforme a Dra. definir no controle.

## 2. Cardápio de recompensas e CAC

Preencher sempre esta tabela (valores de hotel/brinde são estimativa: cotar antes de fechar).

| Recompensa | Custo real (CAC por indicação) | Observação |
|---|---|---|
| Fim de semana em hotel perto de Curitiba, pensão completa, casal | ~R$ 1.200 a R$ 2.500 (2 diárias) | Morretes, Lapa, hotéis-fazenda da RMC; negociar pacote fixo |
| R$ 750 em dinheiro | R$ 750 | Risco ético alto |
| R$ 1.500 em dinheiro | R$ 1.500 | Risco ético alto |
| Crédito de R$ 2.500 de desconto em honorários do escritório | até R$ 2.500 que deixa de receber, sem saída de caixa (só vale se o cliente contratar de novo) | Recomendado: melhor CAC e menor risco |
| Doação de R$ 500 em nome do cliente | R$ 500 | Bom para imagem |

**CAC máximo aceitável** = ticket médio do serviço × margem × % que a Dra. aceita investir.
Referência: CAC da indicação deve ficar abaixo do CAC de anúncio pago (puxar do `agente-marketing-escritorio` / `agente-gestao-controladoria-escritorio`).

## 3. Pesquisa com clientes (Google Forms)

Arquivo pronto: `pesquisa-google-forms.gs` (nesta pasta). Passo a passo para a Dra.:
1. Abrir https://script.google.com → **Novo projeto**.
2. Apagar o que estiver lá, colar o conteúdo do arquivo, salvar.
3. Clicar em **Executar** (função `criarPesquisaIndicacao`) e autorizar com a conta do escritório.
4. Em **Execução → Registro**, copiar o link de envio e o link de edição.

Para mudar as opções: editar a lista `OPCOES` no topo do script e rodar de novo (cria um formulário novo).

Mensagem de envio (WhatsApp, individual):
> Oi, [nome]! Tudo bem? Estou organizando uma forma de agradecer os clientes que confiam no escritório
> e indicam amigos e familiares. Me ajuda respondendo 3 perguntinhas? Leva 1 minuto: [link]

Versão PDF preenchível (campos: nome, prêmio, outro qual, conhece alguém, quem): `indicacao/pesquisa-indicacao.pdf`.
Opções atuais: hotel com acompanhante | R$ 1.500 em dinheiro | crédito de R$ 2.500 de desconto em honorários | Outro (qual?).

**Formulário em uso (Infinitum):** https://crm.infinitum.app.br/public/forms/4df74503-3863-4a01-9a79-ff3000fbd150
Cada resposta vira card no POP "Pesquisa de Indicação – Clientes" (fases: 1. Respostas recebidas → 2. Indicou alguém – contatar → 3. Analisada).

## 4. Controle das indicações

Planilha (ou base Infinitum) com: data | quem indicou | indicado | serviço | fechou? | valor honorários |
recompensa escolhida | custo | data da entrega. Mensalmente: nº de indicações, taxa de fechamento,
CAC médio da indicação × CAC de anúncio.

## 5. Formato de resposta

- Tabelas e listas curtas, PT-BR.
- Sempre fechar com a tabela de CAC atualizada e o alerta ético de 1 linha.
