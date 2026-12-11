/* XDC Keel - (c) 2026 X Delta Core - XDC-SIG:18bd6f01ea0c7ce5 - XDC Source-Available License 1.0: free to use, no modification, no resale - github.com/X-Delta-Core/xdc-keel.server */
'use strict';
/* XDC Control — idiomas. Sistema mínimo e leve: o painel está escrito em português e este ficheiro troca os textos
   conhecidos por tabela (texto exato → tradução) no navegador. Não há pedidos extra, nem ficheiros por idioma, nem bibliotecas.
   O texto que não estiver na tabela fica em português, por isso nada se estraga. Para acrescentar texto, basta uma linha em ROWS. */

const I18N_LANGS = { pt: 'Português (Portugal)', 'pt-br': 'Português (Brasil)', en: 'English', es: 'Español', fr: 'Français', de: 'Deutsch' };
/* O português do Brasil não tem coluna: é obtido por regras (i18n-br.js). */
const I18N_COLUMNS = ['pt', 'en', 'es', 'fr', 'de'];
/* Conteúdo que é dado do utilizador ou do servidor e nunca se reescreve. */
const I18N_KEEP = 'script,style,code,pre,textarea,.xterm,.mono,[translate="no"],.db-data td,.fm-name,.db-card strong,.table-name strong,.server-row strong';
/* [pt, en, es, fr, de] */
const I18N_ROWS = [
  ['Monitorização', 'Monitoring', 'Monitorización', 'Supervision', 'Überwachung'],
  ['Visão geral', 'Overview', 'Resumen', 'Vue d’ensemble', 'Übersicht'],
  ['Servidor', 'Server', 'Servidor', 'Serveur', 'Server'],
  ['Aplicações', 'Applications', 'Aplicaciones', 'Applications', 'Anwendungen'],
  ['Sites e aplicações', 'Sites & apps', 'Sitios y apps', 'Sites et apps', 'Websites & Apps'],
  ['APIs protegidas', 'Protected APIs', 'APIs protegidas', 'API protégées', 'Geschützte APIs'],
  ['Tamanho da página', 'Page size', 'Tamaño de página', 'Taille de page', 'Seitengröße'],
  ['Todas', 'All', 'Todas', 'Toutes', 'Alle'],
  ['de', 'of', 'de', 'sur', 'von'],
  ['Página', 'Page', 'Página', 'Page', 'Seite'],
  ['para', 'to', 'a', 'à', 'bis'],
  ['filtrados de', 'filtered from', 'filtrados de', 'filtrés sur', 'gefiltert aus'],
  ['Primeira página', 'First page', 'Primera página', 'Première page', 'Erste Seite'],
  ['Página anterior', 'Previous page', 'Página anterior', 'Page précédente', 'Vorherige Seite'],
  ['Página seguinte', 'Next page', 'Página siguiente', 'Page suivante', 'Nächste Seite'],
  ['Última página', 'Last page', 'Última página', 'Dernière page', 'Letzte Seite'],
  ['Bases de dados', 'Databases', 'Bases de datos', 'Bases de données', 'Datenbanken'],
  ['Serviços', 'Services', 'Servicios', 'Services', 'Dienste'],
  ['Rede', 'Network', 'Red', 'Réseau', 'Netzwerk'],
  ['Rede e firewall', 'Network & firewall', 'Red y cortafuegos', 'Réseau et pare-feu', 'Netzwerk & Firewall'],
  ['Domínios e SSL', 'Domains & SSL', 'Dominios y SSL', 'Domaines et SSL', 'Domains & SSL'],
  ['Domínios', 'Domains', 'Dominios', 'Domaines', 'Domains'],
  ['Sistema', 'System', 'Sistema', 'Système', 'System'],
  ['Consola', 'Console', 'Consola', 'Console', 'Konsole'],
  ['Definições', 'Settings', 'Ajustes', 'Réglages', 'Einstellungen'],
  ['Geral', 'General', 'General', 'Général', 'Allgemein'],
  ['Aparência e marca', 'Appearance & brand', 'Apariencia y marca', 'Apparence et marque', 'Darstellung & Marke'],
  ['Atualizações do painel', 'Panel updates', 'Actualizaciones del panel', 'Mises à jour du panneau', 'Panel-Updates'],
  ['Cópias do painel', 'Panel backups', 'Copias del panel', 'Sauvegardes du panneau', 'Panel-Backups'],
  ['Segurança e sessões', 'Security & sessions', 'Seguridad y sesiones', 'Sécurité et sessions', 'Sicherheit & Sitzungen'],
  ['Logs do sistema', 'System logs', 'Registros del sistema', 'Journaux système', 'Systemprotokolle'],
  ['Auditoria', 'Audit log', 'Auditoría', 'Audit', 'Audit-Protokoll'],
  ['Tarefas e operações', 'Tasks & operations', 'Tareas y operaciones', 'Tâches et opérations', 'Aufgaben & Vorgänge'],
  ['Instalação', 'Installation', 'Instalación', 'Installation', 'Installation'],
  ['Resumo', 'Summary', 'Resumen', 'Résumé', 'Zusammenfassung'],
  ['Memória', 'Memory', 'Memoria', 'Mémoire', 'Speicher'],
  ['Armazenamento', 'Storage', 'Almacenamiento', 'Stockage', 'Speicher (Disk)'],
  ['Processos', 'Processes', 'Procesos', 'Processus', 'Prozesse'],
  ['Ajustes', 'Tuning', 'Optimización', 'Optimisation', 'Optimierung'],
  ['Manutenção', 'Maintenance', 'Mantenimiento', 'Maintenance', 'Wartung'],
  ['Tarefas agendadas', 'Scheduled tasks', 'Tareas programadas', 'Tâches planifiées', 'Geplante Aufgaben'],
  ['Acessos SSH', 'SSH access', 'Accesos SSH', 'Accès SSH', 'SSH-Zugänge'],
  ['Disponibilidade', 'Uptime', 'Disponibilidad', 'Disponibilité', 'Verfügbarkeit'],
  ['Firewall', 'Firewall', 'Cortafuegos', 'Pare-feu', 'Firewall'],
  ['Portas', 'Ports', 'Puertos', 'Ports', 'Ports'],
  ['Ligações', 'Connections', 'Conexiones', 'Connexions', 'Verbindungen'],
  ['Interfaces', 'Interfaces', 'Interfaces', 'Interfaces', 'Schnittstellen'],
  ['Imagens', 'Images', 'Imágenes', 'Images', 'Images'],
  ['Volumes', 'Volumes', 'Volúmenes', 'Volumes', 'Volumes'],
  ['Redes', 'Networks', 'Redes', 'Réseaux', 'Netzwerke'],
  ['Instalados', 'Installed', 'Instalados', 'Installés', 'Installiert'],
  ['Catálogo', 'Catalog', 'Catálogo', 'Catalogue', 'Katalog'],
  ['Atualizações', 'Updates', 'Actualizaciones', 'Mises à jour', 'Updates'],
  ['Guardar', 'Save', 'Guardar', 'Enregistrer', 'Speichern'],
  ['Cancelar', 'Cancel', 'Cancelar', 'Annuler', 'Abbrechen'],
  ['Fechar', 'Close', 'Cerrar', 'Fermer', 'Schließen'],
  ['Apagar', 'Delete', 'Eliminar', 'Supprimer', 'Löschen'],
  ['Editar', 'Edit', 'Editar', 'Modifier', 'Bearbeiten'],
  ['Atualizar', 'Refresh', 'Actualizar', 'Actualiser', 'Aktualisieren'],
  ['Remover', 'Remove', 'Quitar', 'Retirer', 'Entfernen'],
  ['Seguinte', 'Next', 'Siguiente', 'Suivant', 'Weiter'],
  ['Anterior', 'Back', 'Anterior', 'Précédent', 'Zurück'],
  ['Terminar', 'Finish', 'Terminar', 'Terminer', 'Fertig'],
  ['Terminar sessão', 'Sign out', 'Cerrar sesión', 'Se déconnecter', 'Abmelden'],
  ['Notificações', 'Notifications', 'Notificaciones', 'Notifications', 'Benachrichtigungen'],
  ['Em direto', 'Live', 'En vivo', 'En direct', 'Live'],
  ['Novo projeto', 'New project', 'Nuevo proyecto', 'Nouveau projet', 'Neues Projekt'],
  ['Nova tarefa', 'New task', 'Nueva tarea', 'Nouvelle tâche', 'Neue Aufgabe'],
  ['Novo utilizador', 'New user', 'Nuevo usuario', 'Nouvel utilisateur', 'Neuer Benutzer'],
  ['Adicionar chave', 'Add key', 'Añadir clave', 'Ajouter une clé', 'Schlüssel hinzufügen'],
  ['Ativa', 'Active', 'Activa', 'Active', 'Aktiv'],
  ['Pausada', 'Paused', 'Pausada', 'En pause', 'Pausiert'],
  ['Ativo', 'Active', 'Activo', 'Actif', 'Aktiv'],
  ['Inativo', 'Inactive', 'Inactivo', 'Inactif', 'Inaktiv'],
  ['Visto', 'Seen', 'Visto', 'Vu', 'Gesehen'],
  ['Procurar páginas, sites e ações…', 'Search pages, sites and actions…', 'Buscar páginas, sitios y acciones…', 'Rechercher pages, sites et actions…', 'Seiten, Websites und Aktionen suchen…'],
  ['Tour guiado', 'Guided tour', 'Recorrido guiado', 'Visite guidée', 'Geführte Tour'],
  ['Saltar tour', 'Skip tour', 'Omitir recorrido', 'Passer la visite', 'Tour überspringen'],
  ['Agora não', 'Not now', 'Ahora no', 'Pas maintenant', 'Nicht jetzt'],
  ['Começar o tour · 2 min', 'Start the tour · 2 min', 'Empezar el recorrido · 2 min', 'Démarrer la visite · 2 min', 'Tour starten · 2 Min.'],
  ['Bem-vindo ao XDC Control', 'Welcome to XDC Control', 'Bienvenido a XDC Control', 'Bienvenue dans XDC Control', 'Willkommen bei XDC Control'],
  ['Menu principal', 'Main menu', 'Menú principal', 'Menu principal', 'Hauptmenü'],
  ['Pesquisa rápida (Ctrl K)', 'Quick search (Ctrl K)', 'Búsqueda rápida (Ctrl K)', 'Recherche rapide (Ctrl K)', 'Schnellsuche (Strg K)'],
  ['Preferências gerais', 'General preferences', 'Preferencias generales', 'Préférences générales', 'Allgemeine Einstellungen'],
  ['Aplicam-se a todo o painel.', 'They apply to the whole panel.', 'Se aplican a todo el panel.', 'S’appliquent à tout le panneau.', 'Gelten für das gesamte Panel.'],
  ['Idioma', 'Language', 'Idioma', 'Langue', 'Sprache'],
  ['Duração da sessão', 'Session length', 'Duración de la sesión', 'Durée de la session', 'Sitzungsdauer'],
  ['Email para certificados HTTPS', 'Email for HTTPS certificates', 'Correo para certificados HTTPS', 'E-mail pour les certificats HTTPS', 'E-Mail für HTTPS-Zertifikate'],
  ['Espaço em disco', 'Disk space', 'Espacio en disco', 'Espace disque', 'Speicherplatz'],
  ['Limpeza segura', 'Safe cleanup', 'Limpieza segura', 'Nettoyage sûr', 'Sichere Bereinigung'],
  ['Limpar selecionados', 'Clean selected', 'Limpiar seleccionados', 'Nettoyer la sélection', 'Auswahl bereinigen'],
  ['Pastas que mais ocupam', 'Largest folders', 'Carpetas que más ocupan', 'Plus gros dossiers', 'Größte Ordner'],
  ['Libertável', 'Reclaimable', 'Liberable', 'Récupérable', 'Freigebbar'],
  ['Limpo', 'Clean', 'Limpio', 'Propre', 'Sauber'],
  ['Reiniciar…', 'Restart…', 'Reiniciar…', 'Redémarrer…', 'Neustart…'],
  ['Reiniciar ou desligar o servidor', 'Restart or shut down the server', 'Reiniciar o apagar el servidor', 'Redémarrer ou éteindre le serveur', 'Server neu starten oder herunterfahren'],
  ['Aplica atualizações do kernel e liberta memória. Os sites e serviços voltam sozinhos quando o sistema arranca, normalmente em 1 a 3 minutos.', 'Applies kernel updates and frees memory. Sites and services come back on their own when the system boots, usually within 1 to 3 minutes.', 'Aplica actualizaciones del kernel y libera memoria. Los sitios y servicios vuelven solos cuando el sistema arranca, normalmente en 1 a 3 minutos.', 'Applique les mises à jour du noyau et libère la mémoire. Les sites et services reviennent seuls au démarrage, en général en 1 à 3 minutes.', 'Installiert Kernel-Updates und gibt Speicher frei. Websites und Dienste starten nach dem Hochfahren von selbst, meist in 1 bis 3 Minuten.'],
  ['Pede a tua palavra-passe', 'Asks for your password', 'Pide tu contraseña', 'Demande votre mot de passe', 'Fragt nach deinem Passwort'],
  ['Podes cancelar nos 5 segundos antes', 'You can cancel during the 5 seconds before', 'Puedes cancelar en los 5 segundos previos', 'Vous pouvez annuler pendant les 5 secondes avant', 'Du kannst in den 5 Sekunden davor abbrechen'],
  ['O painel espera e volta sozinho', 'The panel waits and reconnects by itself', 'El panel espera y vuelve solo', 'Le panneau attend et revient seul', 'Das Panel wartet und verbindet sich selbst wieder'],
  ['Sem tarefas agendadas', 'No scheduled tasks', 'Sin tareas programadas', 'Aucune tâche planifiée', 'Keine geplanten Aufgaben'],
  ['Segurança do SSH', 'SSH security', 'Seguridad de SSH', 'Sécurité SSH', 'SSH-Sicherheit'],
  ['Utilizadores e chaves', 'Users & keys', 'Usuarios y claves', 'Utilisateurs et clés', 'Benutzer & Schlüssel'],
  ['Desativar palavra-passe', 'Disable password login', 'Desactivar contraseña', 'Désactiver le mot de passe', 'Passwort-Login deaktivieren'],
  ['Configuração recomendada', 'Recommended setup', 'Configuración recomendada', 'Configuration recommandée', 'Empfohlene Konfiguration'],
  ['Aplicar selecionadas', 'Apply selected', 'Aplicar seleccionadas', 'Appliquer la sélection', 'Auswahl anwenden'],
  ['Só críticas', 'Critical only', 'Solo críticas', 'Critiques seulement', 'Nur kritische'],
  ['Todas as automáticas', 'All automatic', 'Todas las automáticas', 'Toutes les automatiques', 'Alle automatischen'],
  ['Limpar', 'Clear', 'Limpiar', 'Effacer', 'Leeren'],
  ['Crítico', 'Critical', 'Crítico', 'Critique', 'Kritisch'],
  ['Recomendado', 'Recommended', 'Recomendado', 'Recommandé', 'Empfohlen'],
  ['Opcional', 'Optional', 'Opcional', 'Facultatif', 'Optional'],
  ['Atalhos de teclado', 'Keyboard shortcuts', 'Atajos de teclado', 'Raccourcis clavier', 'Tastenkürzel'],
  ['Exportar tudo (CSV)', 'Export all (CSV)', 'Exportar todo (CSV)', 'Tout exporter (CSV)', 'Alles exportieren (CSV)'],
  ['Versão instalada', 'Installed version', 'Versión instalada', 'Version installée', 'Installierte Version'],
  ['Ícones e cores', 'Icons & colors', 'Iconos y colores', 'Icônes et couleurs', 'Symbole & Farben'],
  ['Pronto!', 'All set!', '¡Listo!', 'C’est prêt !', 'Fertig!'],
  ['Utilizadores e 2FA', 'Users & 2FA', 'Usuarios y 2FA', 'Utilisateurs et 2FA', 'Benutzer & 2FA'],
  ['Alertas', 'Alerts', 'Alertas', 'Alertes', 'Warnungen'],
  ['Preferências, marca, atualizações do painel, contas GitHub, segurança, registos e instalação.', 'Preferences, brand, panel updates, GitHub accounts, security, logs and installation.', 'Preferencias, marca, actualizaciones del panel, cuentas de GitHub, seguridad, registros e instalación.', 'Préférences, marque, mises à jour du panneau, comptes GitHub, sécurité, journaux et installation.', 'Einstellungen, Marke, Panel-Updates, GitHub-Konten, Sicherheit, Protokolle und Installation.'],
  ['Monitorização', 'Monitoring', 'Monitorización', 'Supervision', 'Überwachung'],
  ['Atualização em direto (5 s)', 'Live updates (5 s)', 'Actualización en vivo (5 s)', 'Mise à jour en direct (5 s)', 'Live-Aktualisierung (5 s)'],
  ['Período padrão dos gráficos', 'Default chart period', 'Período predeterminado de los gráficos', 'Période par défaut des graphiques', 'Standardzeitraum der Diagramme'],
  ['Retenção de métricas', 'Metrics retention', 'Retención de métricas', 'Conservation des métriques', 'Aufbewahrung der Metriken'],
  ['Recolha', 'Collection', 'Recolección', 'Collecte', 'Erfassung'],
  ['Aplica-se a novos inícios de sessão.', 'Applies to new sign-ins.', 'Se aplica a los nuevos inicios de sesión.', 'S’applique aux nouvelles connexions.', 'Gilt für neue Anmeldungen.'],
  ['Nova versão do painel disponível', 'New panel version available', 'Nueva versión del panel disponible', 'Nouvelle version du panneau disponible', 'Neue Panel-Version verfügbar'],
  ['Atualização do painel disponível', 'Panel update available', 'Actualización del panel disponible', 'Mise à jour du panneau disponible', 'Panel-Update verfügbar'],
  ['Ver alterações', 'View changes', 'Ver cambios', 'Voir les modifications', 'Änderungen ansehen'],
  ['Exportar inventário', 'Export inventory', 'Exportar inventario', 'Exporter l’inventaire', 'Inventar exportieren'],
  ['Reiniciar', 'Restart', 'Reiniciar', 'Redémarrer', 'Neustart'],
  ['Desligar', 'Shut down', 'Apagar', 'Éteindre', 'Herunterfahren'],
  ['Temperatura', 'Temperature', 'Temperatura', 'Température', 'Temperatur'],
  ['Hardware', 'Hardware', 'Hardware', 'Matériel', 'Hardware'],
  ['Domínio principal', 'Main domain', 'Dominio principal', 'Domaine principal', 'Hauptdomain'],
  ['Criar subdomínio', 'Create subdomain', 'Crear subdominio', 'Créer un sous-domaine', 'Subdomain erstellen'],
  ['Publicar stack', 'Publish stack', 'Publicar stack', 'Publier une stack', 'Stack veröffentlichen'],
  ['Nova API', 'New API', 'Nueva API', 'Nouvelle API', 'Neue API'],
  ['Criar uma base de dados', 'Create a database', 'Crear una base de datos', 'Créer une base de données', 'Datenbank erstellen'],
  ['Conta', 'Account', 'Cuenta', 'Compte', 'Konto'],
  ['Pesquisar', 'Search', 'Buscar', 'Rechercher', 'Suchen'],
  ['Continuar', 'Continue', 'Continuar', 'Continuer', 'Weiter'],
  ['Confirmar', 'Confirm', 'Confirmar', 'Confirmer', 'Bestätigen'],
  ['Copiar', 'Copy', 'Copiar', 'Copier', 'Kopieren'],
  ['Sim', 'Yes', 'Sí', 'Oui', 'Ja'],
  ['Não', 'No', 'No', 'Non', 'Nein'],
  ['Publicar stack', 'Publish stack', 'Publicar stack', 'Publier une stack', 'Stack veröffentlichen'],
  ['Nova chave', 'New key', 'Nueva clave', 'Nouvelle clé', 'Neuer Schlüssel'],
  ['Verificar agora', 'Check now', 'Comprobar ahora', 'Vérifier maintenant', 'Jetzt prüfen'],
  ['Ligar domínio externo', 'Connect external domain', 'Conectar dominio externo', 'Connecter un domaine externe', 'Externe Domain verbinden'],
  ['Ligar domínio principal', 'Connect main domain', 'Conectar dominio principal', 'Connecter le domaine principal', 'Hauptdomain verbinden'],
  ['Enviar teste', 'Send test', 'Enviar prueba', 'Envoyer un test', 'Test senden'],
  ['Criar cópia', 'Create backup', 'Crear copia', 'Créer une sauvegarde', 'Backup erstellen'],
  ['Instalar firewall', 'Install firewall', 'Instalar cortafuegos', 'Installer le pare-feu', 'Firewall installieren'],
  ['Instalar Fail2ban', 'Install Fail2ban', 'Instalar Fail2ban', 'Installer Fail2ban', 'Fail2ban installieren'],
  ['Voltar a permitir palavra-passe', 'Allow password login again', 'Volver a permitir contraseña', 'Autoriser à nouveau le mot de passe', 'Passwort-Login wieder erlauben'],
  ['Criar a primeira tarefa', 'Create the first task', 'Crear la primera tarea', 'Créer la première tâche', 'Erste Aufgabe erstellen'],
  ['Aplicar recomendações', 'Apply recommendations', 'Aplicar recomendaciones', 'Appliquer les recommandations', 'Empfehlungen anwenden'],
  ['Negar entradas', 'Deny incoming', 'Denegar entradas', 'Refuser les entrées', 'Eingehend sperren'],
  ['Permitir entradas', 'Allow incoming', 'Permitir entradas', 'Autoriser les entrées', 'Eingehend erlauben'],
  ['Nova regra', 'New rule', 'Nueva regla', 'Nouvelle règle', 'Neue Regel'],
  ['Bloquear um IP', 'Block an IP', 'Bloquear una IP', 'Bloquer une IP', 'IP sperren'],
  ['Guardar canal', 'Save channel', 'Guardar canal', 'Enregistrer le canal', 'Kanal speichern'],
  ['Ligar conta', 'Connect account', 'Conectar cuenta', 'Connecter le compte', 'Konto verbinden'],
  ['Atualizar o painel', 'Update the panel', 'Actualizar el panel', 'Mettre à jour le panneau', 'Panel aktualisieren'],
  ['Criar primeiro site', 'Create first site', 'Crear primer sitio', 'Créer le premier site', 'Erste Website erstellen'],
  ['Alterar palavra-passe', 'Change password', 'Cambiar contraseña', 'Changer le mot de passe', 'Passwort ändern'],
  ['Exportar JSON', 'Export JSON', 'Exportar JSON', 'Exporter en JSON', 'JSON exportieren'],
  ['Reverter tudo', 'Revert all', 'Revertir todo', 'Tout annuler', 'Alles zurücksetzen'],
  ['Novo monitor', 'New monitor', 'Nuevo monitor', 'Nouveau moniteur', 'Neuer Monitor'],
  ['Criar o primeiro monitor', 'Create the first monitor', 'Crear el primer monitor', 'Créer le premier moniteur', 'Ersten Monitor erstellen'],
  ['Repor predefinições', 'Reset to defaults', 'Restablecer valores', 'Rétablir les valeurs par défaut', 'Auf Standard zurücksetzen'],
  ['Guardar marca', 'Save brand', 'Guardar marca', 'Enregistrer la marque', 'Marke speichern'],
  ['Reconfigurar', 'Reconfigure', 'Reconfigurar', 'Reconfigurer', 'Neu konfigurieren'],
  ['Acesso', 'Access', 'Acceso', 'Accès', 'Zugriff'],
  ['Ficheiros', 'Files', 'Archivos', 'Fichiers', 'Dateien'],
  ['Ativar HTTPS', 'Enable HTTPS', 'Activar HTTPS', 'Activer HTTPS', 'HTTPS aktivieren'],
  ['Remover API', 'Remove API', 'Quitar API', 'Supprimer l’API', 'API entfernen'],
  ['Nova base de dados', 'New database', 'Nueva base de datos', 'Nouvelle base de données', 'Neue Datenbank'],
  ['Criar API', 'Create API', 'Crear API', 'Créer l’API', 'API erstellen'],
  ['Entrar com o GitHub', 'Sign in with GitHub', 'Entrar con GitHub', 'Se connecter avec GitHub', 'Mit GitHub anmelden'],
  ['Desativar 2FA', 'Disable 2FA', 'Desactivar 2FA', 'Désactiver la 2FA', '2FA deaktivieren'],
  ['Ativar 2FA', 'Enable 2FA', 'Activar 2FA', 'Activer la 2FA', '2FA aktivieren'],
  ['Tentar novamente', 'Try again', 'Reintentar', 'Réessayer', 'Erneut versuchen'],
  ['Abrir consola', 'Open console', 'Abrir consola', 'Ouvrir la console', 'Konsole öffnen'],
  ['Guardar backups', 'Save backups', 'Guardar copias', 'Enregistrer les sauvegardes', 'Backups speichern'],
  ['Criar projeto', 'Create project', 'Crear proyecto', 'Créer le projet', 'Projekt erstellen'],
  ['Guardar alertas', 'Save alerts', 'Guardar alertas', 'Enregistrer les alertes', 'Warnungen speichern'],
  ['Verificar', 'Check', 'Comprobar', 'Vérifier', 'Prüfen'],
  ['Atualizar tudo', 'Update all', 'Actualizar todo', 'Tout mettre à jour', 'Alles aktualisieren'],
  ['Novo subdomínio', 'New subdomain', 'Nuevo subdominio', 'Nouveau sous-domaine', 'Neue Subdomain'],
  ['Novo registo', 'New record', 'Nuevo registro', 'Nouvel enregistrement', 'Neuer Eintrag'],
  ['Tudo em ordem', 'All good', 'Todo en orden', 'Tout est en ordre', 'Alles in Ordnung'],
  ['Sem atividade', 'No activity', 'Sin actividad', 'Aucune activité', 'Keine Aktivität'],
  ['Sem resultados', 'No results', 'Sin resultados', 'Aucun résultat', 'Keine Ergebnisse'],
  ['Sem registos', 'No records', 'Sin registros', 'Aucun enregistrement', 'Keine Einträge'],
  ['Pasta vazia', 'Empty folder', 'Carpeta vacía', 'Dossier vide', 'Leerer Ordner'],
  ['Sem backups', 'No backups', 'Sin copias', 'Aucune sauvegarde', 'Keine Backups'],
  ['Sem bases de dados', 'No databases', 'Sin bases de datos', 'Aucune base de données', 'Keine Datenbanken'],
  ['Sem containers', 'No containers', 'Sin contenedores', 'Aucun conteneur', 'Keine Container'],
  ['Sem chaves', 'No keys', 'Sin claves', 'Aucune clé', 'Keine Schlüssel'],
  ['Docker não detetado', 'Docker not detected', 'Docker no detectado', 'Docker non détecté', 'Docker nicht erkannt'],
  ['O teu próximo projeto começa aqui', 'Your next project starts here', 'Tu próximo proyecto empieza aquí', 'Votre prochain projet commence ici', 'Dein nächstes Projekt beginnt hier'],
  ['Nenhuma API protegida', 'No protected APIs', 'Ninguna API protegida', 'Aucune API protégée', 'Keine geschützten APIs'],
  ['Ainda sem backups', 'No backups yet', 'Aún sin copias', 'Pas encore de sauvegardes', 'Noch keine Backups'],
  ['Sem variáveis de ambiente', 'No environment variables', 'Sin variables de entorno', 'Aucune variable d’environnement', 'Keine Umgebungsvariablen'],
  ['Fixar a barra lateral aberta', 'Keep the sidebar open', 'Fijar la barra lateral abierta', 'Garder la barre latérale ouverte', 'Seitenleiste offen halten'],
  ['Tabelas', 'Tables', 'Tablas', 'Tables', 'Tabellen'],
  ['Nova tabela', 'New table', 'Nueva tabla', 'Nouvelle table', 'Neue Tabelle'],
  ['Filtrar tabelas', 'Filter tables', 'Filtrar tablas', 'Filtrer les tables', 'Tabellen filtern'],
  ['Estrutura', 'Structure', 'Estructura', 'Structure', 'Struktur'],
  ['Instâncias', 'Instances', 'Instancias', 'Instances', 'Instanzen'],
  ['Tamanho total', 'Total size', 'Tamaño total', 'Taille totale', 'Gesamtgröße'],
  ['Nova linha', 'New row', 'Nueva fila', 'Nouvelle ligne', 'Neue Zeile'],
  ['Adicionar coluna', 'Add column', 'Añadir columna', 'Ajouter une colonne', 'Spalte hinzufügen'],
  ['Ver SQL', 'View SQL', 'Ver SQL', 'Voir le SQL', 'SQL anzeigen'],
  ['Criar tabela', 'Create table', 'Crear tabla', 'Créer la table', 'Tabelle erstellen'],
  ['Nome da tabela', 'Table name', 'Nombre de la tabla', 'Nom de la table', 'Tabellenname'],
  ['Executar', 'Run', 'Ejecutar', 'Exécuter', 'Ausführen'],
  ['Exportar CSV', 'Export CSV', 'Exportar CSV', 'Exporter en CSV', 'CSV exportieren'],
  ['Eliminar tabela', 'Delete table', 'Eliminar tabla', 'Supprimer la table', 'Tabelle löschen'],
  ['Ligar ao Git', 'Connect to Git', 'Conectar con Git', 'Connecter à Git', 'Mit Git verbinden'],
  ['Publicar', 'Deploy', 'Publicar', 'Publier', 'Bereitstellen'],
  ['Repositório', 'Repository', 'Repositorio', 'Dépôt', 'Repository'],
  ['Versões', 'Versions', 'Versiones', 'Versions', 'Versionen'],
  ['Aplicações Docker ligadas ao Git', 'Git-linked Docker apps', 'Aplicaciones Docker conectadas a Git', 'Applications Docker liées à Git', 'Mit Git verbundene Docker-Apps'],
  ['Limpeza do servidor', 'Server cleanup', 'Limpieza del servidor', 'Nettoyage du serveur', 'Server-Bereinigung'],
  ['Manter por nome', 'Keep per name', 'Conservar por nombre', 'Conserver par nom', 'Pro Name behalten'],
  ['Limpar imagens antigas', 'Clean old images', 'Limpiar imágenes antiguas', 'Nettoyer les anciennes images', 'Alte Images bereinigen'],
  ['Escolhe tu', 'Your choice', 'Tú eliges', 'À vous de choisir', 'Du entscheidest'],
  ['Descarregar e iniciar', 'Download and start', 'Descargar e iniciar', 'Télécharger et démarrer', 'Herunterladen und starten'],
  ['Procurar…', 'Search…', 'Buscar…', 'Rechercher…', 'Suchen…'],
  // ecrã do servidor (Definições)
  ['Ecrã do servidor', 'Server screen', 'Pantalla del servidor', 'Écran du serveur', 'Server-Bildschirm'],
  ['Página gráfica do monitor ligado ao servidor: vistas, tema e proteção do ecrã.', 'Graphical page for the monitor plugged into the server: views, theme and screen protection.', 'Página gráfica del monitor conectado al servidor: vistas, tema y protección de pantalla.', 'Page graphique du moniteur branché au serveur : vues, thème et protection de l’écran.', 'Grafische Seite für den am Server angeschlossenen Monitor: Ansichten, Design und Bildschirmschutz.'],
  ['Serviço do ecrã', 'Screen service', 'Servicio de pantalla', 'Service d’écran', 'Bildschirmdienst'],
  ['Corre no próprio servidor e mostra esta página em ecrã inteiro quando há um monitor ligado. Não aceita teclado nem rato.', 'Runs on the server itself and shows this page full screen when a monitor is connected. It takes no keyboard or mouse input.', 'Se ejecuta en el propio servidor y muestra esta página a pantalla completa cuando hay un monitor conectado. No acepta teclado ni ratón.', 'Tourne sur le serveur et affiche cette page en plein écran quand un moniteur est branché. Il n’accepte ni clavier ni souris.', 'Läuft auf dem Server selbst und zeigt diese Seite im Vollbild, wenn ein Monitor angeschlossen ist. Keine Tastatur- oder Mauseingabe.'],
  ['Em funcionamento', 'Running', 'En funcionamiento', 'En marche', 'In Betrieb'], ['Sem resposta', 'Not responding', 'Sin respuesta', 'Ne répond pas', 'Keine Antwort'],
  ['Pré-visualizar', 'Preview', 'Vista previa', 'Aperçu', 'Vorschau'], ['Abrir pré-visualização', 'Open preview', 'Abrir vista previa', 'Ouvrir l’aperçu', 'Vorschau öffnen'],
  ['Abre o mesmo desenho num novo separador, com os dados reais.', 'Opens the same design in a new tab, with live data.', 'Abre el mismo diseño en una pestaña nueva, con datos reales.', 'Ouvre le même dessin dans un nouvel onglet, avec les données réelles.', 'Öffnet dasselbe Design in einem neuen Tab, mit Livedaten.'],
  ['Aspeto', 'Appearance', 'Aspecto', 'Apparence', 'Erscheinungsbild'], ['Idioma do ecrã', 'Screen language', 'Idioma de la pantalla', 'Langue de l’écran', 'Bildschirmsprache'],
  ['Por omissão segue o idioma do painel.', 'By default it follows the panel language.', 'Por defecto sigue el idioma del panel.', 'Par défaut, suit la langue du panneau.', 'Standardmäßig wird die Panel-Sprache verwendet.'], ['Igual ao do painel', 'Same as the panel', 'Igual al del panel', 'Identique au panneau', 'Wie das Panel'],
  ['O ecrã usa a cor que escolheres aqui, independente do tema do teu navegador.', 'The screen uses the colour you pick here, independent of your browser theme.', 'La pantalla usa el color que elijas aquí, independiente del tema de tu navegador.', 'L’écran utilise la couleur choisie ici, indépendamment du thème de votre navigateur.', 'Der Bildschirm nutzt die hier gewählte Farbe, unabhängig vom Browser-Design.'],
  ['Fixado pela variável XDC_SCREEN_THEME no servidor.', 'Fixed by the XDC_SCREEN_THEME variable on the server.', 'Fijado por la variable XDC_SCREEN_THEME en el servidor.', 'Imposé par la variable XDC_SCREEN_THEME sur le serveur.', 'Durch die Variable XDC_SCREEN_THEME auf dem Server festgelegt.'],
  ['Margem de segurança', 'Safe margin', 'Margen de seguridad', 'Marge de sécurité', 'Sicherer Rand'], ['Nenhuma', 'None', 'Ninguno', 'Aucune', 'Keiner'],
  ['Afasta o conteúdo das bordas: útil em televisores que cortam a imagem.', 'Keeps content away from the edges: useful on TVs that crop the picture.', 'Aleja el contenido de los bordes: útil en televisores que recortan la imagen.', 'Éloigne le contenu des bords : utile sur les téléviseurs qui rognent l’image.', 'Hält den Inhalt vom Rand fern: nützlich bei Fernsehern, die das Bild beschneiden.'],
  ['Vistas', 'Views', 'Vistas', 'Vues', 'Ansichten'], ['Aplicações e containers', 'Apps & containers', 'Apps y contenedores', 'Apps et conteneurs', 'Apps & Container'], ['Segurança', 'Security', 'Seguridad', 'Sécurité', 'Sicherheit'],
  ['Trocar de vista a cada', 'Switch view every', 'Cambiar de vista cada', 'Changer de vue toutes les', 'Ansicht wechseln alle'], ['Com mais do que uma vista, o ecrã roda sozinho.', 'With more than one view, the screen rotates by itself.', 'Con más de una vista, la pantalla rota sola.', 'Avec plusieurs vues, l’écran tourne tout seul.', 'Bei mehreren Ansichten wechselt der Bildschirm automatisch.'],
  ['Passar de página a cada', 'Turn the page every', 'Pasar de página cada', 'Changer de page toutes les', 'Seite wechseln alle'], ['Listas compridas mostram-se por páginas, sem barras de deslocação.', 'Long lists are shown page by page, with no scroll bars.', 'Las listas largas se muestran por páginas, sin barras de desplazamiento.', 'Les longues listes s’affichent page par page, sans barres de défilement.', 'Lange Listen werden seitenweise gezeigt, ohne Bildlaufleisten.'],
  ['Quando algo falha (um site em baixo, um certificado a expirar, o disco quase cheio), aparece uma faixa vermelha em todas as vistas.', 'When something fails (a site down, an expiring certificate, a nearly full disk), a red banner appears on every view.', 'Cuando algo falla (un sitio caído, un certificado a punto de caducar, el disco casi lleno), aparece una franja roja en todas las vistas.', 'Quand quelque chose échoue (site en panne, certificat sur le point d’expirer, disque presque plein), un bandeau rouge apparaît sur toutes les vues.', 'Wenn etwas ausfällt (Site down, ablaufendes Zertifikat, fast volle Festplatte), erscheint auf jeder Ansicht ein roter Balken.'],
  ['Proteção do ecrã e privacidade', 'Screen protection & privacy', 'Protección de pantalla y privacidad', 'Protection de l’écran et confidentialité', 'Bildschirmschutz & Datenschutz'],
  ['Deslocar o desenho', 'Shift the picture', 'Desplazar el dibujo', 'Décaler l’image', 'Bild verschieben'], ['Move-o uns milímetros de vez em quando para não marcar ecrãs OLED ou de plasma.', 'Moves it a few millimetres now and then so OLED or plasma screens are not marked.', 'Lo mueve unos milímetros de vez en cuando para no marcar pantallas OLED o de plasma.', 'Le déplace de quelques millimètres de temps en temps pour ne pas marquer les écrans OLED ou plasma.', 'Verschiebt es ab und zu um wenige Millimeter, damit OLED- oder Plasma-Bildschirme nicht einbrennen.'],
  ['Esconder parte dos IPs', 'Hide part of IPs', 'Ocultar parte de las IP', 'Masquer une partie des IP', 'IPs teilweise ausblenden'], ['Mostra 203.0.113.• em vez do endereço completo de quem se liga ao servidor.', 'Shows 203.0.113.• instead of the full address of whoever connects to the server.', 'Muestra 203.0.113.• en lugar de la dirección completa de quien se conecta al servidor.', 'Affiche 203.0.113.• au lieu de l’adresse complète de qui se connecte au serveur.', 'Zeigt 203.0.113.• statt der vollständigen Adresse derer, die sich verbinden.'],
  ['Escurecer à noite', 'Dim at night', 'Atenuar de noche', 'Assombrir la nuit', 'Nachts abdunkeln'], ['Baixa o brilho entre estas horas.', 'Lowers the brightness between these hours.', 'Baja el brillo entre estas horas.', 'Baisse la luminosité entre ces heures.', 'Senkt die Helligkeit zwischen diesen Uhrzeiten.'], ['Brilho à noite', 'Night brightness', 'Brillo nocturno', 'Luminosité nocturne', 'Nachthelligkeit'],
  ['Ativado', 'On', 'Activado', 'Activé', 'An'], ['Escolhe pelo menos uma vista.', 'Choose at least one view.', 'Elige al menos una vista.', 'Choisissez au moins une vue.', 'Wähle mindestens eine Ansicht.'],
  ['Ecrã do servidor atualizado.', 'Server screen updated.', 'Pantalla del servidor actualizada.', 'Écran du serveur mis à jour.', 'Server-Bildschirm aktualisiert.'], ['Predefinições repostas.', 'Defaults restored.', 'Valores predeterminados restaurados.', 'Valeurs par défaut rétablies.', 'Standardwerte wiederhergestellt.'],
  ['As alterações chegam ao monitor em poucos segundos, sem reiniciar.', 'Changes reach the monitor within seconds, with no restart.', 'Los cambios llegan al monitor en pocos segundos, sin reiniciar.', 'Les changements arrivent au moniteur en quelques secondes, sans redémarrage.', 'Änderungen erreichen den Monitor in wenigen Sekunden, ohne Neustart.'],
];

