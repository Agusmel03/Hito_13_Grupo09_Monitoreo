"""Servidor local para la demo en vivo del Fixture 2030 (Grupo 9).

Sirve demo.html y reenvia las consultas para evitar problemas de CORS:
  /api/...  y /health/...  -> API del Hito 10 (por defecto http://127.0.0.1:8000)
  /prom/...                -> Prometheus del Hito 13 (por defecto http://127.0.0.1:19013)
  POST /api/.../comentarios -> publica un comentario
  POST /api/v1/sesiones     -> crea una sesion en Redis
  POST /falla/iniciar      -> lanza scripts/hito13/prueba_falla_controlada.ps1 -Segundos 55
  GET  /falla/estado       -> estado y ultimas lineas del script

Uso:  python servidor_demo.py      y abrir http://127.0.0.1:8090
Solo usa la libreria estandar. Escucha solo en 127.0.0.1.
"""
import json
import os
import subprocess
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

AQUI = Path(__file__).resolve().parent
PUERTO = int(os.environ.get("DEMO_PUERTO", "8090"))
API = os.environ.get("DEMO_API", "http://127.0.0.1:8000")
PROM = os.environ.get("DEMO_PROM", "http://127.0.0.1:19013")
# Si la demo esta dentro del repo del Hito 13, usa ese repo; si no, el de la carpeta de usuario.
_REPO = AQUI.parent if (AQUI.parent / "scripts" / "hito13").is_dir() else Path.home() / "Hito_13_Grupo09_Monitoreo"
HITO13 = Path(os.environ.get("DEMO_HITO13", _REPO))

falla = {"corriendo": False, "codigo": None, "inicio": None, "fin": None, "lineas": []}
candado = threading.Lock()


def correr_falla(segundos):
    script = HITO13 / "scripts" / "hito13" / "prueba_falla_controlada.ps1"
    cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script),
           "-Segundos", str(segundos)]
    try:
        proc = subprocess.Popen(cmd, cwd=str(HITO13), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, encoding="utf-8", errors="replace")
        for linea in proc.stdout:
            with candado:
                falla["lineas"].append(linea.rstrip())
                falla["lineas"] = falla["lineas"][-200:]
        codigo = proc.wait()
    except Exception as exc:  # p. ej. PowerShell o la carpeta no existen
        with candado:
            falla["lineas"].append(f"No se pudo ejecutar el script: {exc}")
        codigo = -1
    with candado:
        falla.update(corriendo=False, codigo=codigo, fin=time.time())


class Manejador(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print("%s %s" % (self.command, self.path))

    def enviar(self, estado, cuerpo, tipo="application/json", extra=None):
        datos = cuerpo if isinstance(cuerpo, bytes) else json.dumps(cuerpo).encode()
        self.send_response(estado)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(datos)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(datos)

    def reenviar(self, base, ruta, cuerpo=None):
        inicio = time.perf_counter()
        pedido = urllib.request.Request(base + ruta, data=cuerpo, method="POST" if cuerpo is not None else "GET",
                                        headers={"Content-Type": "application/json"} if cuerpo is not None else {})
        try:
            with urllib.request.urlopen(pedido, timeout=30) as r:
                estado, cuerpo, headers = r.status, r.read(), r.headers
        except urllib.error.HTTPError as e:
            estado, cuerpo, headers = e.code, e.read(), e.headers
        except Exception as e:
            return self.enviar(502, {"error": {"code": "sin_conexion",
                "message": f"No responde {base}: {type(e).__name__}. ¿Está levantado el laboratorio?"}})
        ms = (time.perf_counter() - inicio) * 1000
        self.enviar(estado, cuerpo, headers.get("Content-Type", "application/json"),
                    {"X-Demo-Ms": f"{ms:.1f}", "X-Request-ID": headers.get("X-Request-ID", "")})

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            return self.enviar(200, (AQUI / "demo.html").read_bytes(), "text/html; charset=utf-8")
        if self.path.startswith(("/api/", "/health/")):
            return self.reenviar(API, self.path)
        if self.path.startswith("/prom/"):
            return self.reenviar(PROM, self.path[len("/prom"):])
        if self.path == "/falla/estado":
            with candado:
                return self.enviar(200, dict(falla, ahora=time.time(), carpeta=str(HITO13)))
        self.enviar(404, {"error": {"code": "no_encontrado", "message": self.path}})

    def do_POST(self):
        # Solo se reenvían las escrituras de la API: publicar un comentario y crear una sesión.
        ruta = self.path.split("?")[0]
        if (ruta.startswith("/api/v1/partidos/") and ruta.endswith("/comentarios")) or ruta == "/api/v1/sesiones":
            largo = min(int(self.headers.get("Content-Length") or 0), 10000)
            return self.reenviar(API, self.path, self.rfile.read(largo))
        if self.path.startswith("/falla/iniciar"):
            with candado:
                if falla["corriendo"]:
                    return self.enviar(409, {"error": {"message": "La prueba ya está corriendo."}})
                if not (HITO13 / "scripts" / "hito13").is_dir():
                    return self.enviar(400, {"error": {"message": f"No encuentro {HITO13}. Definí DEMO_HITO13."}})
                falla.update(corriendo=True, codigo=None, inicio=time.time(), fin=None, lineas=[])
            threading.Thread(target=correr_falla, args=(55,), daemon=True).start()
            return self.enviar(202, {"ok": True})
        self.enviar(404, {"error": {"code": "no_encontrado", "message": self.path}})


if __name__ == "__main__":
    print(f"Demo en http://127.0.0.1:{PUERTO}   (API {API}, Prometheus {PROM}, Hito 13 en {HITO13})")
    ThreadingHTTPServer(("127.0.0.1", PUERTO), Manejador).serve_forever()
