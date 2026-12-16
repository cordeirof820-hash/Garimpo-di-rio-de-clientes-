# Regras de estilo dos relatórios (instruções da Dra. Fernanda)

1. Depois de dois-pontos, sempre letra maiúscula. Os geradores de PDF (radar.py, dossie.py)
   aplicam isso sozinhos com a função `maiuscula_apos_dois_pontos`.
2. Relatório enviado é relatório pronto: nada de "a completar", "A APURAR", "____" ou
   seção de pendências. Dado faltante se pede antes; inexistente se declara inexistente.
3. Execução fiscal tramita na Justiça Estadual: a consulta é nossa; se não há, escrever que não há.
4. Timbrado só quando a Dra. disser que é do escritório.
5. A lista crua (CSV) é ferramenta interna; ao cliente vai o Radar com foto, data do leilão e
   pré-viabilidade.
6. ROI mínimo do escritório: 30%. Imóvel abaixo disso nunca vai para o cliente (nem como
   "acompanhar"). Cliente pode exigir mais (Rozemir e Claudinei: 35%).
7. VALOR DE VENDA (regra da Dra., vale para radar, pré-viabilidade e viabilidade/planilha):
   pesquisar anúncios do MESMO BAIRRO, MESMO TIPO e MESMA METRAGEM e considerar sempre um
   valor ABAIXO do que está sendo anunciado (margem de segurança do leilão). No robô:
   1º quartil (P25) do R$/m² dos anúncios comparáveis × área, e na conta ainda sai 10%
   (desconto de venda rápida). Teto: 2x o preço da Caixa. Na planilha de viabilidade, nunca
   lançar o valor médio de anúncio como valor de venda.
8. Reforma: casa simples (até 90 m² construídos) = R$ 5 mil. Casa maior ou apartamento: R$ 20 mil (perfil do cliente).

9. Abaixo de 30% de ROI o imóvel não aparece em nada: nem no relatório, nem na mensagem para a Dra.
   (nada de "o que chegou mais perto"). Se nenhum passou, escrever só que nenhum passou.

10. Comparáveis: só anúncio do MESMO bairro (o link tem que trazer o bairro; a página do portal mistura
    vizinhos), mesma metragem e MESMO PADRÃO. Casa antiga/ruim não se compara com casa nova: se o preço sair
    abaixo de 40% da estimativa, o imóvel não vai ao radar; vai para a lista interna CONFERIR_PADRAO
    (olhar a foto e comparar com as casas antigas do bairro).

11. Valor mínimo de arrematação: R$ 180 mil (a assessoria é 6% da arrematação; abaixo disso o trabalho
    não compensa). Preferência por CASAS. Vale para o radar de todos os clientes, salvo pedido da Dra.

12. Ocupação: SEMPRE considerar o imóvel ocupado na conta (desocupação no máximo R$ 4 mil + 6 meses), mesmo que o
    anúncio diga desocupado.

13. Autonomia: Não perguntar à Dra. o que as regras já resolvem. O que exige captcha ou site bloqueado para a
    nuvem (Caixa, Projudi, eproc, Prefeitura) sai num checklist pronto para a equipe; à Dra. vai só o pronto.
