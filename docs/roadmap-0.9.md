<p align="center"><img src="assets/v1/lang-pt-on.svg" height="34" alt="Português (current)"/></p>

<img src="assets/v1/page-roadmap-pt.svg" width="100%" alt="XDC Keel · Roadmap 0.9 — o que vem a seguir. Trabalho planeado para a série 0.9."/>

# XDC Keel · Roadmap 0.9

Lista de novas funcionalidades e melhorias para a versão 0.9, escrita a partir do código (`server/`, `web/`), do README, do CHANGELOG (0.4 a 0.8.18) e de uma volta só de leitura pelo painel de uma instalação real em 0.8.18.

**Regra desta lista:** o XDC Keel (antes XDC Control) é um painel genérico, instalado por qualquer pessoa no seu servidor. Tudo o que aqui está serve qualquer instalação e pode chegar por uma atualização normal do painel **sem mexer nos projetos, bases de dados, domínios ou definições já existentes**. Onde uma mudança tocar em algo já instalado (unidades systemd, Nginx), entra como opção que o utilizador liga, ou como reparação proposta com confirmação.

**Legenda**

- **Tamanho:** S (até 1 dia) · M (2 a 5 dias) · L (mais de uma semana)
- **Prioridade:** P1 (entra na 0.9) · P2 (entra se houver tempo) · P3 (depois da 0.9)

---

## 1. Navegação e barra lateral

### 1.1 Reorganizar o menu: Backups e Monitorização passam a ter entrada própria · M · P1
- **Problema.** Funções do dia a dia estão escondidas em *Definições*: Backups, Alertas, Logs do sistema, Tarefas e operações, Auditoria. Ao mesmo tempo, *Servidor* tem 15 separadores, com Manutenção, Tarefas agendadas, Acessos SSH e Disponibilidade misturados com CPU e Memória. Há sobreposições: tarefas agendadas aparecem em *Servidor → Tarefas agendadas* e em *Definições → Tarefas e operações*; os backups de bases de dados aparecem em *Bases de dados → Backups* (contador 0) e em *Definições → Backups* (que copia as bases todos os dias).
- **Proposta.** Novo menu principal:
  - **Backups** (novo): tarefas, destinos, chave de recuperação, teste de restauro, dumps manuais das bases e cópias do painel, numa só página.
  - **Monitorização** (novo): disponibilidade (monitores), alertas e canais, métricas por projeto, logs do sistema e operações.
  - **Servidor**: só recursos e sistema (Resumo, CPU, Memória, Armazenamento, Rede, Temperatura, Hardware, Processos, Sistema, Ajustes, Manutenção, Acessos SSH), com os separadores agrupados em dois ou três grupos.
  - **Definições**: só preferências (geral, aparência, ecrã do servidor, atualizações, utilizadores, segurança, GitHub, auditoria, instalação).
  - Os endereços antigos (`#settings/backups`, etc.) continuam a funcionar e redirecionam.
- **Porque interessa.** Quem instala o painel procura «Backups» e «Alertas» no menu, não dentro de Definições. É a mudança que mais reduz cliques e dúvidas, e não toca em dados.

### 1.2 Barra lateral com estado, não só com nomes · S · P1
- **Problema.** Só *Sites e aplicações* tem contador (o número de projetos, que nunca muda e não diz nada). A linha do servidor mostra CPU, RAM e disco, mas nada sobre o que costuma correr mal.
- **Proposta.**
  - Contadores que significam ação: *Sites* com o número de sites em baixo ou com deploy falhado (vermelho); *Backups* com «atrasado» ou «falhou»; *Domínios* com certificados a expirar; *Serviços* com unidades falhadas e atualizações pendentes; *Rede e firewall* com recomendações por aplicar.
  - Linha do servidor: além de CPU/RAM/disco, um ponto de estado (verde/amarelo/vermelho) que resume os alertas ativos, e ao passar o rato: tempo ligado, carga, último backup, reinício necessário.
  - Com a barra fechada (só ícones) os contadores ficam como pontos coloridos no ícone.
- **Porque interessa.** A barra lateral está sempre visível: é o melhor sítio para dizer «está tudo bem» ou «há uma coisa para ver» sem abrir nenhuma página.

### 1.3 Esconder o que não se aplica · S · P2
- **Problema.** *Containers* aparece com seis contadores a zero quando o Docker não está instalado; *APIs protegidas* aparece igual sem nenhuma API.
- **Proposta.** Entradas sem conteúdo ficam numa secção «Mais» no fim do menu (ou atenuadas), com um interruptor «Mostrar todas as páginas». Opção para fixar páginas favoritas no topo.
- **Porque interessa.** Menos ruído para quem usa só uma parte do painel (o caso mais comum).

### 1.4 Endereço direto para cada subpágina · S · P1
- **Problema.** As subpáginas de Definições têm endereço próprio (`#settings/atualizacoes`), mas em *Servidor* abrir `#server/disponibilidade` ou `#server/manutencao` mostra o Resumo. Não se consegue partilhar ou guardar o link de uma subpágina, e os botões «Abrir» das notificações dependem disso.
- **Proposta.** Um endereço estável para cada separador de cada página (incluindo separadores de projeto, que já usam `?tab=`), com o botão voltar do navegador a funcionar entre separadores.
- **Porque interessa.** Favoritos, links nos alertas por email/Telegram e documentação que aponta para o sítio certo.

### 1.5 Paleta de comandos com ações · M · P2
- **Problema.** `Ctrl K` procura páginas e sites, mas não executa nada.
- **Proposta.** Ações com confirmação: «Publicar <projeto>», «Reiniciar serviço <nome>», «Executar backup agora», «Abrir logs de …», «Testar alertas», «Limpar cache Cloudflare de …». Respeita os papéis (operador / só leitura).
- **Porque interessa.** Quem gere vários projetos faz as tarefas repetidas em dois segundos.

---

## 2. Visão geral

