"""Staðbundinn vefþjónn fyrir prófanir: eins og `python3 -m http.server`, en skilar index.html
fyrir síðuslóðir (/eign/…, /gata/…, /skorradalur o.s.frv.) og sendir Link canonical-haus / 301
beiningar eins og nginx á VPS gerir (sjá verkfaeri/nginx_slodir.conf).

Keyrsla (úr rót geymslunnar):  python3 verkfaeri/thjonn.py [port]   (sjálfgefið 8000)
"""
import http.server
import re
import sys
from pathlib import Path

ROT = Path(__file__).resolve().parent.parent
VEFUR = 'https://sumar.silfran.com'
FLIPAR = r'(?:hofud|akureyri|reykjanesbaer|selfoss|akranes|skorradalur|grimsnes|blaskogabyggd|kjos|hvalfjardarsveit|eyjafjordur|rangarvallasysla|hreppar|markadshiti|verdmat)'
SIDUR = re.compile(rf'^/(?:eign/[0-9]{{7}}|gata/[0-9]{{3}}/[^/]+|{FLIPAR})$')
CANON = re.compile(rf'^(/|/{FLIPAR}|/eign/[0-9]{{7}}|/gata/[0-9]{{3}}/[^/?]+)$')


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(ROT), **kw)

    def _redirect(self, loc):
        self.send_response(301)
        self.send_header('Location', loc)
        self.end_headers()

    def do_GET(self):
        path = self.path.split('?', 1)[0]
        self._canon = None
        if re.match(r'^/yfirlit/?$', path):
            return self._redirect('/')
        m = re.match(r'^/eign/F?([0-9]{7})/$', path) or re.match(r'^/eign/F([0-9]{7})$', path)
        if m:
            return self._redirect(f'/eign/{m.group(1)}')
        m = re.match(rf'^/({FLIPAR})/$', path) or re.match(r'^(/gata/[0-9]{3}/[^/]+)/$', path)
        if m:
            loc = m.group(1)
            return self._redirect(loc if loc.startswith('/') else '/' + loc)
        if CANON.match(path):
            self._canon = f'<{VEFUR}{path}>; rel="canonical"'
        if SIDUR.match(path):
            self.path = '/index.html'
        super().do_GET()

    def end_headers(self):
        self.send_header('Cache-Control', 'no-cache')
        if getattr(self, '_canon', None):
            self.send_header('Link', self._canon)
        super().end_headers()


if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    http.server.ThreadingHTTPServer(('', port), Handler).serve_forever()
