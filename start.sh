#!/usr/bin/env sh
set -e
PORT_TO_USE="${PORT:-8080}"
Point nginx at Railway's dynamic $PORT if nginx.conf listens on 80
sed -i "s/listen 80;/listen ${PORT_TO_USE};/g" /etc/nginx/conf.d/default.conf
sed -i "s/listen [::]:80;/listen [::]:${PORT_TO_USE};/g" /etc/nginx/conf.d/default.conf
uvicorn server:app --host 127.0.0.1 --port 8001 &
UVICORN_PID=$!
nginx -g "daemon off;" &
NGINX_PID=$!
trap 'kill $UVICORN_PID $NGINX_PID 2>/dev/null || true' INT TERM
wait -n $UVICORN_PID $NGINX_PID
exit $?
