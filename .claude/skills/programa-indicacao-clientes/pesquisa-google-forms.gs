/**
 * Pesquisa de recompensa por indicação - Fernanda Cordeiro Advocacia
 * Como usar: script.google.com > Novo projeto > colar > Salvar > Executar "criarPesquisaIndicacao".
 */
const OPCOES = [
  'Um fim de semana em hotel próximo de Curitiba, com pensão completa, para mim e um acompanhante',
  'R$ 1.500 em dinheiro',
  'Crédito de R$ 2.500 de desconto em honorários para usar em qualquer serviço do escritório (para mim ou um familiar)'
];

function criarPesquisaIndicacao() {
  const form = FormApp.create('Fernanda Cordeiro Advocacia | Pesquisa rápida');
  form.setDescription(
    'Obrigada por confiar no escritório! Queremos saber qual forma de agradecimento faz mais sentido ' +
    'para você caso indique alguém que contrate assessoria em leilão, usucapião, inventário ou distrato imobiliário (rescisão de contrato de imóvel adquirido na planta). Leva 1 minuto.'
  );
  form.setCollectEmail(false);
  form.setProgressBar(false);
  form.setConfirmationMessage('Obrigada pela resposta! 💛');

  form.addTextItem().setTitle('Seu nome').setRequired(true);

  form.addMultipleChoiceItem()
    .setTitle('Se você indicasse alguém e essa pessoa contratasse assessoria em leilão, usucapião, inventário ou distrato imobiliário (rescisão de contrato de imóvel adquirido na planta), o que você gostaria de ganhar?')
    .setHelpText('Válido para indicações que contratarem assessoria em leilão, usucapião, inventário ou distrato imobiliário (rescisão de contrato de imóvel adquirido na planta). A recompensa é entregue depois que o escritório receber os honorários do indicado; nos casos com honorários de êxito, só após o êxito e o recebimento.')
    .setChoiceValues(OPCOES)
    .showOtherOption(true) // vira a opção "Outro" com campo para escrever
    .setRequired(true);

  form.addMultipleChoiceItem()
    .setTitle('Hoje você conhece alguém que precise de ajuda com leilão de imóvel, usucapião, inventário, distrato de imóvel na planta ou isenção de IR por doença grave?')
    .setChoiceValues(['Sim', 'Talvez', 'Não no momento'])
    .setRequired(false);

  form.addTextItem()
    .setTitle('Se sim ou talvez, quem? (opcional)');

  form.addCheckboxItem()
    .setTitle('Privacidade (LGPD)')
    .setChoiceValues(['Autorizo o uso destas respostas apenas para organização interna do escritório.'])
    .setRequired(true);

  Logger.log('Link para enviar aos clientes: ' + form.getPublishedUrl());
  Logger.log('Link para editar: ' + form.getEditUrl());
}
