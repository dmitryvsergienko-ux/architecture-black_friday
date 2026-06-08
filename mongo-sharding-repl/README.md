# mongo-sharding-repl

PoC-стенд «Мобильный мир»: шардирование (2 шарда) + **репликация** — каждый шард представлен реплика-сетом из 3 узлов для отказоустойчивости. Приложение `pymongo-api` ходит в кластер через `mongos_router`.

## Архитектура

| Сервис | Роль | replSet | Порт |
|---|---|---|---|
| `pymongo_api` | приложение (FastAPI) | — | 8080 |
| `mongos_router` | роутер запросов | — | 27020 |
| `configSrv` | сервер конфигурации | `config_server` | 27017 |
| `shard1-1` / `shard1-2` / `shard1-3` | шард 1 — реплика-сет из 3 узлов | `shard1` | 27018 |
| `shard2-1` / `shard2-2` / `shard2-3` | шард 2 — реплика-сет из 3 узлов | `shard2` | 27019 |

> Требуется Docker (Compose v2), минимум 2 CPU и 4 ГБ ОЗУ. Наружу публикуются только `8080` (приложение) и `27020` (роутер); к узлам шардов обращаемся через `docker compose exec`.

## 1. Запуск

```shell
docker compose up -d
```

## 2. Настройка репликации и шардирования

Самый простой способ — скрипт (ждёт готовности узлов, инициализирует все реплика-сеты, регистрирует шарды, шардирует коллекцию и заливает 1000 документов):

```shell
bash scripts/init-cluster.sh
```

<details><summary>…либо те же шаги вручную</summary>

```shell
# 2.1. config server (1 узел)
docker compose exec -T configSrv mongosh --port 27017 --quiet <<EOF
rs.initiate({ _id: "config_server", configsvr: true, members: [
  { _id: 0, host: "configSrv:27017" }
]})
EOF

# 2.2. Реплика-сет shard1 (3 узла) — выполняется на shard1-1
docker compose exec -T shard1-1 mongosh --port 27018 --quiet <<EOF
rs.initiate({ _id: "shard1", members: [
  { _id: 0, host: "shard1-1:27018" },
  { _id: 1, host: "shard1-2:27018" },
  { _id: 2, host: "shard1-3:27018" }
]})
EOF

# 2.3. Реплика-сет shard2 (3 узла) — выполняется на shard2-1
docker compose exec -T shard2-1 mongosh --port 27019 --quiet <<EOF
rs.initiate({ _id: "shard2", members: [
  { _id: 0, host: "shard2-1:27019" },
  { _id: 1, host: "shard2-2:27019" },
  { _id: 2, host: "shard2-3:27019" }
]})
EOF

# (подождите ~10-15 сек, пока в каждом реплика-сете изберётся PRIMARY)

# 2.4. Регистрируем шарды (со всеми членами реплика-сетов)
docker compose exec -T mongos_router mongosh --port 27020 --quiet <<EOF
sh.addShard("shard1/shard1-1:27018,shard1-2:27018,shard1-3:27018")
sh.addShard("shard2/shard2-1:27019,shard2-2:27019,shard2-3:27019")
EOF

# 2.5. Включаем шардирование БД somedb и коллекции helloDoc
docker compose exec -T mongos_router mongosh --port 27020 --quiet <<EOF
sh.enableSharding("somedb")
sh.shardCollection("somedb.helloDoc", { _id: "hashed" })
EOF

# 2.6. Наполняем коллекцию 1000 документами (через mongos)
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
- `GET /` → `mongo_topology_type: "Sharded"`; в `shards` виден полный состав реплика-сетов; `helloDoc.documents_count = 1000`
- `GET /helloDoc/count` → `{"items_count": 1000}`
- Swagger — http://localhost:8080/docs

**Документов в каждом шарде** (на PRIMARY реплика-сета):

```shell
docker compose exec -T shard1-1 mongosh --port 27018 --quiet --eval 'db.getSiblingDB("somedb").helloDoc.countDocuments()'
docker compose exec -T shard2-1 mongosh --port 27019 --quiet --eval 'db.getSiblingDB("somedb").helloDoc.countDocuments()'
```
Сумма = 1000 (распределение примерно поровну, например ~523 / ~477).

**Количество реплик в каждом шарде** (ожидается 3):

```shell
docker compose exec -T shard1-1 mongosh --port 27018 --quiet --eval 'rs.status().members.length'
docker compose exec -T shard2-1 mongosh --port 27019 --quiet --eval 'rs.status().members.length'
```

Состав реплика-сета (1 PRIMARY + 2 SECONDARY):

```shell
docker compose exec -T shard1-1 mongosh --port 27018 --quiet --eval 'rs.status().members.map(m => m.name + " : " + m.stateStr)'
```

## Остановка

```shell
docker compose down        # остановить
docker compose down -v     # остановить и удалить данные (volumes)
```
