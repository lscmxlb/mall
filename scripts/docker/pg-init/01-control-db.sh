#!/bin/sh
# postgres 容器首次初始化时建控制平面库（租户平面库 = POSTGRES_DB，由镜像自动创建）。
# 租户库不在此预建：provision_tenant 开通时按需 CREATE DATABASE。
set -eu

CONTROL_DB="${POSTGRES_CONTROL_DB:-mall_control}"

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<EOSQL
SELECT 'CREATE DATABASE "$CONTROL_DB"'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = '$CONTROL_DB')\gexec
EOSQL
