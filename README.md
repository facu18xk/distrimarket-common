# DistriMarket — Distributed ERP & Microservices Platform

<p align="left">
  <img src="https://img.shields.io/badge/Java-21-orange?style=flat-square&logo=openjdk" alt="Java 21" />
  <img src="https://img.shields.io/badge/Spring%20Boot-3.2-6DB33F?style=flat-square&logo=springboot" alt="Spring Boot 3" />
  <img src="https://img.shields.io/badge/Spring%20Cloud-Gateway%20%26%20Eureka-6DB33F?style=flat-square&logo=spring" alt="Spring Cloud" />
  <img src="https://img.shields.io/badge/React-19%20%2B%20TypeScript-61DAFB?style=flat-square&logo=react" alt="React 19" />
  <img src="https://img.shields.io/badge/OpenAPI-3.0%20Contract--First-85EA2D?style=flat-square&logo=openapiinitiative" alt="OpenAPI 3.0" />
  <img src="https://img.shields.io/badge/Redis-7.2-DC382D?style=flat-square&logo=redis" alt="Redis 7.2" />
  <img src="https://img.shields.io/badge/PostgreSQL-Liquibase-336791?style=flat-square&logo=postgresql" alt="PostgreSQL" />
</p>

**DistriMarket** is a contract-first, multi-repository microservices platform for wholesale & retail distribution management covering **Sales & Invoicing**, **Multi-Warehouse Inventory**, **Purchasing & Suppliers**, and **Role-Based Access Control (RBAC)**.

This repository (`distrimarket-common`) serves as the shared foundation of the ecosystem: centralized **OpenAPI 3.0** contracts & DTO generation, **Liquibase** database migrations, shared **Redis** batch caching & **JWT** security utilities, and local orchestration scripts.

---

## Ecosystem Architecture

| Component | Repository | Port | Responsibility |
| :--- | :--- | :---: | :--- |
| **Shared Core & Contracts** | [`distrimarket-common`](https://github.com/facu18xk/distrimarket-common) | — | OpenAPI 3.0 DTOs, Liquibase migrations (`001–008`), shared Redis cache & JWT utilities |
| **API Gateway** | [`distrimarket-gateway`](https://github.com/BrMiete/distrimarket-gateway) | `8080` | Spring Cloud Gateway, JWT validation, `lb://` routing, unified Swagger UI |
| **Service Discovery** | [`distrimarket-gateway/eureka-server`](https://github.com/BrMiete/distrimarket-gateway/tree/main/eureka-server) | `8761` | Netflix Eureka registry & health heartbeats |
| **Inventory Service** | [`distrimarket-ms-featureB`](https://github.com/facu18xk/distrimarket-ms-featureB) (`DISTRIMARKET-INVENTARIO`) | `8081` | Products, categories, brands, warehouses, stock levels, adjustments & transfers |
| **Sales Service** | [`distrimarket-ms-featureC`](https://github.com/facu18xk/distrimarket-ms-featureC) (`DISTRIMARKET-VENTAS`) | `8082` | Sales invoices, customers, promotions engine, payment methods & sales analytics |
| **Purchases Service** | [`distrimarket-ms-featureA`](https://github.com/facu18xk/distrimarket-ms-featureA) (`DISTRIMARKET-COMPRAS`) | `8083` | Suppliers, purchase orders, purchase invoices & purchasing analytics |
| **Auth & Identity Service** | [`distrimarket-ms-auth`](https://github.com/CamilaGrahl/distrimarket-ms-auth) (`DISTRIMARKET-AUTH`) | `8084` | JWT issuance, BCrypt authentication, multi-role RBAC, users & employees |
| **Frontend SPA** | [`distrimarket-ui`](https://github.com/facu18xk/distrimarket-ui) | `5173` | React 19 + TypeScript + Tailwind CSS v4 + Radix UI web application |

---

## Platform & Architecture Showcase

### End-to-End Microservices Architecture
![DistriMarket Microservices Architecture](docs/screenshots/01-architecture-diagram.png)

### Infrastructure, Service Discovery & API Gateway
| Interactive Architecture Explorer | Eureka Service Registry (`:8761`) |
| :---: | :---: |
| ![Architecture Explorer](docs/screenshots/02-architecture-explorer.png) | ![Eureka Service Registry](docs/screenshots/03-eureka-service-registry.png) |

**Unified OpenAPI 3.0 Swagger UI (`http://localhost:8080/swagger-ui.html`)**
![Swagger API Gateway](docs/screenshots/04-swagger-api-gateway.png)

---

## Frontend Product Showcase (`distrimarket-ui`)

| Authentication | Sales — Invoices (`Venta`) |
| :---: | :---: |
| ![Login](docs/screenshots/05-ui-login.png) | ![Sales Invoices](docs/screenshots/06-ui-venta-facturas.png) |

| Sales — Analytics & Reports | Inventory — Products (`Stock`) |
| :---: | :---: |
| ![Sales Reports](docs/screenshots/09-ui-venta-reportes.png) | ![Stock Products](docs/screenshots/10-ui-stock-productos.png) |

| Purchases — Invoices (`Compra`) | Administration — Users & RBAC |
| :---: | :---: |
| ![Purchase Invoices](docs/screenshots/14-ui-compra-facturas.png) | ![Admin Users](docs/screenshots/17-ui-admin-usuarios.png) |

<details>
<summary><strong>More UI Screens (Customers, Promotions, Warehouse Stock, Transfers, Suppliers &amp; Reports)</strong></summary>

<br />

| Sales — Customers | Sales — Promotions |
| :---: | :---: |
| ![Sales Customers](docs/screenshots/07-ui-venta-clientes.png) | ![Sales Promotions](docs/screenshots/08-ui-venta-promociones.png) |

| Inventory — Warehouse Stock | Inventory — Stock Transfers |
| :---: | :---: |
| ![Stock Levels](docs/screenshots/11-ui-stock-existencias.png) | ![Stock Transfers](docs/screenshots/12-ui-stock-transferencias.png) |

| Inventory — Reports | Purchases — Suppliers |
| :---: | :---: |
| ![Stock Reports](docs/screenshots/13-ui-stock-reportes.png) | ![Suppliers](docs/screenshots/15-ui-compra-proveedores.png) |

| Purchases — Reports | |
| :---: | :---: |
| ![Purchase Reports](docs/screenshots/16-ui-compra-reportes.png) | |

</details>

---

## Local Setup & Runbook

<details>
<summary><strong>How to Run &amp; Stop Locally (Cómo ejecutar y detener el stack)</strong></summary>

### Cómo ejecutar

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

### Detener

```sh
for d in distrimarket-gateway/eureka-server distrimarket-ms-featureB \
         distrimarket-ms-featureC distrimarket-ms-featureA distrimarket-ms-auth \
         distrimarket-gateway; do
  [ -f "$d/target/local-run.pid" ] && kill "$(cat "$d/target/local-run.pid")" 2>/dev/null || true
done
docker compose -f infra/docker-compose.yml down
```

</details>
