"""Lítill vefþjónn til að endurgera deilingarmyndirnar úr verkfaeri/deilimynd.html og verkfaeri/arid_mynd.html.

Keyra úr rót geymslunnar:  python3 verkfaeri/vista_mynd.py   (hlustar á localhost:8002)
Opna svo í vafra:          http://localhost:8002/verkfaeri/deilimynd.html?vista=/vista
      eða (ársyfirlitið)   http://localhost:8002/verkfaeri/arid_mynd.html?vista=/vista/arid/2026
      eða (mánaðarskýrsla) http://localhost:8002/verkfaeri/arid_mynd.html?gogn=manudur_mynd&vista=/vista/manudur/2026-11
Síðan teiknar myndina á canvas og sendir PNG með POST á /vista, sem vistar hana sem deilimynd.png
(eða arid/<ár>/deilimynd.png, manudur/<ár>-<mán>/deilimynd.png). Þjónar aðeins localhost og skrifar engar aðrar skrár.
"""
import http.server
import pathlib
import re

ROT = pathlib.Path(__file__).resolve().parent.parent
MARK = ROT / 'deilimynd.png'


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(ROT), **kw)

    def do_POST(self):
        skyrsla = re.fullmatch(r'/vista/(arid/20[0-9]{2}|manudur/20[0-9]{2}-[0-9]{2})', self.path)
        mark = ROT / skyrsla.group(1) / 'deilimynd.png' if skyrsla else MARK
        if (self.path != '/vista' and not skyrsla) or not mark.parent.is_dir():
            self.send_error(404)
            return
        gogn = self.rfile.read(int(self.headers.get('Content-Length', 0)))
        if not gogn.startswith(b'\x89PNG'):
            self.send_error(400, 'Ekki PNG')
            return
        mark.write_bytes(gogn)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(f'Vistað: {mark.relative_to(ROT)}, {len(gogn)} bæti'.encode())


if __name__ == '__main__':
    http.server.ThreadingHTTPServer(('127.0.0.1', 8002), Handler).serve_forever()
