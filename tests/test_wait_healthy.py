"""Verificação de prontidão do deploy: um 503 com Retry-After (manutenção deliberada) conta como arrancado; um 500 ou um 503 sem aviso não."""
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest import mock

from server import stack


def serve(status, headers=None):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(status)
            for name, value in (headers or {}).items():
                self.send_header(name, value)
            self.send_header('Content-Length', '0')
            self.end_headers()

        def log_message(self, *args):
            pass

    server = HTTPServer(('127.0.0.1', 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


class WaitHealthyTests(unittest.TestCase):
    def check(self, status, headers=None):
        server = serve(status, headers)
        try:
            with mock.patch('server.stack.time.sleep'):
                stack.wait_healthy(server.server_address[1], seconds=0.5)
        finally:
            server.shutdown()

    def test_ok_and_client_errors_count_as_started(self):
        self.check(200)
        self.check(404)

    def test_maintenance_page_with_retry_after_counts_as_started(self):
        self.check(503, {'Retry-After': '60'})

    def test_server_errors_do_not(self):
        with self.assertRaises(RuntimeError):
            self.check(500)
        with self.assertRaises(RuntimeError):
            self.check(503)


if __name__ == '__main__':
    unittest.main()
