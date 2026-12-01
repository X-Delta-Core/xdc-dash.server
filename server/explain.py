# XDC Control - (c) 2026 X Delta Core - XDC-SIG:65a1e7eb5a19a683 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-dash.server
"""Traduz erros técnicos de operações (deploy, instalação, certificados…) para o motivo real, a causa provável e o que fazer.

O painel nunca esconde o erro original: o texto técnico fica sempre no log, depois do bloco «Motivo»."""
import re

# (padrão, título, causa, o que fazer)
RULES = [
    (r'useradd: cannot create directory|useradd: .*home|Read-only file system.*/home',
     'Não foi possível criar o utilizador isolado do projeto',
     'O serviço do painel não tem permissão para escrever na pasta /home (protegida pelo systemd) ou o utilizador já existe de forma inconsistente.',
     'Atualiza o painel para a versão mais recente: os utilizadores dos projetos passaram a usar uma pasta própria em /srv/xdc e voltas a tentar.'),
    (r'Authentication failed|could not read Username|terminal prompts disabled|HTTP 401|Bad credentials|token GitHub é inválido',
     'O GitHub recusou o acesso ao repositório',
     'O repositório é privado e a conta ligada não tem acesso (ou o token expirou, foi revogado ou não tem a permissão «Contents: Read»).',
     'Em Definições → GitHub volta a ligar a conta (ou cria um token novo) e escolhe-a no projeto.'),
    (r'[Rr]epository not found|not found or private|HTTP 404.*(github|repos)|Repositório não encontrado',
     'Repositório não encontrado',
     'O endereço está errado, o repositório foi apagado/renomeado ou a conta ligada não tem acesso a ele.',
     'Confirma o endereço e, se for privado, liga uma conta GitHub com acesso (organizações precisam de aprovar a app).'),
    (r"Remote branch .* not found|Branch .* não encontrada|couldn't find remote ref",
     'A branch não existe',
     'O repositório não tem a branch escolhida.',
     'Edita o projeto e escolhe uma branch existente (normalmente «main» ou «master»).'),
    (r'(npm|node|npx): command not found|No such file or directory: .(npm|node)|FileNotFoundError.*(npm|node)',
     'Node.js não está instalado neste servidor',
     'O projeto precisa de Node.js e ainda não existe no sistema.',
     'Volta a publicar: o painel instala a versão certa de Node.js automaticamente. Se falhar de novo, vê o erro técnico abaixo.'),
    (r'EACCES|root-owned files|cache folder contains|Permission denied.{0,80}\.(npm|cache|config)|unable to access .*\.config',
     'O npm ou o git não conseguiram escrever na pasta pessoal do projeto',
     'A pasta pessoal do utilizador isolado do projeto (cache do npm, configuração do git) está num sítio sem permissão ou tem ficheiros de outro dono, normalmente de uma tentativa anterior.',
     'Volta a publicar: o painel muda essa pasta para /srv/xdc/homes e corrige as permissões sozinho. Se continuar, atualiza o painel para a versão mais recente.'),
    (r'npm (error|ERR!) code ERESOLVE|unable to resolve dependency tree|Conflicting peer dependency',
     'Conflito de dependências do npm',
     'Duas dependências pedem versões incompatíveis uma da outra (acontece muito com React e plugins antigos).',
     'No repositório, corre «npm install --legacy-peer-deps», faz commit do package-lock.json e publica outra vez.'),
    (r'npm ERR! code (ENOENT|EJSONPARSE)|package\.json.*(not found|ENOENT)|Could not read package\.json',
     'package.json em falta ou inválido',
     'O npm não encontrou um package.json válido na raiz do repositório.',
     'Confirma que o projeto Node está na raiz do repositório e que o package.json é JSON válido.'),
    (r'gyp ERR|node-gyp|make: not found|g\+\+: not found|gcc: not found|Python.*not found.*gyp',
     'Faltam ferramentas de compilação',
     'Uma dependência nativa do npm precisa de compilar (make, g++, Python) e o servidor não as tem.',
     'Instala as ferramentas: Serviços → Catálogo → «Ferramentas de compilação», ou no servidor «sudo apt install build-essential python3».'),
    (r'JavaScript heap out of memory|Cannot allocate memory|\bKilled\b|ENOMEM|signal: killed|OOM',
     'O servidor ficou sem memória',
     'O build precisa de mais RAM do que o servidor tem disponível e o sistema terminou o processo.',
     'Em Servidor → Ajustes cria uma área de swap, ou faz o build fora do servidor e publica só os ficheiros compilados.'),
    (r'No space left on device|ENOSPC',
     'O disco está cheio',
     'Não há espaço livre para descarregar ou compilar o projeto.',
     'Liberta espaço em Servidor → Manutenção (limpeza de caches, logs e imagens Docker) e tenta outra vez.'),
    (r'address already in use|EADDRINUSE|Address already in use',
     'A porta já está a ser usada',
     'Outro programa ou projeto está a escutar na mesma porta.',
     'Edita o projeto e escolhe outra porta livre (o painel sugere uma).'),
    (r'Health check HTTP falhou',
     'A aplicação não respondeu depois de arrancar',
     'O processo iniciou mas não respondeu em HTTP na porta interna (PORT) dentro de 20 segundos; normalmente escuta noutra porta, falha ao arrancar ou precisa de variáveis de ambiente.',
     'Vê os logs da aplicação (separador Logs), confirma que escuta em process.env.PORT (127.0.0.1) e define as variáveis em Ambiente. A release anterior foi reposta, se existia.'),
    (r'nginx: \[emerg\]|nginx -t|configuration file .* test failed|unknown directive',
     'O Nginx recusou a configuração',
     'O ficheiro gerado tem um erro e não foi aplicado (a configuração anterior ficou intacta).',
     'Consulta o erro técnico abaixo (indica o ficheiro e a linha). Se o domínio ou caminho tiver caracteres estranhos, corrige-o em Sites → Definições.'),
    (r'Could not resolve host|Temporary failure in name resolution|Name or service not known|Network is unreachable|Connection timed out|Failed to connect',
     'Sem ligação à Internet ou ao DNS',
     'O servidor não conseguiu contactar o endereço necessário (GitHub, registos de pacotes, Let’s Encrypt…).',
     'Verifica a rede e o DNS do servidor (Servidor → Rede) e tenta outra vez. Se estiveres atrás de proxy, configura-o no sistema.'),
    (r'too many certificates|rate limit|Rate limit|too many failed authorizations',
     'Limite do Let’s Encrypt atingido',
     'O Let’s Encrypt limita o número de certificados e de tentativas falhadas por domínio.',
     'Espera uma hora (falhas) ou uma semana (certificados duplicados). Para testar usa um subdomínio diferente.'),
    (r'Invalid response from|Timeout during connect|Connection refused.*acme|unauthorized.*acme|Some challenges have failed',
     'O Let’s Encrypt não conseguiu validar o domínio',
     'O domínio não aponta para este servidor, ou as portas 80/443 estão fechadas, ou outro servidor responde nesse endereço.',
     'Confirma o registo DNS do domínio e abre as portas 80 e 443 em Rede e firewall; depois emite o certificado de novo.'),
    (r'Could not get lock|dpkg frontend lock|Waiting for cache lock|is another process using it',
     'O gestor de pacotes está ocupado',
     'Outra instalação ou atualização automática do sistema está a decorrer.',
     'Espera uns minutos e volta a tentar.'),
    (r'ensurepip is not available|python3-venv|No module named venv',
     'Falta o módulo venv do Python',
     'O sistema não tem o pacote que cria ambientes virtuais Python.',
     'Volta a publicar: o painel instala o pacote em falta automaticamente.'),
    (r'No matching distribution found|ERROR: Could not find a version|Could not build wheels|error: subprocess-exited-with-error',
     'Falhou a instalação das dependências Python',
     'Uma dependência do requirements.txt não existe para esta versão de Python ou precisa de compilar.',
     'Confirma as versões no requirements.txt e, se for preciso compilar, instala «build-essential» e «python3-dev».'),
    (r'docker: command not found|Cannot connect to the Docker daemon|docker\.sock',
     'O Docker não está disponível',
     'O Docker não está instalado ou o serviço está parado.',
     'Volta a publicar: o painel instala e inicia o Docker automaticamente. Ou usa Serviços para o iniciar.'),
    (r'Compose do repositório recusado|Compose recusado',
     'O ficheiro Compose usa opções não permitidas',
     'Por segurança, o painel recusa serviços privilegiados, rede do host e montagens do sistema.',
     'Remove essas opções do docker-compose.yml e publica outra vez.'),
    (r'Esta operação requer instalação como serviço privilegiado',
     'O painel não tem privilégios de administrador',
     'Esta operação só funciona com o painel instalado como serviço (root) num Linux com systemd.',
     'Instala o painel com o comando oficial no servidor Linux.'),
    (r'Permission denied|Operation not permitted|EACCES',
     'Falta de permissões',
     'Um comando não teve permissão para aceder a um ficheiro ou pasta.',
     'Consulta o erro técnico abaixo para ver qual. Pastas do projeto devem pertencer ao utilizador isolado do site.'),
]
_COMPILED = [(re.compile(p, re.I | re.S), t, c, a) for p, t, c, a in RULES]


def explain(*texts):
    """Devolve {'title','cause','action'} para o primeiro padrão que corresponda ao texto, ou None."""
    text = '\n'.join(t for t in texts if t)
    for pattern, title, cause, action in _COMPILED:
        if pattern.search(text):
            return {'title': title, 'cause': cause, 'action': action}
    return None


def block(info, detail=''):
    """Bloco legível para pôr no log da operação."""
    lines = ['', '✗ ' + info['title'], 'Porquê: ' + info['cause'], 'O que fazer: ' + info['action']]
    if detail:
        lines += ['', 'Detalhe técnico:', detail.strip()[-1500:]]
    return '\n'.join(lines)
