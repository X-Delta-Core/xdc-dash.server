"""Servidor SMTP mínimo para os testes do e-mail automático (e para a verificação manual): recebe, guarda e responde.

Regras por destinatário, só para testar: `bounce@…` e `unknown@…` → 550 5.1.1; `defer@…` → 451 (greylisting); `reject@…` → 554 5.7.1 (política).
Aceita AUTH PLAIN e AUTH LOGIN com um utilizador/palavra-passe (para provar que não vão dentro da mensagem). Sem TLS, só em 127.0.0.1."""
import base64
import socketserver
import threading


class Handler(socketserver.StreamRequestHandler):
    def reply(self, line):
        self.server.log.append('S: ' + line)
        self.wfile.write((line + '\r\n').encode())

    def handle(self):
        server = self.server
        self.reply('220 sink.test ESMTP ready')
        sender, rcpts, authed = None, [], not server.credentials
        while True:
            line = self.rfile.readline()
            if not line:
                return
            text = line.decode('utf-8', 'replace').rstrip('\r\n')
            server.log.append('C: ' + (text if not text.upper().startswith('AUTH') else 'AUTH ***'))
            cmd = text.upper()
            if cmd.startswith('EHLO') or cmd.startswith('HELO'):
                self.wfile.write(b'250-sink.test\r\n250-SIZE 10485760\r\n' + (b'250-AUTH PLAIN LOGIN\r\n' if server.credentials else b'') + b'250 8BITMIME\r\n')
            elif cmd.startswith('AUTH PLAIN'):
                blob = text.split(' ', 2)[2] if text.count(' ') >= 2 else ''
                parts = base64.b64decode(blob).split(b'\x00')
                ok = server.credentials == (parts[1].decode(), parts[2].decode())
                authed = ok
                self.reply('235 2.7.0 ok' if ok else '535 5.7.8 credenciais recusadas')
            elif cmd.startswith('AUTH LOGIN'):
                self.reply('334 VXNlcm5hbWU6')
                user = base64.b64decode(self.rfile.readline().strip()).decode()
                self.reply('334 UGFzc3dvcmQ6')
                password = base64.b64decode(self.rfile.readline().strip()).decode()
                authed = server.credentials == (user, password)
                self.reply('235 2.7.0 ok' if authed else '535 5.7.8 credenciais recusadas')
            elif cmd.startswith('MAIL FROM'):
                if not authed:
                    self.reply('530 5.7.0 autenticação necessária')
                    continue
                sender, rcpts = text[10:].strip(), []
                self.reply('250 ok')
            elif cmd.startswith('RCPT TO'):
                to = text[8:].strip().strip('<>').lower()
                local = to.split('@')[0]
                if local in ('bounce', 'unknown'):
                    self.reply('550 5.1.1 <' + to + '>: user unknown')
                elif local == 'defer':
                    self.reply('451 4.7.1 greylisted, tente mais tarde')
                elif local == 'reject':
                    self.reply('554 5.7.1 rejeitado por política')
                else:
                    rcpts.append(to)
                    self.reply('250 ok')
            elif cmd == 'DATA':
                if not rcpts:
                    self.reply('554 5.5.1 sem destinatários válidos')
                    continue
                self.reply('354 end with <CRLF>.<CRLF>')
                data = b''
                while True:
                    chunk = self.rfile.readline()
                    if chunk in (b'.\r\n', b''):
                        break
                    data += chunk[1:] if chunk.startswith(b'..') else chunk
                server.messages.append({'from': sender, 'to': list(rcpts), 'data': data})
                self.reply('250 2.0.0 queued')
            elif cmd == 'RSET':
                sender, rcpts = None, []
                self.reply('250 ok')
            elif cmd == 'QUIT':
                self.reply('221 bye')
                return
            else:
                self.reply('250 ok')


class Sink(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, credentials=None, port=0):
        super().__init__(('127.0.0.1', port), Handler)
        self.messages, self.log, self.credentials = [], [], credentials
        self.thread = threading.Thread(target=self.serve_forever, daemon=True)

    @property
    def port(self):
        return self.server_address[1]

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.shutdown()
        self.server_close()


if __name__ == '__main__':      # python tests/mailsink.py [porta] — para a verificação manual
    import sys
    sink = Sink(('demo', 'demo-password'), int(sys.argv[1]) if len(sys.argv) > 1 else 2525)
    print('sink SMTP em 127.0.0.1:%d (demo / demo-password)' % sink.port, flush=True)
    sink.serve_forever()
