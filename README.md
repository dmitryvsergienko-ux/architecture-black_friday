# Проектная работа «Мобильный мир»

Эволюция стенда онлайн-магазина: PoC с одним инстансом MongoDB → отказоустойчивый
масштабируемый кластер (шардирование + репликация + кеширование). В каталоге `schemas/`
— схемы целевой архитектуры (включая Service Discovery, балансировку и CDN).

## Структура репозитория

| Путь | Содержимое |
|---|---|
| `mongo-sharding/` | Задание 2 — шардирование MongoDB (2 шарда) |
| `mongo-sharding-repl/` | Задание 3 — + репликация (по 3 узла на шард) |
| `sharding-repl-cache/` | **Задания 2–4 — финальная реализация** (шардирование + репликация + кеш Redis) |
| `schemas/` | Схемы draw.io (5 вариантов); **итоговая — `schema_5_cdn.drawio`** |

Приложение запускается из официального образа **`kazhem/pymongo_api:1.0.0`** (сборка не требуется).

## Запуск финальной реализации (для проверки)

```shell
cd sharding-repl-cache
docker compose up -d            # приложение, Redis и кластер MongoDB
bash scripts/init-cluster.sh    # инициализация шардинга+репликации и наполнение (1000 документов)
```

Скрипт сам ждёт готовности узлов и выбора PRIMARY.

## Проверка

1. Статус сервисов: `docker compose ps`
2. http://localhost:8080/ — JSON о MongoDB: `mongo_topology_type: "Sharded"`,
   `shards` (два реплика-сета по 3 узла), `helloDoc.documents_count: 1000`, `cache_enabled: true`.
3. http://localhost:8080/helloDoc/count → `{"items_count": 1000}`
4. Документы по шардам и число реплик:
   ```shell
   docker compose exec -T shard1-1 mongosh --port 27018 --quiet --eval 'db.getSiblingDB("somedb").helloDoc.countDocuments()'
   docker compose exec -T shard2-1 mongosh --port 27019 --quiet --eval 'db.getSiblingDB("somedb").helloDoc.countDocuments()'
   docker compose exec -T shard1-1 mongosh --port 27018 --quiet --eval 'rs.status().members.length'   # = 3
   ```
5. Кеш — повторные `/helloDoc/users` < 100 мс (первый ~1 с из-за искусственной задержки):
   ```shell
   for n in 1 2 3; do curl -s -o /dev/null -w "call $n: %{time_total}s\n" http://localhost:8080/helloDoc/users; done
   ```
6. Swagger: http://localhost:8080/docs

Подробные инструкции по каждому стенду — в их `README.md`.

## Итоговая схема

`schemas/schema_5_cdn.drawio` — шардирование + репликация + кеш Redis + API Gateway (балансировка)
+ Consul (Service Discovery) + CDN по регионам.
