# sharding-repl-cache

PoC-стенд «Мобильный мир»: шардирование (2 шарда) + репликация (по 3 узла на шард) + **кеширование Redis**. Приложение `pymongo-api` кеширует ответы эндпоинта `/<collection_name>/users` в Redis (TTL 60 c).

## Архитектура

| Сервис | Роль | replSet | Порт |
|---|---|---|---|
| `pymongo_api` | приложение (FastAPI) | — | 8080 |
| `redis` | кеш запросов | — | 6379 |
| `mongos_router` | роутер запросов | — | 27020 |
| `configSrv` | сервер конфигурации | `config_server` | 27017 |
| `shard1-1` / `shard1-2` / `shard1-3` | шард 1 — реплика-сет из 3 узлов | `shard1` | 27018 |
| `shard2-1` / `shard2-2` / `shard2-3` | шард 2 — реплика-сет из 3 узлов | `shard2` | 27019 |

Кеширование включается переменной окружения приложения `REDIS_URL: "redis://redis:6379"` (уже задана в `compose.yaml`).

> Требуется Docker (Compose v2), минимум 2 CPU и 4 ГБ ОЗУ. Наружу публикуются только `8080` (приложение) и `27020` (роутер).

## 1. Запуск

```shell
docker compose up -d
```

## 2. Настройка репликации и шардирования

```shell
bash scripts/init-cluster.sh
```

*(скрипт ждёт готовности узлов, инициализирует реплика-сеты, регистрирует шарды, шардирует коллекцию и заливает 1000 документов; ручные шаги — под спойлером)*

<details><summary>…те же шаги вручную</summary>

```shell
# 2.1. config server (1 узел)
docker compose exec -T configSrv mongosh --port 27017 --quiet <<EOF
rs.initiate({ _id: "config_server", configsvr: true, members: [
  { _id: 0, host: "configSrv:27017" }
]})
EOF

# 2.2. Реплика-сет shard1 (3 узла)
docker compose exec -T shard1-1 mongosh --port 27018 --quiet <<EOF
rs.initiate({ _id: "shard1", members: [
  { _id: 0, host: "shard1-1:27018" },
  { _id: 1, host: "shard1-2:27018" },
  { _id: 2, host: "shard1-3:27018" }
]})
EOF

# 2.3. Реплика-сет shard2 (3 узла)
docker compose exec -T shard2-1 mongosh --port 27019 --quiet <<EOF
rs.initiate({ _id: "shard2", members: [
  { _id: 0, host: "shard2-1:27019" },
  { _id: 1, host: "shard2-2:27019" },
  { _id: 2, host: "shard2-3:27019" }
]})
EOF

# (подождите ~10-15 сек до избрания PRIMARY)

# 2.4. Регистрируем шарды
docker compose exec -T mongos_router mongosh --port 27020 --quiet <<EOF
sh.addShard("shard1/shard1-1:27018,shard1-2:27018,shard1-3:27018")
sh.addShard("shard2/shard2-1:27019,shard2-2:27019,shard2-3:27019")
EOF

# 2.5. Шардируем БД и коллекцию
docker compose exec -T mongos_router mongosh --port 27020 --quiet <<EOF
sh.enableSharding("somedb")
sh.shardCollection("somedb.helloDoc", { _id: "hashed" })
EOF

# 2.6. Наполняем 1000 документами
docker compose exec -T mongos_router mongosh --port 27020 --quiet <<EOF
use somedb
const docs = [];
for (let i = 0; i < 1000; i++) docs.push({ age: i, name: "ly" + i });
db.helloDoc.insertMany(docs);
EOF
```
</details>

## 3. Проверка

**Приложение** — http://localhost:8080
- `GET /` → `mongo_topology_type: "Sharded"`, `helloDoc.documents_count = 1000`, `cache_enabled: true`
- `GET /helloDoc/count` → `{"items_count": 1000}`
- Swagger — http://localhost:8080/docs

**Документов по шардам** и **число реплик** (ожидается 3):

```shell
docker compose exec -T shard1-1 mongosh --port 27018 --quiet --eval 'db.getSiblingDB("somedb").helloDoc.countDocuments()'
docker compose exec -T shard2-1 mongosh --port 27019 --quiet --eval 'db.getSiblingDB("somedb").helloDoc.countDocuments()'
docker compose exec -T shard1-1 mongosh --port 27018 --quiet --eval 'rs.status().members.length'
docker compose exec -T shard2-1 mongosh --port 27019 --quiet --eval 'rs.status().members.length'
```

**Проверка кеша** — повторные вызовы `/helloDoc/users` должны выполняться `< 100 мс` (первый ~1 с из-за искусственной задержки):

```shell
for n in 1 2 3; do curl -s -o /dev/null -w "call $n: %{time_total}s\n" http://localhost:8080/helloDoc/users; done
# call 1: ~1.0s  (холодный)
# call 2: <0.1s  (из кеша)
# call 3: <0.1s  (из кеша)
```

## Остановка

```shell
docker compose down        # остановить
docker compose down -v     # остановить и удалить данные (volumes)
```
