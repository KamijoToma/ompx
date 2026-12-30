import concurrent.futures
import http.server
import json
import os
from pathlib import Path
import ssl
import subprocess
import tempfile
import threading
import unittest


class RelayTest(unittest.TestCase):
    def test_only_approved_route_and_model_reach_the_gateway(self):
        requests = []
        class Provider(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                requests.append((self.path, self.headers.get('Authorization')))
                self.send_response(200 if len(requests) == 1 else 429)
                self.send_header('Retry-After', '120')
                self.end_headers()
                self.wfile.write(b'data: [DONE]\n\n' if len(requests) == 1 else b'quota exceeded: private diagnostic')

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cert, key = root / 'cert', root / 'key'
            subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-subj', '/CN=localhost',
                            '-addext', 'subjectAltName=IP:127.0.0.1', '-days', '1', '-keyout', key, '-out', cert],
                           check=True, stderr=subprocess.DEVNULL)
            server = self.enterContext(http.server.HTTPServer(('127.0.0.1', 0), Provider))
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(cert, key)
            server.socket = ctx.wrap_socket(server.socket, server_side=True)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            self.addCleanup(server.shutdown)
            sock = root / 'gateway.sock'
            env = dict(PATH=os.environ['PATH'], OMPX_MAGPIE_URL=f'https://127.0.0.1:{server.server_port}/v1',
                       OMPX_MAGPIE_KEY='host-only', NODE_EXTRA_CA_CERTS=str(cert))
            def request(model, route='chat/completions'):
                return subprocess.check_output(['curl', '--max-time', '8', '--unix-socket', sock, '-sS', '-w', '%{http_code}',
                    '--data', json.dumps(dict(model=model, messages=[])), 'http://localhost/v1/' + route])
            with subprocess.Popen(['bun', Path(__file__).with_name('model-relay.ts'), sock, 'allowed'], env=env,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE) as process:
                try:
                    self.assertEqual(process.stdout.readline(), b'ready\n')
                    self.assertTrue(request('other').endswith(b'403'))
                    self.assertTrue(request('allowed', 'models').endswith(b'403'))
                    self.assertEqual(request('allowed'), b'data: [DONE]\n\n200')
                    with concurrent.futures.ThreadPoolExecutor(4) as pool:
                        for answer in pool.map(request, ['allowed'] * 12):
                            self.assertTrue(answer.endswith(b'429'))
                            self.assertNotIn(b'private diagnostic', answer)
                    self.assertEqual(requests, [('/v1/chat/completions', 'Bearer host-only')] * 2)
                finally:
                    process.terminate()
                    _, log = process.communicate(timeout=5)
                self.assertIn(b'category=quota retrySeconds=120', log)
                self.assertNotIn(b'private diagnostic', log)


if __name__ == '__main__':
    unittest.main()
