# Distrimarket Common

## Cómo ejecutar

Con los seis repositorios en la misma carpeta, desde `distrimarket-common`:

```sh
cp .env.example .env.local
```

Configurar `DB_URL`, `DB_USER` y `DB_PASSWORD` en `.env.local`.

```sh
docker compose --env-file .env.local -f infra/docker-compose.yml up -d redis
python3 scripts/build_stack.py --classes
python3 scripts/run_stack.py
```

Sin Redis: agregar `CACHE_ENABLED=false` a `.env.local`.

Para iniciar la demo completa (Maven + interfaz):

```sh
python3 scripts/iniciar_demo.py
```

Después de cambiar `.env.local`, reiniciar para que los procesos reciban los valores nuevos:

```sh
python3 scripts/iniciar_demo.py --restart
# Si se usa el arranque con classpaths compilados:
# python3 scripts/run_stack.py --restart
```

Ambos scripts validan Redis con autenticación, selección de base y `PING` cuando la
caché está habilitada. Si hay procesos anteriores al cambio de configuración, piden
`--restart` en lugar de reutilizarlos silenciosamente. El reinicio solo detiene los
procesos identificados por los archivos `target/demo.pid` o `target/local-run.pid`
y verificados contra su directorio y comando; los servicios iniciados desde el IDE
deben detenerse desde el IDE. La interfaz ya iniciada se reutiliza.

Con `CACHE_ENABLED=false` no se imprimen operaciones GET/SET ficticias. Para verificar
el uso de caché, repetir una consulta y comprobar que la segunda lectura tenga `HIT`.

El pooler de Supabase en modo sesión permite 15 clientes en total. Cada servicio usa
`DB_POOL_MAX_SIZE=3` y recicla conexiones con `DB_MAX_LIFETIME_MS` / `DB_KEEPALIVE_MS`
para que no queden sesiones ociosas colgadas.

Eureka es obligatorio: `run_stack.py` lo arranca primero (8761), después los servicios
y el gateway. Los servicios se registran como `localhost` (`EUREKA_INSTANCE_HOSTNAME`)
para que un cambio de IP de la máquina no deje las rutas `lb://` apuntando a una IP vieja.
En un despliegue multi-host, definir el hostname real o `EUREKA_PREFER_IP_ADDRESS=true`.

**Swagger:** http://localhost:8080/swagger-ui.html

**Login de desarrollo:** `POST /auth/login` — `admin` / `Admin123!`.

## Detener

```sh
for d in distrimarket-gateway/eureka-server distrimarket-ms-featureB \
         distrimarket-ms-featureC distrimarket-ms-featureA distrimarket-ms-auth \
         distrimarket-gateway; do
  [ -f "$d/target/local-run.pid" ] && kill "$(cat "$d/target/local-run.pid")" 2>/dev/null || true
done
docker compose -f infra/docker-compose.yml down
```