### 2.1 Faixa «Estado do servidor» no topo · M · P1
- **Problema.** A frase «xdc-server01 está saudável» aparece mesmo com 8 de 14 passos de «Servidor pronto» por fazer, a chave de recuperação dos backups por guardar e alertas sem canal. A informação importante está espalhada: o estado dos backups só se vê em Definições, os certificados em Domínios, as atualizações do sistema em Serviços.
- **Proposta.** Uma linha de cartões pequenos, cada um com cor e link: **Backups** (última cópia, próxima, falhas), **Sites** (online / em baixo / desligados de propósito), **Certificados** (próximo a expirar), **Atualizações** (sistema e painel, reinício necessário), **Segurança** (nota da firewall, 2FA, SSH só com chaves), **Alertas** (canal ligado e testado). A frase do cabeçalho passa a resumir isto («2 pontos para ver»), em vez de dizer sempre «saudável».
- **Porque interessa.** A Visão geral é a primeira página que toda a gente abre: deve responder «preciso de fazer alguma coisa?» em cinco segundos.

### 2.2 Estados consistentes dos sites · S · P1
- **Problema.** Um site desligado de propósito aparece como **Desligado** em *Sites e aplicações* e como **Publicado** na tabela da Visão geral; o contador «Publicados 6» também conta o site desligado.
- **Proposta.** Uma única função de estado (publicado, desligado, em baixo, a publicar, falhou, por publicar) usada em todas as páginas, no ecrã do servidor e nos alertas. Na tabela da Visão geral, juntar colunas de disponibilidade (monitor), tempo de resposta e erros 5xx das últimas 24 h, que o painel já recolhe.
- **Porque interessa.** Um painel de gestão não pode dizer duas coisas diferentes sobre o mesmo site.

### 2.3 Eventos nos gráficos · M · P2
- **Problema.** O gráfico de CPU mostra um pico de 92,7 %, mas nada diz porquê.
- **Proposta.** Marcas na linha do tempo dos gráficos (CPU, memória, rede, latência) para deploys, backups, atualizações do painel e do sistema, reinícios e alertas. Ao passar o rato, o nome do evento e o link para a operação.
- **Porque interessa.** Ligar «o servidor ficou lento» a «foi o backup das 03:00» sem abrir logs.

### 2.4 Visão geral personalizável · M · P2
- **Proposta.** Mostrar, esconder e reordenar os cartões (Internet, Visitas, Serviços essenciais, Capacidade, Atividade…), guardado por utilizador no servidor. Um modo compacto para ecrãs pequenos.
- **Porque interessa.** Um servidor de casa e um servidor só de bases de dados não precisam dos mesmos cartões.

### 2.5 Pequenos acertos de texto · S · P1
- «OK há 0 dias» → «OK hoje»; «Sites e aplicações · 6 publicados · 0 já no servidor, em execução» → frase mais clara; «3 tarefa(s) ativa(s) · 1 destino(s)» → plural correto.
- Contadores repetidos ou contraditórios (ver 4.2, 7.2).

---

## 3. Sites e aplicações

### 3.1 Publicação sem interrupção · L · P2
- **Problema.** Os deploys de Node.js, Python e .NET fazem `systemctl restart` no serviço: durante o arranque da nova versão o site responde 502. Num .NET ou num Node grande são vários segundos por deploy (e há deploys automáticos).
- **Proposta.** Opção por projeto (desligada por omissão, para não mudar nada a quem já tem projetos): arrancar a nova versão numa porta temporária, esperar pela verificação de saúde, trocar o `upstream` do Nginx com `reload` e só depois parar a versão antiga. Se a verificação falhar, a versão antiga nem chega a parar.
- **Porque interessa.** Deploys automáticos em produção sem erros visíveis para os visitantes.

### 3.2 Limites de recursos por projeto · M · P2
- **Problema.** As APIs protegidas já correm com `MemoryMax`, mas os sites não: um projeto com uma fuga de memória pode levar o servidor todo. A página do projeto mostra «Memória recomendada 512 MB · 80 % em uso», mas não deixa definir nada.
- **Proposta.** Em *Definições do projeto*: limite de memória, peso de CPU e número máximo de processos (drop-in systemd do próprio projeto, aplicado só quando o utilizador guarda). Alerta quando o projeto se aproxima do limite ou é morto por falta de memória (OOM).
- **Porque interessa.** Vários projetos no mesmo servidor sem que um derrube os outros.

### 3.3 Atalhos que se aplicam ao projeto · S · P1
- **Problema.** Num site servido pelo Cloudflare Tunnel, os atalhos do projeto oferecem «Ativar HTTPS · certificado Let's Encrypt», que ali não se aplica (o HTTPS é da Cloudflare).
- **Proposta.** Os atalhos e as verificações escolhem-se pelo modo de publicação real (túnel, IP + porta, domínio com certificado local, só interno).
- **Porque interessa.** Evita que o utilizador tente uma ação que vai falhar ou criar confusão.

### 3.4 Modelos de projeto · L · P2
- **Proposta.** «Novo projeto → A partir de um modelo»: WordPress, Laravel, Next.js, Astro, Express + PostgreSQL, Django, ASP.NET + React, site estático. Cada modelo cria o repositório a partir de um template público (ou só a pasta), a base de dados, o `.env` e o domínio, no mesmo assistente que já existe.
- **Porque interessa.** É o caminho mais rápido para quem chega sem um repositório pronto, e o que painéis de alojamento costumam oferecer.

### 3.5 Ações em lote · M · P2
- **Proposta.** Selecionar vários projetos e: publicar, atualizar a partir do Git, reiniciar, ligar/desligar o deploy automático, correr a auditoria de segurança.
- **Porque interessa.** Útil a partir de cinco ou seis projetos, e antes de uma manutenção.

### 3.6 Clonar um projeto · S · P3
- **Proposta.** «Duplicar» cria outro projeto com o mesmo repositório, tipo, comando de build e nomes de variáveis (sem valores secretos), noutro domínio ou branch.
- **Porque interessa.** Criar um segundo ambiente (staging) persistente em poucos cliques.

---

## 4. Bases de dados

