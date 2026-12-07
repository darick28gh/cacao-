"""Servidor estático del front que le dice al navegador que NO guarde copias (Cache-Control: no-store).
El servidor simple de Python solo manda Last-Modified, y Brave/Chrome reusan páginas viejas por «caché heurística»:
se veían pestañas que ya se habían quitado. Uso: python servidor.py [puerto]"""
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


class SinCache(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path in ("/", "") or self.path.startswith("/?"):
            self.send_response(302)
            self.send_header("Location", "/tablero.html" + self.path[1:])
            self.end_headers()
            return
        super().do_GET()

    def end_headers(self):
        self.send_header("Cache-Control", "no-store, max-age=0")
        super().end_headers()


if __name__ == "__main__":
    puerto = int(sys.argv[1]) if len(sys.argv) > 1 else 5800
    carpeta = str(Path(__file__).resolve().parent)
    print(f"Frontend en http://localhost:{puerto}  (sin caché). Cierre esta ventana para apagarlo.")
    ThreadingHTTPServer(("127.0.0.1", puerto), partial(SinCache, directory=carpeta)).serve_forever()