/* Bandeiras em SVG (o Windows não desenha bandeiras com emoji). */
const I18N_FLAGS = {
  pt: '<path fill="#da291c" d="M0 0h30v20H0z"/><path fill="#046a38" d="M0 0h12v20H0z"/><circle cx="12" cy="10" r="4.2" fill="#ffe900"/><path fill="#da291c" d="M9.8 7.6h4.4v3.1a2.2 2.2 0 0 1-4.4 0z"/><path fill="#fff" d="M10.8 8.6h2.4v2a1.2 1.2 0 0 1-2.4 0z"/>',
  'pt-br': '<path fill="#009b3a" d="M0 0h30v20H0z"/><path fill="#fedf00" d="M15 2.2 27.6 10 15 17.8 2.4 10z"/><circle cx="15" cy="10" r="4.6" fill="#002776"/><path fill="none" stroke="#fff" stroke-width=".9" d="M10.6 9c3-1 6.4-.4 8.7 2"/>',
  en: '<path fill="#012169" d="M0 0h30v20H0z"/><path stroke="#fff" stroke-width="4" d="m0 0 30 20M30 0 0 20"/><path stroke="#c8102e" stroke-width="1.6" d="m0 0 30 20M30 0 0 20"/><path stroke="#fff" stroke-width="6.6" d="M15 0v20M0 10h30"/><path stroke="#c8102e" stroke-width="4" d="M15 0v20M0 10h30"/>',
  es: '<path fill="#aa151b" d="M0 0h30v20H0z"/><path fill="#f1bf00" d="M0 5h30v10H0z"/><path fill="#aa151b" d="M7 7.5h4v4a2 2 0 0 1-4 0z"/>',
  fr: '<path fill="#fff" d="M0 0h30v20H0z"/><path fill="#002654" d="M0 0h10v20H0z"/><path fill="#ce1126" d="M20 0h10v20H20z"/>',
  de: '<path fill="#000" d="M0 0h30v20H0z"/><path fill="#d00" d="M0 6.67h30V20H0z"/><path fill="#ffce00" d="M0 13.33h30V20H0z"/>',
};
const flagIcon = code => I18N_FLAGS[code] ? `<span class="flag" aria-hidden="true"><svg viewBox="0 0 30 20" preserveAspectRatio="xMidYMid slice"><g stroke="none">${I18N_FLAGS[code]}</g></svg></span>` : '';