### 4.1 Página mais rápida · S · P1
- **Problema.** *Bases de dados* demorou cerca de 2,9 s a mostrar conteúdo (as outras páginas ficam entre 0,15 e 1 s).
- **Proposta.** Mostrar logo a lista que vem da configuração e preencher tamanhos, tabelas e ligações depois, em segundo plano, com valor guardado em cache e atualizado ao fundo, como já se faz na Rede.
- **Porque interessa.** É uma das páginas mais usadas.

### 4.2 Números que batem certo · S · P1
- **Problema.** No topo «Bases de aplicações 7», mais abaixo «Bases de aplicações 3» (que é só o PostgreSQL). «Backups 0» quando há uma tarefa automática que copia as bases todos os dias. Ligações «—» em todas as bases MariaDB.
- **Proposta.** Títulos distintos (por motor), «Backups» mostra a última cópia automática de cada base (com data) além dos dumps manuais, e ligações ativas também para MariaDB (`information_schema.processlist`).
- **Porque interessa.** O utilizador fica com a ideia errada de que as bases não têm cópia.

### 4.3 Restaurar uma base a partir do backup automático · M · P1
- **Problema.** Repor uma base a partir das cópias diárias obriga a ir a *Definições → Backups → Restaurar* e saber o que escolher.
- **Proposta.** Na página de cada base: «Restaurar de uma cópia», com a lista de datas disponíveis, restauro para uma **base nova** (`nome_restaurada_AAAAMMDD`) por omissão ou por cima da atual com dump prévio (como no «Repor» da 0.8.18), e comparação de número de linhas por tabela no fim.
- **Porque interessa.** É o momento de maior aflição de quem gere um servidor; tem de ser óbvio e seguro.

### 4.4 Consultas lentas · M · P2
- **Proposta.** Separador «Desempenho» por base: consultas mais lentas e mais frequentes (`pg_stat_statements` no PostgreSQL, `slow_query_log` no MariaDB, ligados só quando o utilizador ativa), tabelas sem índice usado, tamanho por tabela ao longo do tempo.
- **Porque interessa.** A causa mais comum de um site lento está na base de dados.

### 4.5 Acesso externo temporário · S · P3
- **Proposta.** «Ligar a partir do meu computador»: mostra o comando de túnel SSH pronto (`ssh -L 5432:127.0.0.1:5432 …`) e a cadeia de ligação para DBeaver/TablePlus, com um utilizador só de leitura opcional com prazo.
- **Porque interessa.** Muita gente usa um cliente gráfico; hoje tem de descobrir sozinha como lá chegar sem abrir portas.

---

## 5. Backups

### 5.1 Página própria (ver 1.1) e histórico visível · M · P1
- **Proposta.** Calendário ou tira das últimas execuções de cada tarefa (sucesso / falha / atraso), tamanho de cada cópia e tendência de crescimento, espaço usado no destino e estimativa de quanto tempo cabe.
- **Porque interessa.** Confiança: ver que as cópias correm todos os dias, não só «Em dia».

### 5.2 Chave de recuperação: fluxo guiado até estar guardada · S · P1
- **Problema.** A chave aparece como «Ainda por guardar» sem mais insistência; sem ela as cópias não servem para nada se o servidor morrer.
- **Proposta.** Ao criar o primeiro destino, passo obrigatório: mostrar a chave, descarregar em ficheiro, e confirmar escrevendo os 4 últimos caracteres. Até lá, aviso permanente na faixa de estado (2.1) e na barra lateral.
- **Porque interessa.** É o erro mais caro e mais fácil de evitar.

### 5.3 Uma só regra para as cópias do painel · S · P1
- **Problema.** O README diz que se guardam as 8 cópias mais recentes do painel, *Atualizações do painel* diz 5 e *Manutenção* diz 3 (e apaga 2).
- **Proposta.** Um único valor, configurável em *Backups → Cópias do painel*, usado pela atualização, pela Manutenção, pelo instalador e pela documentação.
- **Porque interessa.** Números diferentes no mesmo produto tiram confiança.

### 5.4 Teste de restauro mais visível · S · P2
- **Proposta.** Mostrar na página de Backups o resultado do último teste mensal (o que foi restaurado, quanto tempo levou, tabelas e ficheiros verificados) e um botão «Testar agora».

---

## 6. Monitorização e alertas

### 6.1 Mais canais de alerta · M · P1
- **Problema.** Só há email (SMTP) e Telegram. Configurar SMTP é difícil para muita gente.
- **Proposta.** Webhook genérico (JSON, com assinatura HMAC), Discord, Slack, Microsoft Teams, ntfy e Gotify. Cada canal com «Enviar teste» e registo de envios, como os atuais.
- **Porque interessa.** Cada utilizador já tem a sua ferramenta; o alerta tem de lá chegar.

### 6.2 Regras de alerta configuráveis e janelas de manutenção · M · P1
- **Problema.** Hoje escolhe-se o nível (aviso, crítico…) e o intervalo de repetição, mas não os limites.
- **Proposta.** Regras com limite e duração («CPU > 90 % durante 10 min», «disco > 85 %», «tempo de resposta de X > 2 s», «5xx > 5 % em 5 min», «backup sem sucesso há 26 h»), por servidor ou por projeto, e canal por regra. Janelas de manutenção (silenciar tudo, ou um projeto, durante N horas) com fim automático.
- **Porque interessa.** Menos alertas falsos, e nenhum alerta durante uma manutenção planeada.

### 6.3 Conselhos que se podem dispensar · S · P2
- **Problema.** O centro de notificações mostra conselhos (2FA, canal de alertas) sem forma de os adiar ou dispensar.
- **Proposta.** «Adiar 7 dias» e «Não voltar a mostrar» por conselho e por utilizador, revertível em Definições.

### 6.4 Página de estado pública (opcional) · M · P2
- **Proposta.** Uma página `status.<domínio>` (ou caminho) gerada a partir dos monitores de disponibilidade escolhidos, com o histórico de 90 dias e incidentes, no mesmo estilo e marca das páginas offline. Desligada por omissão.
- **Porque interessa.** Quem aloja sites para clientes ou equipas costuma precisar de uma.

