#!/usr/bin/env python3
"""Inicia la demo local usando la configuración compartida de Supabase."""

import argparse
import glob
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

from run_stack import SERVICES, WORKSPACE, environment, check_redis, check_configuration, stop_service


def available(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1):
            return True
    except OSError:
        return False


def ready(port, path):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=3) as response:
            return response.status == 200
    except (OSError, urllib.error.URLError):
        return False


def start(name, command, directory, env, port, path, log):
    if available(port):
        if name != "Interfaz":
            check_configuration(directory)
        if ready(port, path):
            print(f"{name}: ya responde en el puerto {port}.", flush=True)
            return
        raise RuntimeError(f"El puerto {port} está ocupado, pero {name} no responde en {path}.")
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("w") as output:
        process = subprocess.Popen(command, cwd=directory, env=env, stdin=subprocess.DEVNULL,
                                   stdout=output, stderr=subprocess.STDOUT, start_new_session=True)
    log.with_suffix(".pid").write_text(f"{process.pid}\n")
    print(f"Iniciando {name}; registro: {log}", flush=True)
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"{name} terminó durante el inicio. Revisa {log}")
        if ready(port, path):
            print(f"{name}: listo en el puerto {port}.", flush=True)
            return
        time.sleep(1)
    raise RuntimeError(f"{name} no respondió a tiempo. Revisa {log}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--restart", action="store_true", help="Reiniciar servicios para aplicar .env.local")
    args = parser.parse_args()
    maven = shutil.which("mvn")
    if not maven:
        candidates = sorted(glob.glob(str(Path.home() / ".m2/wrapper/dists/apache-maven-*/**/bin/mvn"), recursive=True))
        maven = candidates[-1] if candidates else None
    if not maven or not shutil.which("npm"):
        raise RuntimeError("Se necesitan Maven y npm instalados y disponibles.")
    env = environment()
    check_redis(env)
    if not args.restart:
        for directory, _, port, _ in SERVICES:
            if available(port):
                check_configuration(WORKSPACE / directory)
    print("Instalando el proyecto común...", flush=True)
    subprocess.run([maven, "install", "-DskipTests"], cwd=WORKSPACE / "distrimarket-common", check=True)
    if args.restart:
        for directory, _, _, _ in reversed(SERVICES):
            stop_service(WORKSPACE / directory)
        for directory, _, port, _ in SERVICES:
            if available(port):
                raise RuntimeError(f"El puerto {port} sigue ocupado; detén {directory} manualmente y reintenta.")
    for directory, _, port, path in SERVICES:
        repo = WORKSPACE / directory
        start(directory, [maven, "spring-boot:run"], repo, env, port, path,
              repo / "target" / "demo.log")

    expected = {"DISTRIMARKET-INVENTARIO", "DISTRIMARKET-VENTAS", "DISTRIMARKET-COMPRAS", "DISTRIMARKET-AUTH"}
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        try:
            request = urllib.request.Request("http://127.0.0.1:8761/eureka/apps", headers={"Accept": "application/json"})
            with urllib.request.urlopen(request, timeout=3) as response:
                apps = json.load(response)["applications"].get("application", [])
            if isinstance(apps, dict):
                apps = [apps]
            up = set()
            for app in apps:
                instances = app.get("instance", [])
                if isinstance(instances, dict):
                    instances = [instances]
                if any(instance.get("status") == "UP" for instance in instances):
                    up.add(app["name"])
            if expected <= up:
                print("Los cuatro servicios están registrados en Eureka.", flush=True)
                break
        except (OSError, urllib.error.URLError, ValueError, KeyError):
            pass
        time.sleep(2)
    else:
        raise RuntimeError("El registro en Eureka está incompleto. Revisa los archivos target/demo.log.")

    ui = WORKSPACE / "distrimarket-ui"
    print("Instalando dependencias de la interfaz...", flush=True)
    subprocess.run(["npm", "install"], cwd=ui, check=True)
    start("Interfaz", ["npm", "run", "dev", "--", "--host", "127.0.0.1", "--port", "5173", "--strictPort"],
          ui, os.environ.copy(), 5173, "/", ui / "demo.log")
    print("\nInterfaz: http://localhost:5173\nEureka: http://localhost:8761\nRedis Insight: http://localhost:5540")
    print(f"Registro de Compras: tail -f {WORKSPACE / 'distrimarket-ms-featureA/target/demo.log'}")
    print("Los procesos permanecen activos al cerrar esta terminal.")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(f"Error: {error}")