const I18N_ATTRS = ['title', 'aria-label', 'placeholder'];
const I18n = {
  lang: 'pt', look: null,
  /** Ordem: escolha feita neste navegador → idioma por omissão do servidor → inglês. Instalações antigas ('auto') seguem o navegador. */
  detect() {
    let own = null, def = null; try { own = localStorage.getItem('xdc-lang'); def = localStorage.getItem('xdc-lang-default'); } catch { }
    if (I18N_LANGS[own]) return own;
    if (def === 'auto') { const full = (navigator.language || 'pt').toLowerCase(), n = full.slice(0, 2); return full === 'pt-br' ? full : I18N_LANGS[n] ? n : 'pt'; }
    return I18N_LANGS[def] ? def : 'en';
  },
  /** O servidor diz qual é o idioma por omissão; se mudar o que se vê e ninguém escolheu outro, recarrega uma vez. */
  serverDefault(lang) {
    const v = I18N_LANGS[lang] ? lang : 'auto';
    try { if (localStorage.getItem('xdc-lang-default') === v) return; localStorage.setItem('xdc-lang-default', v); if (localStorage.getItem('xdc-lang-default') !== v) return; } catch { return; }
    if (I18n.detect() !== I18n.lang) location.reload();
  },
  set(l) { try { localStorage.setItem('xdc-lang', l); } catch { } location.reload(); },
  t(s) { return I18n.look?.(s) ?? s; },
  /** Tradutor a partir de pares [português, tradução]. «{}» é uma parte variável; os pares seguintes substituem os anteriores. */
  dictionary(pairs, other = v => v) {
    const exact = new Map(), patterns = new Map(), cache = new Map();
    const literal = s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    for (const [pt, text] of pairs) {
      if (!pt.includes('{}')) { exact.set(pt, text); continue; }
      const parts = pt.split('{}'), solid = parts.join('').replace(/[^\p{L}]/gu, '').length;
      if (solid < 2) continue;
      // Quanto menos texto fixo, mais se exige das partes variáveis, para não apanhar frases que não são dele.
      const free = solid >= 8 || (solid >= 5 && /^\p{Lu}/u.test(pt)), need = solid < 4 ? 'every' : 'some';
      patterns.set(pt, { solid, text, free, need, anchor: parts.reduce((a, b) => b.length > a.length ? b : a, ''), re: new RegExp(`^${parts.map(literal).join('([\\s\\S]*?)')}$`) });
    }
    const list = [...patterns.values()].sort((a, b) => b.solid - a.solid);
    const look = (s, depth = 0) => {
      const direct = exact.get(s); if (direct !== undefined) return direct;
      if (depth > 2 || s.length > 600) return null;
      let found = cache.get(s); if (found !== undefined) return found;
      found = null;
      for (const p of list) {
        if (!s.includes(p.anchor)) continue;
        const m = p.re.exec(s); if (!m) continue;
        const vars = m.slice(1);
        if (!p.free && !(vars.every(v => v.length <= 40) && (vars.every(v => v === '') || vars[p.need](v => /\d/.test(v))))) continue;
        let i = 0;
        found = p.text.replace(/\{\}/g, () => { const v = vars[i++] ?? '', t = v.trim(), r = t && (look(t, depth + 1) ?? other(t)); return r ? v.replace(t, () => r) : v; });
        break;
      }
      // Linhas compostas «a · b · c»: traduz-se cada parte.
      if (found === null && s.includes(' · ')) {
        const parts = s.split(' · '), done = parts.map(p => look(p, depth + 1) ?? other(p));
        if (done.some((p, i) => p !== parts[i])) found = done.join(' · ');
      }
      if (cache.size > 4000) cache.clear();
      cache.set(s, found); return found;
    };
    return s => look(s);
  },
  text(node) {
    const raw = node.nodeValue, s = raw.trim(); if (!s) return;
    const t = I18n.look(s); if (!t) return;
    const option = node.parentElement; if (option?.nodeName === 'OPTION' && !option.hasAttribute('value')) option.setAttribute('value', option.value);   // o valor enviado não muda
    node.nodeValue = raw.replace(s, () => t);
  },
  walk(root) {
    if (root.nodeType === 3) { if (!root.parentElement?.closest(I18N_KEEP)) I18n.text(root); return; }
    if (root.nodeType !== 1 || root.closest(I18N_KEEP)) return;
    const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
    let n = w.currentNode;
    do {
      if (n.nodeType === 3) { if (!n.parentElement?.closest(I18N_KEEP)) I18n.text(n); }
      else I18n.attrs(n);
    } while ((n = w.nextNode()));
  },
  attrs(el) {
    for (const a of I18N_ATTRS) { const v = el.getAttribute?.(a), t = v && I18n.look(v.trim()); if (t && t !== v) el.setAttribute(a, t); }
  },
  init() {
    I18n.lang = I18n.detect(); document.documentElement.lang = { pt: 'pt-PT', 'pt-br': 'pt-BR', en: 'en', es: 'es', fr: 'fr', de: 'de' }[I18n.lang];
    document.addEventListener('change', e => { const s = e.target.closest?.('[data-lang-select]'); if (s) I18n.set(s.value); });
    const slot = document.getElementById('auth-lang'); if (slot) slot.innerHTML = I18n.picker();
    if (I18n.lang === 'pt') return;
    if (I18n.lang === 'pt-br') {
      // As ordens ao utilizador vêm escritas em lang-br.js; o resto resolve-se com as regras de vocabulário.
      const phrases = I18n.dictionary(I18N_BR, PtBr.convert), done = new Set(I18N_BR.map(r => r[1]));
      I18n.look = s => { if (done.has(s)) return null; const t = phrases(s) ?? PtBr.convert(s); return t === s ? null : t; };
    } else {
      // O inglês cobre o painel todo; espanhol, francês e alemão usam a sua coluna e, no resto, o inglês.
      const own = I18N_COLUMNS.indexOf(I18n.lang), en = I18N_COLUMNS.indexOf('en');
      const column = i => [...I18N_ROWS, ...(typeof I18N_MAIL_ROWS !== 'undefined' ? I18N_MAIL_ROWS : [])].filter(r => r[i]).map(r => [r[0], r[i]]);
      I18n.look = I18n.dictionary([...I18N_EN, ...column(en), ...(own === en ? [] : column(own))]);
    }
    let queue = new Set(), raf = 0;
    const watch = { childList: true, subtree: true, characterData: true, attributeFilter: I18N_ATTRS };
    const flush = () => {
      raf = 0; const q = queue; queue = new Set(); I18n.obs.disconnect();
      q.forEach(([n, attrs]) => { if (!n.isConnected) return; if (attrs) { if (!n.closest(I18N_KEEP)) I18n.attrs(n); } else I18n.walk(n); });
      I18n.obs.observe(document.body, watch);
    };
    I18n.obs = new MutationObserver(list => {
      for (const m of list) { if (m.type === 'childList') m.addedNodes.forEach(n => queue.add([n])); else queue.add([m.target, m.type === 'attributes']); }
      if (!raf) raf = requestAnimationFrame(flush);
    });
    I18n.walk(document.body); I18n.obs.observe(document.body, watch);
  },
  /** Lista de idiomas com a bandeira ao lado do nome. */
  picker() {
    return `<span class="lang-pick" translate="no">${flagIcon(I18n.lang)}<select data-lang-select aria-label="Language">${Object.entries(I18N_LANGS).map(([k, v]) => `<option value="${k}" data-flag="${k}" ${k === I18n.lang ? 'selected' : ''}>${v}</option>`).join('')}</select></span>`;
  },
  /** Seletor de idioma para as Definições. */
  field() { return `<label class="field">${esc(I18n.t('Idioma'))} · Language${I18n.picker()}<span class="help">${esc(I18n.lang === 'pt' ? 'Muda os textos do painel. A escolha fica guardada neste navegador.' : I18n.lang === 'pt-br' ? 'Muda os textos do painel. A escolha fica salva neste navegador.' : I18n.lang === 'en' ? 'Changes the panel texts. Saved in this browser.' : 'Changes the panel texts. Saved in this browser. Some texts appear in English.')}</span></label>`; },
};
I18n.init();