### 6.5 Logs pesquisáveis · M · P2
- **Problema.** *Logs do sistema* mostra o journal em bruto (muitas linhas `pam_unix … session opened/closed`), com filtros só de unidade e de erros/avisos.
- **Proposta.** Pesquisa de texto, intervalo de datas, várias unidades ao mesmo tempo, esconder ruído conhecido, logs de acesso e de erro do Nginx por projeto no mesmo ecrã, seguimento em direto e exportação.
- **Porque interessa.** É a primeira coisa a abrir quando algo falha.

### 6.6 Previsões simples · S · P2
- **Proposta.** «O disco enche dentro de ~N dias ao ritmo atual», «o certificado de X expira em N dias», «o destino de backup enche em N semanas», na faixa de estado e como alerta.

### 6.7 Retenção de métricas configurável · S · P3
- **Proposta.** Hoje são 7 dias fixos (as métricas por projeto já guardam um ano): escolher 7, 30 ou 90 dias, com o espaço estimado.

---

## 7. Rede, firewall e domínios

### 7.1 Portas de projetos expostas sem necessidade · S · P1
- **Problema.** Com os sites publicados pelo Cloudflare Tunnel, a firewall mostra a porta de um projeto Node (`4110/tcp`) como **Pública**, e a mesma página diz «Proteção 100» e «Configuração alinhada» ao lado da recomendação para a fechar.
- **Proposta.** Quando um projeto é servido por Nginx, túnel ou proxy, a sua porta interna deve escutar só em `127.0.0.1` (opção por projeto, com aviso) ou ser fechada na firewall; a nota de proteção desconta recomendações por aplicar.
- **Porque interessa.** Evita contornar o Nginx (sem HTTPS, sem limites, sem «Acesso privado»), um erro comum e silencioso.

