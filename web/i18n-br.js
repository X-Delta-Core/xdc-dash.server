/* XDC Control - (c) 2026 X Delta Core - XDC-SIG:a1663d4b79130f14 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server */
'use strict';
/* XDC Control — Português do Brasil. O painel está escrito em português europeu e quase todo o texto se entende
   no Brasil; o que muda é o vocabulário e o tratamento. Em vez de repetir milhares de frases, este ficheiro aplica
   regras de palavras e expressões, por isso o texto novo também fica coberto sem trabalho extra. */
const PtBr = (() => {
  // Expressões primeiro (acertam o género dos artigos), depois palavras soltas.
  const PHRASES = [
    ['as bases de dados', 'os bancos de dados'], ['das bases de dados', 'dos bancos de dados'], ['nas bases de dados', 'nos bancos de dados'],
    ['às bases de dados', 'aos bancos de dados'], ['novas bases de dados', 'novos bancos de dados'], ['estas bases de dados', 'estes bancos de dados'],
    ['a base de dados', 'o banco de dados'], ['da base de dados', 'do banco de dados'], ['na base de dados', 'no banco de dados'],
    ['à base de dados', 'ao banco de dados'], ['uma base de dados', 'um banco de dados'], ['nova base de dados', 'novo banco de dados'],
    ['esta base de dados', 'este banco de dados'], ['cada base de dados', 'cada banco de dados'],
    ['bases de dados', 'bancos de dados'], ['base de dados', 'banco de dados'],
    ['o ecrã', 'a tela'], ['do ecrã', 'da tela'], ['no ecrã', 'na tela'], ['um ecrã', 'uma tela'], ['este ecrã', 'esta tela'],
    ['os separadores', 'as abas'], ['dos separadores', 'das abas'], ['nos separadores', 'nas abas'],
    ['o separador', 'a aba'], ['do separador', 'da aba'], ['no separador', 'na aba'], ['um separador', 'uma aba'], ['este separador', 'esta aba'], ['cada separador', 'cada aba'],
    ['a consola', 'o terminal'], ['da consola', 'do terminal'], ['na consola', 'no terminal'], ['uma consola', 'um terminal'], ['nova consola', 'novo terminal'],
    ['nenhuma consola aberta', 'nenhum terminal aberto'], ['consola não encontrada ou já fechada', 'terminal não encontrado ou já fechado'], ['consolas abertas', 'terminais abertos'],
    ['abre um terminal real', 'abre um shell real'], ['fica registada na auditoria e fecha sozinha', 'fica registrado na auditoria e fecha sozinho'],
    ['só voltas a ligar o servidor', 'só pode religar o servidor'], ['base de dados ligada', 'banco de dados conectado'], ['para poderes', 'para poder'], ['se poderes', 'se puder'],
    ['ventoinha parada', 'ventilador parado'], ['está a expor', 'está expondo'], ['está a ir', 'está indo'], ['uma ventoinha', 'um ventilador'], ['a ventoinha', 'o ventilador'], ['da ventoinha', 'do ventilador'], ['as ventoinhas', 'os ventiladores'], ['das ventoinhas', 'dos ventiladores'],
    ['avariada ou desligada', 'com defeito ou desligado'], ['grelhas de ventilação não estão tapadas', 'grades de ventilação não estão obstruídas'], ['chave de cifra', 'chave de criptografia'],
    ['de ponta a ponta', 'de ponta a ponta'], ['à força', 'à força'],
    ['a firewall', 'o firewall'], ['da firewall', 'do firewall'], ['na firewall', 'no firewall'], ['à firewall', 'ao firewall'], ['uma firewall', 'um firewall'],
    ['o arranque', 'a inicialização'], ['do arranque', 'da inicialização'], ['no arranque', 'na inicialização'], ['ao arranque', 'à inicialização'],
    ['a monitorização', 'o monitoramento'], ['da monitorização', 'do monitoramento'],
    ['a utilização', 'o uso'], ['da utilização', 'do uso'], ['na utilização', 'no uso'],
    ['liga as cópias de segurança', 'conecta os backups'], ['as cópias de segurança', 'os backups'], ['das cópias de segurança', 'dos backups'], ['nas cópias de segurança', 'nos backups'], ['a cópia de segurança', 'o backup'], ['da cópia de segurança', 'do backup'], ['uma cópia de segurança', 'um backup'], ['cópia de segurança', 'backup'], ['cópias de segurança', 'backups'], ['regista-o', 'registra-o'], ['regista-a', 'registra-a'], ['início de sessão', 'login'], ['à mão', 'manualmente'], ['partir o que', 'quebrar o que'],
    ['carregar em', 'clicar em'], ['carrega no', 'clique no'], ['carrega na', 'clique na'], ['liga e desliga', 'liga e desliga'], ['desligar e ligar', 'desligar e ligar'],
    ['escolhe tu', 'você escolhe'], ['por omissão', 'por padrão'], ['em direto', 'ao vivo'], ['em falta', 'faltando'], ['à espera', 'aguardando'],
    ['terminar sessão', 'sair'], ['ligar ao git', 'conectar ao Git'], ['ligado ao git', 'conectado ao Git'], ['ligada ao git', 'conectada ao Git'],
    ['ligados ao git', 'conectados ao Git'], ['ligadas ao git', 'conectadas ao Git'], ['instala-o', 'instale-o'], ['à espera da', 'aguardando a'], ['à espera do', 'aguardando o'], ['à espera de', 'aguardando'], ['iniciar sessão', 'entrar'], ['a pedido', 'sob demanda'], ['carrega em', 'clique em'], ['logo a seguir', 'logo em seguida'], ['de imediato', 'imediatamente'],
  ];
  const WORDS = {
    ficheiro: 'arquivo', ficheiros: 'arquivos', utilizador: 'usuário', utilizadores: 'usuários', 'palavra-passe': 'senha', 'palavras-passe': 'senhas',
    ecrã: 'tela', ecrãs: 'telas', separador: 'aba', separadores: 'abas', consola: 'terminal', consolas: 'terminais', ventoinha: 'ventilador', ventoinhas: 'ventiladores', voltas: 'volta', veres: 'ver', precisares: 'precisar', limpares: 'limpar', gerares: 'gerar', autorizares: 'autorizar', editaste: 'editou', vigia: 'monitore', descarregando: 'baixando', guardando: 'salvando', eliminando: 'excluindo', apagando: 'excluindo', arrancando: 'iniciando', varrimento: 'varredura', varrimentos: 'varreduras',
    cifrar: 'criptografar', cifrado: 'criptografado', cifrada: 'criptografada', cifrados: 'criptografados', cifradas: 'criptografadas', 'porquê': 'por quê', avariado: 'com defeito', avariada: 'com defeito', telemóvel: 'celular', telemóveis: 'celulares', rato: 'mouse',
    registo: 'registro', registos: 'registros', registar: 'registrar', regista: 'registra', registam: 'registram', registado: 'registrado', registada: 'registrada', registados: 'registrados', registadas: 'registradas',
    guardar: 'salvar', guarda: 'salva', guardam: 'salvam', guardado: 'salvo', guardada: 'salva', guardados: 'salvos', guardadas: 'salvas',
    eliminar: 'excluir', elimina: 'exclui', eliminam: 'excluem', eliminado: 'excluído', eliminada: 'excluída', eliminados: 'excluídos', eliminadas: 'excluídas', eliminação: 'exclusão',
    descarregar: 'baixar', descarrega: 'baixa', descarregam: 'baixam', descarregado: 'baixado', descarregada: 'baixada', descarregados: 'baixados', descarregadas: 'baixadas',
    ligação: 'conexão', ligações: 'conexões', 'definições': 'configurações', definição: 'configuração',
    equipa: 'equipe', equipas: 'equipes', aceder: 'acessar', acede: 'acessa', acedem: 'acessam', acedido: 'acessado',
    deteta: 'detecta', detetam: 'detectam', detetar: 'detectar', detetado: 'detectado', detetada: 'detectada', detetados: 'detectados', detetadas: 'detectadas', deteção: 'detecção',
    secção: 'seção', secções: 'seções', contacto: 'contato', contactos: 'contatos', facto: 'fato', receção: 'recepção', perspetiva: 'perspectiva',
    controlo: 'controle', controlos: 'controles', planear: 'planejar', planeado: 'planejado',
    gerir: 'gerenciar', gere: 'gerencia', gerem: 'gerenciam', gerido: 'gerenciado', gerida: 'gerenciada', geridos: 'gerenciados', geridas: 'gerenciadas',
    monitorização: 'monitoramento', monitorizar: 'monitorar', monitoriza: 'monitora',
    utilizar: 'usar', utiliza: 'usa', utilizam: 'usam', utilizado: 'usado', utilizada: 'usada', utilização: 'uso',
    partilhar: 'compartilhar', partilha: 'compartilha', partilham: 'compartilham', partilhado: 'compartilhado', partilhada: 'compartilhada', partilhados: 'compartilhados', partilhadas: 'compartilhadas',
    repor: 'restaurar', repõe: 'restaura', repõem: 'restauram', reposição: 'restauração', premir: 'pressionar', perceber: 'entender', percebe: 'entende',
    arrancar: 'iniciar', arranca: 'inicia', arrancam: 'iniciam', arranque: 'inicialização', correr: 'rodar', corre: 'roda', correm: 'rodam',
    percentagem: 'porcentagem', quota: 'cota', quotas: 'cotas', fiável: 'confiável', alojado: 'hospedado', alojada: 'hospedada', email: 'e-mail', emails: 'e-mails',
    económico: 'econômico', anónimo: 'anônimo', eletrónico: 'eletrônico', autónomo: 'autônomo', género: 'gênero', bónus: 'bônus', prémio: 'prêmio', sítio: 'lugar', sítios: 'lugares',
    gestor: 'gerenciador', recolha: 'coleta', libertar: 'liberar', liberta: 'libera', libertam: 'liberam', libertados: 'liberados', libertado: 'liberado', fornecedor: 'provedor', fornecedores: 'provedores', introduzir: 'inserir', acedes: 'acessa',
    gestão: 'gerenciamento', procurar: 'buscar', procura: 'busca', apagar: 'excluir', apaga: 'exclui', apagam: 'excluem', apagado: 'excluído', apagada: 'excluída', apagados: 'excluídos', apagadas: 'excluídas',
    predefinido: 'padrão', predefinida: 'padrão', optimizar: 'otimizar', apanhar: 'capturar', apanha: 'captura', apanham: 'capturam',
    ligar: 'conectar', ligado: 'conectado', ligada: 'conectada', ligados: 'conectados', ligadas: 'conectadas',
    // tratamento por «você»
    perderes: 'perder', ativares: 'ativar', carregares: 'carregar', desligares: 'desligar', enviares: 'enviar', atualizares: 'atualizar', ligares: 'conectar',
    geres: 'gerencia', ficares: 'ficar', colares: 'colar', aceitares: 'aceitar', definires: 'definir', publicares: 'publicar', passares: 'passar', saberes: 'saber',
    analisares: 'analisar', clicas: 'clica', abres: 'abre', envias: 'envia', ficas: 'fica', tentares: 'tentar', teres: 'ter', voltares: 'voltar', compraste: 'comprou', escreveste: 'digitou', perdeste: 'perdeu',
    teu: 'seu', teus: 'seus', tua: 'sua', tuas: 'suas', contigo: 'com você', ti: 'você', tu: 'você',
    podes: 'pode', tens: 'tem', queres: 'quer', precisas: 'precisa', vais: 'vai', estás: 'está', és: 'é', deves: 'deve', fazes: 'faz', usas: 'usa', escolhes: 'escolhe',
    vês: 'vê', sabes: 'sabe', perdes: 'perde', crias: 'cria', ficas: 'fica', consegues: 'consegue', quiseres: 'quiser', tiveres: 'tiver', fores: 'for', puderes: 'puder',
    estiveres: 'estiver', fizeres: 'fizer', escolheres: 'escolher', usares: 'usar', criares: 'criar', abrires: 'abrir',
  };
  // Ordens ao utilizador no início de uma frase (só verbos sem ambiguidade).
  const ORDERS = { Escreve: 'Digite', Escolhe: 'Escolha', Cola: 'Cole', Experimenta: 'Experimente', Clica: 'Clique', Seleciona: 'Selecione', Indica: 'Indique', 'Confirma que': 'Confirme que', 'Consulta o': 'Consulte o', 'Instala o': 'Instale o' };

  const edge = body => new RegExp(`(?<![\\p{L}\\p{N}_./\\\\-])(?:${body})(?![\\p{L}\\p{N}_/\\\\]|\\.\\p{L}|-\\p{L})`, 'giu');
  const alternatives = list => list.sort((a, b) => b.length - a.length).join('|');
  const phraseMap = new Map(PHRASES), phraseRe = edge(alternatives(PHRASES.map(p => p[0])));
  const wordRe = edge(alternatives(Object.keys(WORDS)));
  const orderRe = new RegExp(`(^|[.!?:] )(${Object.keys(ORDERS).join('|')})(?![\\p{L}]| tu(?![\\p{L}]))`, 'gu');
  const keepCase = (from, to) => from[0] !== from[0].toLowerCase() ? to[0].toUpperCase() + to.slice(1) : to;
  const gerund = (stem, vowel) => stem + vowel + 'ndo';
  const cache = new Map();

  function convert(text) {
    if (/^\s*[a-z0-9_.-]+\s*$/.test(text)) return text;   // uma só palavra em minúsculas é um nome (tabela, container…), não um texto
    const known = cache.get(text); if (known !== undefined) return known;
    let s = text
      .replace(orderRe, (m, lead, verb) => lead + ORDERS[verb])
      .replace(/(?<![\p{L}])a correr(?![\p{L}])/giu, m => keepCase(m, 'rodando'))
      // «está a carregar» → «está carregando»; «A carregar…» → «Carregando…»
      .replace(/(?<![\p{L}])(está|estás|estão|continua|continuam|fica|ficam|estiver) a (\p{L}+?)([aei])r(?![\p{L}])/giu, (m, aux, stem, v) => `${aux} ${gerund(stem, v)}`)
      .replace(/^A (?!partir)(\p{L}+?)([aei])r(?![\p{L}])(?=[^…]{0,80}(?:…|\.\.\.))/u, (m, stem, v) => keepCase('A', gerund(stem, v)))
      .replace(/^A (?!partir)(\p{L}+?)([aei])r$/u, (m, stem, v) => keepCase('A', gerund(stem, v)))
      .replace(/(?<![\p{L}])(servidor|sistema|serviço|serviços|processo|processos|conexões|ligações|site|sites|aplicação|disco|cópia|tarefa|tarefas) a (?!partir|seguir)(\p{L}+?)([aei])r(?![\p{L}])/gu, (m, noun, stem, v) => `${noun} ${gerund(stem, v)}`)
      // pronome depois do verbo (valida-o, mantêm-se) passa para antes, como no Brasil; no início da frase fica como está
      .replace(/(?<=\p{L},? )(\p{L}+)-(o|a|os|as|se|me|lhe|lhes)(?![\p{L}-])/gu, (m, verb, pron) => `${pron} ${verb}`)
      // «não está instalado: a instalar…» → «…: instalando…»
      .replace(/([:;] )a (?!partir|seguir)(\p{L}+?)([aei])r(?![\p{L}])(?=[^.]{0,80}(?:…|\.\.\.|que ))/gu, (m, lead, stem, v) => lead + gerund(stem, v))
      .replace(phraseRe, m => keepCase(m, phraseMap.get(m.toLowerCase())))
      .replace(wordRe, m => keepCase(m, WORDS[m.toLowerCase()]));
    if (cache.size > 4000) cache.clear();
    cache.set(text, s); return s;
  }
  return { convert };
})();
if (typeof module !== 'undefined') module.exports = PtBr;
