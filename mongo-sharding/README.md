# mongo-sharding

PoC-стенд «Мобильный мир» с горизонтальным масштабированием MongoDB через **шардирование** (2 шарда). Приложение `pymongo-api` ходит в кластер через роутер `mongos_router`.

## Архитектура

| Сервис | Роль | Порт |
|---|---|---|
| `pymongo_api` | приложение (FastAPI) | 8080 |
| `mongos_router` | роутер запросов (точка входа) | 27020 |
| `configSrv` | сервер конфигурации (replSet `config_server`) | 27017 |
| `shard1` | шард 1 (replSet `shard1`) | 27018 |
| `shard2` | шард 2 (replSet `shard2`) | 27019 |

> Требуется Docker (Compose v2), минимум 2 CPU и 4 ГБ ОЗУ. Порты 8080, 27017–27020 должны быть свободны.
> Номера портов по умолчанию для разных типов инстансов MongoDB — в [документации](https://www.mongodb.com/docs/manual/reference/default-mongodb-port/).

## 1. Запуск

```shell
docker compose up -d
```

## 2. Инициализация шардирования

Самый простой способ — скрипт (ждёт готовности инстансов, инициализирует реплика-сеты, регистрирует шарды, шардирует коллекцию и заливает 1000 документов):

```shell
bash scripts/init-cluster.sh
```

<details><summary>…либо те же шаги вручную</summary>

```shell
# 2.1. Инициализируем config server
docker compose exec -T configSrv mongosh --port 27017 --quiet <<EOF
rs.initiate({ _id: "config_server", configsvr: true, members: [{ _id: 0, host: "configSrv:27017" }] })
EOF

# 2.2. Инициализируем шарды
docker compose exec -T shard1 mongosh --port 27018 --quiet <<EOF
rs.initiate({ _id: "shard1", members: [{ _id: 0, host: "shard1:27018" }] })
EOF
docker compose exec -T shard2 mongosh --port 27019 --quiet <<EOF
rs.initiate({ _id: "shard2", members: [{ _id: 0, host: "shard2:27019" }] })
EOF

# (подождите ~10 сек, пока в каждом реплика-сете изберётся PRIMARY)

# 2.3. Регистрируем шарды в роутере
docker compose exec -T mongos_router mongosh --port 27020 --quiet <<EOF
sh.addShard("shard1/shard1:27018")
sh.addShard("shard2/shard2:27019")
EOF

# 2.4. Включаем шардирование БД somedb и коллекции helloDoc
docker compose exec -T mongos_router mongosh --port 27020 --quiet <<EOF
sh.enableSharding("somedb")
sh.shardCollection("somedb.helloDoc", { _id: "hashed" })
EOF

# 2.5. Наполняем коллекцию 1000 документами (через mongos -> распределятся по шардам)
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
- `GET /` → `mongo_topology_type: "Sharded"`, список шардов, `helloDoc.documents_count = 1000`
- `GET /helloDoc/count` → `{"items_count": 1000}`
- Swagger — http://localhost:8080/docs

**Количество документов в каждом шарде:**

```shell
docker compose exec -T shard1 mongosh --port 27018 --quiet --eval 'db.getSiblingDB("somedb").helloDoc.countDocuments()'
docker compose exec -T shard2 mongosh --port 27019 --quiet --eval 'db.getSiblingDB("somedb").helloDoc.countDocuments()'
```

Сумма по шардам = 1000 (распределение примерно поровну, например ~519 / ~481).

## Остановка

```shell
docker compose down        # остановить
docker compose down -v     # остановить и удалить данные (volumes)
```