### 7.2 Contadores de Domínios mais claros · S · P1
- **Problema.** Na página *Domínios e SSL* aparece «Certificados 0» duas vezes, «Subdomínios 0» quando há cinco domínios em uso e «Neste servidor 0».
- **Proposta.** Contar o que o utilizador entende como domínios (principais, subdomínios ligados a projetos, domínios externos), certificados por origem (Let's Encrypt, Cloudflare, outro proxy) e só uma vez cada.

### 7.3 Proteção extra opcional · M · P3
- **Proposta.** Listas de bloqueio partilhadas (CrowdSec ou listas públicas no Fail2ban), bloqueio por país no Nginx para servidores sem Cloudflare, e um relatório semanal do que foi bloqueado.

### 7.4 Outros fornecedores de DNS · L · P3
- **Proposta.** Além da Cloudflare: DNS por API para Hetzner, DigitalOcean, OVH, deSEC, para criar subdomínios e certificados wildcard sem mudar os servidores de nomes.

---

## 8. Contas e segurança

### 8.1 2FA obrigatório e chaves de acesso (passkeys) · M · P1
- **Problema.** O próprio painel avisa «Administrador sem verificação em dois passos», mas não há forma de o exigir.
- **Proposta.** Política «2FA obrigatório para administradores / para todos» (pede a configuração no próximo início de sessão), e início de sessão com passkey (WebAuthn) como segundo fator ou em vez da palavra-passe.
- **Porque interessa.** Quem entra no painel pode abrir um terminal como root.

### 8.2 Acesso por projeto · L · P2
- **Proposta.** Atribuir projetos e bases a utilizadores com papel *operador* ou *só leitura*: só veem e gerem o que lhes foi dado (sem consola nem ficheiros do servidor).
- **Porque interessa.** Dar acesso a um cliente ou a um colega a um só site sem lhe dar o servidor.

### 8.3 Tokens do painel para automação · M · P2
- **Proposta.** Tokens pessoais com âmbito (ex.: «publicar o projeto X», «ler métricas») e prazo, para CI ou scripts; listados e revogáveis, registados na auditoria.
- **Porque interessa.** Publicar a partir de um pipeline sem depender só do webhook do GitHub.

### 8.4 Aviso antes de a sessão expirar · S · P2
- **Proposta.** Aviso 5 minutos antes («A sessão termina às 10:02 · Continuar»), para não perder um formulário a meio.

---

## 9. Servidor e sistema

### 9.1 Atualizações do sistema com janela de manutenção · M · P2
- **Proposta.** Lista das atualizações pendentes com origem e se são de segurança, «Atualizar agora» ou «Agendar para hoje às 04:00», reinício agendado quando necessário, e um resumo no dia seguinte (o que mudou, se os sites voltaram).
- **Porque interessa.** O passo «reinício necessário» é dos mais adiados em servidores pequenos.

### 9.2 Separadores do Servidor agrupados · S · P2
- **Proposta.** Os 15 separadores passam a três grupos (Recursos · Sistema · Operação), em linha com 1.1.

---

## 10. Atualizações do painel e instalação

### 10.1 Canal estável por versões · M · P1
- **Problema.** Na fase 0.x o painel segue cada commit da `main`. Para quem instalou o painel e não acompanha o desenvolvimento, cada commit é uma atualização proposta.
- **Proposta.** Dois canais: **Estável** (só versões etiquetadas `v0.9.x`, com as notas da versão) por omissão para novas instalações, e **Desenvolvimento** (cada commit), como hoje. Quem já está instalado mantém o canal atual até mudar.
- **Porque interessa.** Previsibilidade: sabe-se o que se instala e quando.

### 10.2 Reparar o que a atualização do painel não muda · M · P1
- **Problema.** Várias versões pediram «corre o comando de instalação outra vez» (unidade systemd, `panel.env`, pacotes, `xdc-screen`). O painel já faz isto sozinho para o ecrã do servidor (0.8.2), mas não para o resto.
- **Proposta.** *Definições → Instalação* compara o que está instalado com o que a versão espera (unidade, limites, pacotes, timers, regras sudo) e mostra «Reparar» com a lista exata do que vai mudar, sem tocar em projetos.
- **Porque interessa.** Ninguém precisa de voltar ao SSH depois de uma atualização.

### 10.3 Documentação e interface com os mesmos números · S · P1
- **Problema.** O README diz que as atualizações se verificam a cada 30 s ou 5 min; a interface oferece 15 min a 1 dia. Mesmo problema com as cópias do painel (5.3).
- **Proposta.** Rever estes valores e gerar as tabelas do README a partir das mesmas constantes, ou corrigir à mão.

### 10.4 Notas da versão no idioma do utilizador · S · P2
- **Proposta.** Ao propor uma atualização, mostrar a entrada do CHANGELOG da versão (traduzida quando existir), com destaque para «depois de atualizar, faz…».

---

## 11. Interface e qualidade

### 11.1 Textos da marca sem frases estranhas · S · P2
- **Problema.** Ao substituir «XDC Control» pelo nome da marca escolhida aparecem frases como «O X Delta Core cria o utilizador isolado» ou «auth_request ao X Delta Core por loopback», onde a marca aparece no lugar de «o painel».
- **Proposta.** Textos que falam do produto como ator usam «o painel»; a marca fica no cabeçalho, título, início de sessão e ecrã do servidor.

### 11.2 Carregamento progressivo em todas as páginas · S · P2
- **Problema.** A página de um projeto leva cerca de 3 s até ter conteúdo, Domínios e Rede cerca de 1 s.
- **Proposta.** Esqueletos com o tamanho final, dados em cache mostrados logo e atualizados ao fundo (o padrão da Visão geral), e medir o tempo de cada página num teste automático.

### 11.3 Revisão em telemóvel e acessibilidade · M · P3
- **Proposta.** (Os problemas concretos estão na secção 12; isto é o que sobra.) Passagem por todas as páginas a 390 px com as novas secções (1.1), alvos de toque, leitura por leitor de ecrã dos gráficos (resumo em texto) e contraste no tema claro.

---

## 12. Auditoria de interface (Apple HIG e Liquid Glass)

Comparação com as Human Interface Guidelines da Apple e com o estilo Liquid Glass que o painel já segue (vidro só na navegação, materiais normais no conteúdo, cantos concêntricos, botões em cápsula, letra do sistema). Feita em todas as páginas do painel real, em leitura, com medições no navegador (estilos calculados, contraste, alvos de toque, foco, larguras de 375 px e cerca de 800 px, tema escuro e claro), e comparada com `web/` (`style.css`, `xdc.css`, `glass.css`, `apple.css`, `core.js`, `theme.js`). Fica de fora o campo do código de 2FA, que a sessão principal já está a mudar na 0.8.18.

**O que já está bem e deve ficar:** o conteúdo não usa vidro (só o cabeçalho de estado dos cartões de Sites tem `blur(8px)`), como pede o Liquid Glass. Os diálogos usam o `<dialog>` nativo com `showModal()`, por isso o foco fica preso no diálogo e o Esc fecha. Há um anel de foco visível de 3 px na cor de destaque em ligações e botões. A largura de 375 px não tem deslocamento horizontal em nenhuma página, porque as tabelas largas ficam dentro de contentores com scroll. O texto do conteúdo passou o contraste AA nas páginas medidas, nos dois temas. Os gráficos e diálogos respeitam `prefers-reduced-motion`, e o vidro respeita `prefers-reduced-transparency`.

### 12.1 Escala tipográfica · todas as páginas · M · P1
- **Problema.** Nas páginas medidas há cerca de 20 tamanhos de letra diferentes entre 10 e 15,2 px, muitos fracionários (10,4 · 10,5 · 10,88 · 11,5 · 11,52 · 12,48 · 12,5 · 12,8 · 13,12 · 13,44 · 13,5 · 15,2…). Na Visão geral há 25 textos a 11,52 px e 12 a 10 px. As folhas de estilo têm 38 + 28 + 26 valores distintos de `font-size`. Os textos a 10 px ficam abaixo do mínimo de 11 pt das HIG.
- **Proposta.** Uma escala de 8 tokens com nomes iguais aos estilos das HIG (`--t-caption2` 11, `caption` 12, `footnote` 13, `body` 15, `headline` 15 semibold, `title3` 20, `title2` 22, `title1` 28), aplicada por classe e não por tamanho solto. Nenhum texto abaixo de 11 px, números tabulares (`font-variant-numeric: tabular-nums`) nos contadores e tabelas.
- **Porque interessa.** Leitura mais calma, hierarquia clara e menos CSS.

### 12.2 Raios de canto e concentricidade · todas as páginas · S · P1
- **Problema.** Os cartões usam 18 px quase em todo o lado, mas *Servidor pronto* usa 8 px. Na mesma página há botões com 999 px, 12 px, 8 px, 6 px e 0 px (na Visão geral: 12, 6, 999 e 8; em Definições: 6, 999 e 20). O campo «Filtrar projetos» em Sites tem cantos quase retos ao lado de chips em cápsula. O CSS tem mais de 25 raios escritos à mão (de 2 a 26 px), além dos tokens `--r-card`, `--r-ctl` e `--r-pill` que já existem em `glass.css`.
- **Proposta.** Só três tokens: `--r-card` (cartão), `--r-ctl` (campo, linha de lista, botão quadrado) e `--r-pill` (botões e chips). Elementos dentro de um cartão usam a regra concêntrica: raio interior = raio exterior − margem interior. Trocar os valores soltos pelos tokens.
- **Porque interessa.** É o traço mais visível do Liquid Glass, e hoje é o que mais denuncia peças de épocas diferentes.

### 12.3 Quatro folhas de estilo sobrepostas · L · P2
- **Problema.** `style.css` (60 KB), `xdc.css` (113 KB), `glass.css` (18 KB) e `apple.css` (71 KB) carregam todas e redefinem as mesmas peças por cima umas das outras, com 22 `!important`. É por isso que os mesmos componentes saem com medidas diferentes (12.1, 12.2, 12.4).
- **Proposta.** Um ficheiro de tokens (cor, tipo, raio, espaço, material), um de componentes (botão, cartão, campo, tabela, separador, chip, diálogo) e um por página só para o que é exclusivo dela. Remover as regras mortas e os `!important`. Fazer por fases, componente a componente, com capturas antes e depois.
- **Porque interessa.** Menos peso a carregar e uma correção visual passa a aplicar-se em todo o lado.

### 12.4 Tamanhos de botão · todas as páginas · S · P1
- **Problema.** Medem-se botões com 17, 24, 26, 28, 31, 32, 38 e 54 px de altura. Em *Serviços*, os 25 cabeçalhos de ordenação da tabela são botões com 17 px de altura e cantos retos.
- **Proposta.** Três tamanhos (pequeno 28 px, normal 36 px, grande 44 px) e botão só de ícone com 32 px. Cabeçalhos ordenáveis com a altura da linha e indicação `aria-sort`, que hoje só aparece em 2 sítios.

### 12.5 Barra de topo em larguras médias · S · P1
- **Problema.** A cerca de 800 px de largura a barra de topo parte-se em duas linhas: a pesquisa fica na primeira e os botões passam para a segunda. A cápsula dos temas fica cortada e só mostra uma bola. O ponto de notificação do sino tapa o próprio ícone.
- **Proposta.** Entre 700 e 1100 px a pesquisa encolhe para um botão-ícone (o `Ctrl K` continua), e os temas saem da barra para um menu de aparência (ver 12.14). O contador do sino fica no canto, sem tapar o desenho.

### 12.6 Ações destrutivas em destaque · Servidor, página do projeto, diálogos · S · P1
- **Problema.** No cabeçalho do *Servidor*, «Reiniciar» é um botão vermelho logo ao lado de «Exportar inventário». No cabeçalho de cada projeto, «Desligar site» e «Rollback» estão ao mesmo nível de «Publicar». No diálogo de confirmação, quando a ação é perigosa e não pede para escrever o nome, o foco vai para o botão vermelho (`UI.confirm` em `core.js`), e um Enter por engano confirma.
- **Proposta.** Seguindo as HIG, as ações destrutivas passam para um menu «Mais» (⋯) no cabeçalho e a ação principal fica sozinha (Publicar, Abrir). Em confirmações perigosas o foco inicial vai para «Cancelar».

### 12.7 Erros nos formulários · todos os assistentes e diálogos · M · P1
- **Problema.** Os erros aparecem num só parágrafo `.form-error` no fundo do diálogo. Não há nenhum `aria-invalid` nem `aria-describedby` no código, por isso um leitor de ecrã não liga o erro ao campo, e quem não vê o fundo do diálogo não sabe o que falhou.
- **Proposta.** No construtor de formulários de `core.js`: erro por campo, logo por baixo do campo, com `aria-invalid` e `aria-describedby`; ao submeter, o foco vai para o primeiro campo com erro. Texto de ajuda também ligado por `aria-describedby`. O erro geral do servidor fica no topo, com `role="alert"`.

### 12.8 Gaveta de notificações · todas as páginas · S · P2
- **Problema.** A gaveta continua aberta quando se muda de página. Tem um ✕ no topo e um «Fechar» no rodapé que fazem a mesma coisa. O separador chama-se «Alertas 2», mas os dois itens estão em «Conselhos».
- **Proposta.** Fechar ao navegar e devolver o foco ao sino. Tirar o «Fechar» do rodapé e deixar só «Histórico completo». Separador «Alertas» só com alertas, e os conselhos noutra secção sem número no sino.

### 12.9 Estados vazio, a carregar e com erro · Containers, APIs, Bases de dados, página do projeto · M · P1
- **Problema.** Sem Docker, *Containers* mostra 10 contadores a zero antes da mensagem «Docker não detetado». *APIs protegidas* faz o mesmo sem nenhuma API. Há esqueletos de carregamento no código (36 usos), mas *Bases de dados* (~2,9 s) e a página do projeto (~3 s) ficam vazias enquanto carregam. Não há `aria-busy` em nenhum sítio. Não consegui ver o estado de erro sem provocar uma falha.
- **Proposta.** Três componentes comuns:
  - **Vazio:** ícone, uma frase e uma ação, no lugar dos contadores.
  - **A carregar:** esqueleto com a forma final e `aria-busy="true"`.
  - **Erro:** cartão com a causa e «Tentar de novo», sem deixar a página em branco.

  Usá-los em todas as páginas, e um teste que abra cada página com a API a falhar.

### 12.10 Títulos e estrutura · Servidor pronto, Domínios, APIs, Containers · S · P2
- **Problema.**
  - *Servidor pronto* não tem nenhum título `h1` a `h4` no conteúdo.
  - *Domínios e SSL* tem só o `h1`, sem `h2` nas secções.
  - *APIs protegidas* e *Containers* passam de `h1` para `h3`.
- **Proposta.** Um `h1` por página, `h2` por secção e cartões com `h3`, para que um leitor de ecrã possa saltar entre secções. O título do cartão é o nome acessível da região (`aria-labelledby`).

### 12.11 Alvos de toque no telemóvel · Serviços, Visão geral, Bases de dados, projeto · M · P1
- **Problema.** A 375 px há muitos alvos com menos de 32 px de altura: 38 em *Serviços*, 12 na *Visão geral*, 11 em *Bases de dados* e 9 na página do projeto. As HIG pedem 44 pt em ecrãs táteis.
- **Proposta.** Com `@media (pointer: coarse)`, botões, linhas de lista, chips e ícones com pelo menos 44 px de área tocável, mesmo que o desenho continue pequeno (margem invisível). Tabelas longas passam a lista de cartões no telemóvel.

### 12.12 Separadores no telemóvel · Servidor, página do projeto, Rede · S · P1
- **Problema.** A 375 px os 14 separadores do *Servidor* partem-se num bloco de 181 px de altura, e o conteúdo começa abaixo dos 600 px. A página do projeto tem 11 separadores, e acontece o mesmo.
- **Proposta.** No telemóvel, uma faixa de separadores com deslocamento horizontal, o separador ativo centrado e uma sombra a indicar que há mais. Em alternativa, um seletor «Secção» no topo. Liga com o agrupamento proposto em 9.2.

### 12.13 Campos de pesquisa e filtro · barra de topo, Sites · S · P2
- **Problema.** A 375 px a pesquisa global aparece como uma barra vazia, sem texto nem atalho. Em Sites, o campo «Filtrar projetos» tem a borda direita cortada e um raio diferente do resto (12.2).
- **Proposta.** Campo de pesquisa com o texto «Procurar» e o ícone. Botão para limpar o campo. Mesmo componente e mesmo raio em todos os filtros.

### 12.14 Aparência: claro, escuro e automático separados da cor · Definições, barra de topo · M · P1
- **Problema.** Por omissão o painel abre sempre escuro (`theme.js`). A preferência do sistema só é seguida no tema «personalizado» com modo automático. O modo claro é um dos temas de cor («claro»), por isso não se pode ter claro com a cor esmeralda ou âmbar. `prefers-contrast` só é tratado em 3 regras de `apple.css`.
- **Proposta.** Duas escolhas independentes: **Aparência** (Automático, que passa a ser o padrão em novas instalações, Claro ou Escuro) e **Cor de destaque** (os temas atuais). Uma variante de contraste aumentado (bordas mais escuras, texto secundário mais forte, vidro opaco) quando o sistema a pede. As instalações existentes mantêm o que escolheram.
- **Porque interessa.** As HIG pedem que a aplicação siga a aparência do sistema, e hoje quem usa modo claro no computador abre um painel escuro.

### 12.15 Movimento · tour, gráficos, páginas públicas · S · P2
- **Problema.** Os gráficos e os diálogos respeitam o movimento reduzido. `tour.js` não tem nenhuma verificação, e o tour usa um destaque animado.
- **Proposta.** Rever cada animação com movimento reduzido ativo, e no tour trocar o deslizar por um desvanecer. Opção «Reduzir movimento» nas Definições do painel, para quem não a tem no sistema operativo.

### 12.16 Pré-visualizações dos sites · Sites · S · P2
- **Problema.** Num projeto com «Acesso privado», o cartão mostra a captura da página «Acesso não autorizado». Nomes longos ficam cortados no cartão («api.exemp…»), e as ações do cartão são só ícones.
- **Proposta.** Quando a captura dá 401 ou 403, mostrar o favicon e o nome num fundo neutro, com «Pré-visualização indisponível · acesso privado». Nome completo numa dica ao passar o rato ou focar, e cada ícone com dica (já têm `aria-label`).

### 12.17 Foco visível uniforme · todos os campos · S · P3
- **Problema.** Ligações e botões mostram o anel de 3 px na cor de destaque. Os campos de texto mostram só uma sombra interior, menos visível.
- **Proposta.** O mesmo anel em todos os controlos, com `outline-offset: 2px`, e uma cor que mantenha 3:1 sobre o fundo nos dois temas e no contraste aumentado.

### 12.18 Teste automático de acessibilidade · S · P2
- **Proposta.** Juntar aos testes uma volta por todas as páginas que verifica contraste, nomes acessíveis, títulos, alvos de toque e largura a 375 px (como as medições desta auditoria), para que nada disto volte a aparecer sem se notar.

---

## Proposta de âmbito para a 0.9

**Tema da versão: «ver o estado e agir sem procurar».** Arrumar o menu, dizer a verdade sobre o estado em todas as páginas, alertas que chegam onde o utilizador está, as proteções que faltam (2FA obrigatório, chave de backup, portas expostas) e uma interface coerente com as HIG em tipo, cantos, botões, estados e telemóvel.

| # | Item | Tam. |
|---|---|---|
| 1.1 | Menu com Backups e Monitorização próprios | M |
| 1.2 | Barra lateral com estado | S |
| 1.4 | Endereço direto para cada subpágina | S |
| 2.1 | Faixa «Estado do servidor» na Visão geral | M |
| 2.2 | Estados consistentes dos sites | S |
| 2.5 | Acertos de texto | S |
| 3.3 | Atalhos que se aplicam ao projeto | S |
| 4.1 | Bases de dados mais rápida | S |
| 4.2 | Números das bases que batem certo | S |
| 4.3 | Restaurar uma base a partir do backup automático | M |
| 5.1 | Página de Backups com histórico | M |
| 5.2 | Chave de recuperação guiada | S |
| 5.3 | Uma só regra para as cópias do painel | S |
| 6.1 | Mais canais de alerta | M |
| 6.2 | Regras de alerta e janelas de manutenção | M |
| 7.1 | Portas de projetos expostas sem necessidade | S |
| 7.2 | Contadores de Domínios | S |
| 8.1 | 2FA obrigatório e passkeys | M |
| 10.1 | Canal estável por versões | M |
| 10.2 | Reparar o que a atualização não muda | M |
| 10.3 | Documentação e interface com os mesmos números | S |
| 12.1 | Escala tipográfica (nada abaixo de 11 px) | M |
| 12.2 | Raios de canto com três tokens e regra concêntrica | S |
| 12.4 | Três tamanhos de botão | S |
| 12.5 | Barra de topo em larguras médias | S |
| 12.6 | Ações destrutivas fora de destaque, foco em «Cancelar» | S |
| 12.7 | Erros por campo nos formulários | M |
| 12.9 | Estados vazio, a carregar e com erro | M |
| 12.11 | Alvos de toque de 44 px no telemóvel | M |
| 12.12 | Separadores com deslocamento no telemóvel | S |
| 12.14 | Aparência automática separada da cor | M |

Aproximadamente 16 itens S e 15 itens M. A auditoria de interface (12.x) faz-se melhor depois de 1.1 (menu novo), para não rever duas vezes as mesmas páginas, e 12.1, 12.2 e 12.4 de uma só vez, porque mexem nas mesmas regras de CSS. Se faltar tempo, os primeiros a sair são 8.1 (passkeys, mantendo só o 2FA obrigatório), 6.1 (ficar só com webhook genérico + ntfy + Discord) e 12.11 (passa a P2).

**Entram se houver tempo (P2):** 1.3, 1.5, 2.3, 2.4, 3.1, 3.2, 3.4, 3.5, 4.4, 5.4, 6.3, 6.4, 6.5, 6.6, 8.2, 8.3, 8.4, 9.1, 9.2, 10.4, 11.1, 11.2, 12.3, 12.8, 12.10, 12.13, 12.15, 12.16, 12.18.

**Ficam para depois da 0.9 (P3):** 3.6 clonar projeto, 4.5 acesso externo temporário às bases, 6.7 retenção de métricas configurável, 7.3 listas de bloqueio e bloqueio por país, 7.4 outros fornecedores de DNS, 11.3 revisão em telemóvel e acessibilidade (em boa parte coberta agora por 12.x), 12.17 foco visível uniforme. Candidatos naturais à 0.10: 3.1 (publicação sem interrupção), 8.2 (acesso por projeto) e 3.4 (modelos de projeto), que são L e mudam bastante código.

### Estado (2026-12-06)

**Feito (primeira parte, ver CHANGELOG «0.9.0»):** 2.2 estados consistentes dos sites, 2.5 acertos de texto, 5.3 uma só regra para as cópias do painel, 6.1 mais canais de alerta (webhook genérico assinado, Discord, Slack, Teams, ntfy, Gotify), 8.1 2FA obrigatório (sem passkeys), 1.2 barra lateral com estado (contadores por página), 12.6 foco em «Cancelar» nas confirmações destrutivas (o menu «Mais» fica por fazer), 12.7 erros ligados ao campo (`aria-invalid`, `aria-describedby`, `role="alert"`), 12.14 aparência automática separada da cor (sem a variante de contraste aumentado). Fora da lista: estados do site «Offline / Em desenvolvimento / Desligado» e páginas públicas que nunca se recarregam.

**Feito (segunda parte):** 1.1 menu com Monitorização e Backups (endereços antigos redirecionam), 1.4 endereço direto de cada separador (confirmado no navegador), 2.1 faixa «Estado do servidor», 4.2 números das bases, 5.2 aviso da chave de recuperação, 7.1 portas internas de projetos, 7.2 contadores de Domínios, 12.1 (legendas a 11 px nos gráficos e tabelas, números tabulares), 12.2 raio dos campos de filtro, 12.4 três alturas de botão, 12.5 pesquisa da barra de topo em larguras médias, 12.6 menu «Mais» (⋯), 12.9 Containers sem Docker, 12.11 alvos de 44 px, 12.12 separadores que deslizam no telemóvel, 12.17 anel de foco nos campos.

**Falta da proposta P1:** 3.3 atalhos por modo de publicação, 4.1 Bases de dados mais rápida, 4.3 restaurar uma base a partir do backup automático, 5.1 histórico na página de Backups, 6.2 regras de alerta e janelas de manutenção, 10.1 canal estável por versões, 10.2 «Reparar» a instalação, 10.3 números do README, 12.9 nas restantes páginas (APIs, Bases, projeto), passkeys de 8.1, contraste aumentado de 12.14.

**Garantia para quem já tem o painel instalado:** nenhum item da 0.9 altera projetos, bases, domínios, regras de firewall ou unidades dos sites sem o utilizador carregar num botão. As mudanças de menu mantêm os endereços antigos; as novas proteções (2FA obrigatório, portas só em 127.0.0.1, limites de recursos, canal estável) começam desligadas ou mantêm o comportamento atual em instalações existentes, e são propostas na faixa de estado.

## Estado · 0.9.1 (2026-12-06)

Feito na 0.9.1:
- **Monitorização → Visitas** (novo, pedido do utilizador): todos os sites juntos ou um a um, 24 h / 7 / 30 / 90 dias / todo o tempo, países, páginas, origens, IPs, domínios, dispositivos, navegadores, sistemas, respostas, visitantes novos; histórico permanente em `data/visits.sqlite` (`server/visitstats.py`, `web/pages-visits.js`).
- **Contadores das aplicações** (linhas novas numa tabela, ex.: contas criadas), só leitura.
- **Servidor TURN gerido** (`server/turn.py`, `web/pages-turn.js`): coturn só UDP, sem STUN público, credenciais temporárias, rede interna e o próprio servidor vedados, limites e isolamento systemd.
- **Estados do site corrigidos**: mudar entre Offline / Em desenvolvimento / Desligado recarrega o Nginx; página aberta troca o texto sem recarregar; textos próprios em operações, histórico, monitorização e faixa de estado.
- **6.2 (parte) Janela de manutenção** dos alertas.
- **8.4 Aviso antes de a sessão expirar** com «Continuar sessão» (limite 3× / 72 h).

Fica para a 1.0 (por ordem): 4.3 restaurar uma base a partir do backup automático, 5.1 histórico de backups visível, 6.2 regras de alerta configuráveis por métrica, 8.1 passkeys, 1.5 paleta de comandos com ações, 3.3 atalhos por projeto, 10.1–10.3 canal estável, reparação e documentação com os mesmos números.

## Estado · 0.9.2 (2026-12-10)

Feito na 0.9.2 (ver CHANGELOG «0.9.2»), confirmado no código:
- **10.1 Canal estável (parte)**: *Definições → Atualizações do painel* passa a ter o canal «estável», que segue só a última versão publicada no GitHub com etiqueta `vX.Y.Z` (sem rascunhos nem pré-versões). O canal que segue cada commit da `main` continua a ser o predefinido (`server/gitops.py`, `server/panel.py`); tornar o estável o predefinido das instalações novas fica por fazer.
- **Instalação automática opcional** das atualizações do painel, desligada por omissão.
- **Verificações antes de uma atualização substituir ficheiros**: pelo menos 128 MiB livres na pasta de dados e na do painel, e uma cópia dos dados do painel; se a cópia falhar, a atualização é cancelada.
- **Resumo da Vigil** com a data do último deploy e o estado do último reinício de cada projeto (`server/vigil.py`).

Continua por fazer, como na 0.9.1: 4.3, 5.1, 6.2 (regras por métrica), 8.1 (passkeys), 1.5 (ações na paleta), 3.3, 10.1 (canal estável como predefinido), 10.2 e 10.3 (nenhum destes foi encontrado no código da 0.9.2, exceto a parte do canal estável acima).

<img src="assets/v1/footer-pt.svg" width="100%" alt="XDC Keel, da X Delta Core. Faro, Portugal. XDC Source-Available License 1.0."/>
