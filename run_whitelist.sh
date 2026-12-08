#!/bin/bash
# 启动白名单路由版 xiaogpt(我们的 fork)
# 用法:./run_whitelist.sh   (前台,Ctrl+C 停止)
cd "$(dirname "$0")"
set -a; [ -f secrets.env ] && source secrets.env; set +a
exec .venv/bin/xiaogpt --config xiao_config.whitelist.yaml "$@"
