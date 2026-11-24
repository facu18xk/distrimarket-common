#!/usr/bin/env python3
"""Start the local stack using the compiled runtime classpaths."""

import argparse
import json
import os
from pathlib import Path
import socket
import signal
import subprocess
import time
import urllib.error
import urllib.request


WORKSPACE = Path(__file__).resolve().parents[2]
SERVICES = (
    ("distrimarket-gateway/eureka-server", "com.distrimarket.eureka.EurekaServerApplication", 8761, "/"),
    ("distrimarket-ms-featureB", "com.distrimarket.inventario.InventarioApplication", 8081, "/inventario/v3/api-docs"),
    ("distrimarket-ms-featureC", "com.distrimarket.ms.featurec.DistrimarketMsFeatureCApplication", 8082, "/ventas/v3/api-docs"),
    ("distrimarket-ms-featureA", "com.distrimarket.compras.ComprasApplication", 8083, "/v3/api-docs"),
    ("distrimarket-ms-auth", "com.distrimarket.ms.auth.DistrimarketMsAuthApplication", 8084, "/auth/v3/api-docs"),
    ("distrimarket-gateway", "com.distrimarket.gateway.GatewayApplication", 8080, "/v3/api-docs/swagger-config"),
)


def environment():
    env = os.environ.copy()
    path = WORKSPACE / "distrimarket-common" / ".env.local"
    if not path.exists():
        raise RuntimeError(f"Missing shared database settings: {path}")
    # Read literal KEY=value entries without evaluating passwords as shell code.
    for number, line in enumerate(path.read_text().splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        key, separator, value = line.partition("=")
        key = key.strip()
        if not separator or not key.isidentifier():
            raise RuntimeError(f"Invalid environment entry at {path}:{number}")
        value = value.strip()
        if value[:1] in ("'", '"'):
            if len(value) < 2 or value[-1] != value[0]:
                raise RuntimeError(f"Unclosed quoted value at {path}:{number}")
            value = value[1:-1]
        env[key] = value
    # Use the shared DB configuration even if the terminal has Spring overrides.
    for key in ("SPRING_DATASOURCE_URL", "SPRING_DATASOURCE_USERNAME", "SPRING_DATASOURCE_PASSWORD"):
        env.pop(key, None)
    return env


def port_open(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1):
            return True
    except OSError:
        return False


def check_redis(env):
    if env.get("CACHE_ENABLED", "true").lower() == "false":
        print("Caché deshabilitada explícitamente: no se usará Redis.", flush=True)
        return
    host = env.get("REDIS_HOST", "127.0.0.1")
    port = int(env.get("REDIS_PORT", "6379"))
    try:
        with socket.create_connection((host, port), timeout=3) as connection:
            with connection.makefile("rb") as response:
                def command(*parts):
                    encoded = [str(part).encode() for part in parts]
                    payload = f"*{len(encoded)}\r\n".encode()
                    for part in encoded:
                        payload += f"${len(part)}\r\n".encode() + part + b"\r\n"
                    connection.sendall(payload)
                    return response.readline(4096)

                if env.get("REDIS_PASSWORD"):
                    if command("AUTH", env["REDIS_PASSWORD"]) != b"+OK\r\n":
                        raise RuntimeError("Redis rechazó la autenticación; revisa REDIS_PASSWORD.")
                if command("SELECT", env.get("REDIS_DATABASE", "0")) != b"+OK\r\n":
                    raise RuntimeError("Redis rechazó REDIS_DATABASE; revisa la configuración y autenticación.")
                if command("PING") != b"+PONG\r\n":
                    raise RuntimeError("Redis no respondió PONG a PING.")
    except OSError as error:
        raise RuntimeError(
            f"No se pudo conectar a Redis en {host}:{port}. Desde distrimarket-common ejecuta: "
            "docker compose --env-file .env.local -f infra/docker-compose.yml up -d redis. "
            "Para trabajar sin Redis, configura CACHE_ENABLED=false."
        ) from error
    print(f"Redis: PONG en {host}:{port}; caché habilitada.", flush=True)


def check_configuration(repo):
    config = WORKSPACE / "distrimarket-common" / ".env.local"
    for pid_file in (repo / "target/demo.pid", repo / "target/local-run.pid"):
        if pid_file.exists() and config.stat().st_mtime > pid_file.stat().st_mtime:
            raise RuntimeError(
                f"{repo.name} se inició antes del último cambio de .env.local. "
                "Ejecuta este script con --restart para aplicar la configuración."
            )


def stop_service(repo):
    # Only terminate a session created by our launchers, with a matching cwd and command.
    for pid_file in (repo / "target/demo.pid", repo / "target/local-run.pid"):
        if not pid_file.exists():
            continue
        pid = int(pid_file.read_text().strip())
        proc = Path("/proc") / str(pid)
        if not proc.exists():
            pid_file.unlink()
            continue
        args = proc.joinpath("cmdline").read_bytes().decode().split("\0")
        known_main = any(main in args for name, main, _, _ in SERVICES
                         if WORKSPACE / name == repo)
        is_maven = "spring-boot:run" in args and any("maven" in arg.lower() for arg in args)
        if (pid <= 1 or proc.joinpath("cwd").resolve() != repo.resolve()
                or not (known_main or is_maven) or os.getpgid(pid) != pid):
            raise RuntimeError(f"No se pudo verificar el PID {pid} de {repo.name}; detenlo manualmente.")
        print(f"Deteniendo {repo.name} (PID {pid}) para aplicar .env.local...", flush=True)
        os.killpg(pid, signal.SIGTERM)
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            try:
                # A zombie no longer holds sockets and only awaits its parent's reap.
                if not proc.exists() or proc.joinpath("stat").read_text().split(") ", 1)[1].startswith("Z"):
                    break
            except FileNotFoundError:
                break
            time.sleep(0.2)
        else:
            raise RuntimeError(f"{repo.name} no se detuvo a tiempo; revisa sus procesos antes de reintentar.")
        pid_file.unlink(missing_ok=True)
    # Maven's child JVM can take longer than the launcher to release its port.
    port = next((port for name, _, port, _ in SERVICES if WORKSPACE / name == repo), None)
    deadline = time.monotonic() + 30
    while port is not None and port_open(port):
        if time.monotonic() >= deadline:
            raise RuntimeError(f"El puerto {port} sigue ocupado; detén {repo.name} manualmente y reintenta.")
        time.sleep(0.2)


def request(path, port):
    with urllib.request.urlopen(f"http://localhost:{port}{path}", timeout=3) as response:
        return response.read()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--restart", action="store_true", help="Reiniciar procesos administrados para aplicar .env.local")
    args = parser.parse_args()
    env = environment()
    check_redis(env)
    # Check every missing service's classpath before starting any processes.
    for name, _, port, _ in SERVICES:
        if not args.restart and port_open(port):
            check_configuration(WORKSPACE / name)
        if args.restart or not port_open(port):
            cp = WORKSPACE / name / "target" / "runtime-classpath.txt"
            if not cp.is_file():
                raise RuntimeError(f"Missing {cp}; build with scripts/build_stack.py --classes first")
            if any(not Path(entry).exists() for entry in cp.read_text().strip().split(os.pathsep)):
                raise RuntimeError(f"Dependencies missing from {cp}; rebuild with --classes first")

    if args.restart:
        for name, _, _, _ in reversed(SERVICES):
            stop_service(WORKSPACE / name)

    for name, main_class, port, readiness_path in SERVICES:
        repo = WORKSPACE / name
        log_path = repo / "target" / "local-run.log"
        process = None
        if port_open(port):
            check_configuration(repo)
            if args.restart:
                raise RuntimeError(f"El puerto {port} sigue ocupado; detén {name} manualmente y reintenta.")
            print(f"Port {port} is already in use; checking {name}.", flush=True)
        else:
            classpath = (repo / "target" / "runtime-classpath.txt").read_text().strip()
            command = [
                "java", "-Xms64m", "-Xmx384m", "-XX:ActiveProcessorCount=2",
                "-Dspring.devtools.restart.enabled=false", "-cp", classpath, main_class,
                f"--server.port={port}",
            ]
            with log_path.open("a") as output:
                process = subprocess.Popen(command, cwd=repo, env=env, stdin=subprocess.DEVNULL,
                                           stdout=output, stderr=subprocess.STDOUT, start_new_session=True)
            (repo / "target" / "local-run.pid").write_text(str(process.pid) + "\n")
            print(f"Starting {name}: PID {process.pid}; log {log_path}", flush=True)
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            if process is not None and process.poll() is not None:
                raise RuntimeError(f"{name} exited during startup; see {log_path}")
            try:
                request(readiness_path, port)
                print(f"Ready: {name} on port {port}", flush=True)
                break
            except (OSError, urllib.error.URLError):
                time.sleep(1)
        else:
            raise RuntimeError(f"{name} did not become ready; see {log_path}. Started processes remain running.")

    expected = {"DISTRIMARKET-INVENTARIO", "DISTRIMARKET-VENTAS",
                "DISTRIMARKET-COMPRAS", "DISTRIMARKET-AUTH"}
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        try:
            req = urllib.request.Request("http://localhost:8761/eureka/apps",
                                         headers={"Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=3) as response:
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
                print("All services are UP in Eureka.", flush=True)
                print("Eureka: http://localhost:8761", flush=True)
                print("Swagger: http://localhost:8080/swagger-ui.html", flush=True)
                print("Auth Swagger: http://localhost:8084/auth/swagger-ui.html", flush=True)
                return
        except (OSError, urllib.error.URLError, ValueError, KeyError):
            pass
        time.sleep(2)
    raise RuntimeError("Services started, but Eureka registration is incomplete; check target/local-run.log in each repository.")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError) as error:
        raise SystemExit(str(error))
