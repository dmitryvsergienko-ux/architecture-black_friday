#!/usr/bin/env bash
#
# Инициализация шардированного кластера MongoDB.
# Запускать из каталога mongo-sharding ПОСЛЕ `docker compose up -d`.
#
set -euo pipefail
cd "$(dirname "$0")/.."

wait_ready() {  # ждём, пока mongod начнёт отвечать на ping
  local svc="$1" port="$2" i
  echo "Ожидание готовности $svc:$port ..."
  for i in $(seq 1 60); do
    if docker compose exec -T "$svc" mongosh --port "$port" --quiet \
         --eval "db.adminCommand('ping').ok" 2>/dev/null | grep -q 1; then
      echo "  $svc готов"; return 0
    fi
    sleep 2
  done
  echo "  ТАЙМАУТ ожидания $svc"; return 1
}

wait_primary() {  # ждём избрания PRIMARY в реплика-сете
  local svc="$1" port="$2" i
  echo "Ожидание PRIMARY в $svc ..."
  for i in $(seq 1 60); do
    if docker compose exec -T "$svc" mongosh --port "$port" --quiet \
         --eval "db.hello().isWritablePrimary" 2>/dev/null | grep -q true; then
      echo "  $svc: PRIMARY избран"; return 0
    fi
    sleep 2
  done
  echo "  ТАЙМАУТ ожидания PRIMARY в $svc"; return 1
}

# 1. Дожидаемся, пока поднимутся mongod-инстансы
wait_ready configSrv 27017
wait_ready shard1 27018
wait_ready shard2 27019

# 2. Инициализируем реплика-сеты (config server + два шарда)
echo "== rs.initiate: config_server =="
docker compose exec -T configSrv mongosh --port 27017 --quiet <<'EOF'
rs.initiate({ _id: "config_server", configsvr: true, members: [{ _id: 0, host: "configSrv:27017" }] })
EOF

echo "== rs.initiate: shard1 =="
docker compose exec -T shard1 mongosh --port 27018 --quiet <<'EOF'
rs.initiate({ _id: "shard1", members: [{ _id: 0, host: "shard1:27018" }] })
EOF

echo "== rs.initiate: shard2 =="
docker compose exec -T shard2 mongosh --port 27019 --quiet <<'EOF'
rs.initiate({ _id: "shard2", members: [{ _id: 0, host: "shard2:27019" }] })
EOF

# 3. Ждём, пока в каждом реплика-сете изберётся PRIMARY
wait_primary configSrv 27017
wait_primary shard1 27018
wait_primary shard2 27019

# 4. Регистрируем шарды в роутере
wait_ready mongos_router 27020
echo "== sh.addShard =="
docker compose exec -T mongos_router mongosh --port 27020 --quiet <<'EOF'
sh.addShard("shard1/shard1:27018")
sh.addShard("shard2/shard2:27019")
EOF

# 5. Включаем шардирование БД somedb и коллекции helloDoc (по hashed _id)
echo "== enableSharding / shardCollection =="
docker compose exec -T mongos_router mongosh --port 27020 --quiet <<'EOF'
sh.enableSharding("somedb")
sh.shardCollection("somedb.helloDoc", { _id: "hashed" })
EOF

# 6. Наполняем коллекцию 1000 документами (через mongos -> распределяются по шардам)
echo "== seed: 1000 документов =="
docker compose exec -T mongos_router mongosh --port 27020 --quiet <<'EOF'
use somedb
const docs = [];
for (let i = 0; i < 1000; i++) docs.push({ age: i, name: "ly" + i });
db.helloDoc.insertMany(docs);
print("Всего документов (через mongos):", db.helloDoc.countDocuments());
EOF

# 7. Показываем распределение по шардам
echo "== Распределение документов по шардам =="
echo -n "shard1: "
docker compose exec -T shard1 mongosh --port 27018 --quiet --eval \
  'db.getSiblingDB("somedb").helloDoc.countDocuments()'
echo -n "shard2: "
docker compose exec -T shard2 mongosh --port 27019 --quiet --eval \
  'db.getSiblingDB("somedb").helloDoc.countDocuments()'

echo "Готово. Проверьте приложение: http://localhost:8080/  и  http://localhost:8080/helloDoc/count"
