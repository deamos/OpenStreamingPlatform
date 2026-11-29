#!/usr/bin/env bash
echo 'Placing Configuration Files'
cp -u -p /opt/osp/installs/nginx-core/nginx.conf /usr/local/nginx/conf/
cp -u -p /opt/osp/installs/nginx-core/mime.types /usr/local/nginx/conf/
cp -u -p /opt/osp/setup/nginx/locations/* /usr/local/nginx/conf/locations
cp -u -p /opt/osp/setup/nginx/upstream/osp-docker.conf /usr/local/nginx/conf/upstream
cp -u -p /opt/osp/setup/nginx/upstream/osp-edge.conf /usr/local/nginx/conf/upstream
cp -u -p /opt/osp/setup/nginx/upstream/osp-maps.conf /usr/local/nginx/conf/upstream

# When OSP_RTMP_SERVER is set (split Docker/distributed deployment), OSP-Core has no local
# rtmp {} block, so proxy WHIP/WHEP signaling to OSP-RTMP on port 5999.
if [ -n "${OSP_RTMP_SERVER:-}" ]; then
  cat > /usr/local/nginx/conf/locations/osp-webrtc.conf <<EOF
location ^~ /whep/session/ {
    proxy_pass http://${OSP_RTMP_SERVER}:5999;
    proxy_http_version 1.1;
    proxy_set_header Connection "";
    proxy_set_header Host \$host:\$server_port;
    proxy_set_header X-Real-IP \$remote_addr;
    proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto \$scheme;
    proxy_buffering off;
    proxy_cache off;
}

location /whep {
    auth_request /ospAuth;
    proxy_pass http://${OSP_RTMP_SERVER}:5999;
    proxy_http_version 1.1;
    proxy_set_header Connection "";
    proxy_set_header Host \$host:\$server_port;
    proxy_set_header X-Real-IP \$remote_addr;
    proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto \$scheme;
    proxy_buffering off;
    proxy_cache off;
}

location /whip {
    proxy_pass http://${OSP_RTMP_SERVER}:5999;
    proxy_http_version 1.1;
    proxy_set_header Connection "";
    proxy_set_header Host \$host:\$server_port;
    proxy_set_header X-Real-IP \$remote_addr;
    proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto \$scheme;
    proxy_buffering off;
    proxy_cache off;
}

location /flv {
    auth_request /ospAuth;
    proxy_pass http://${OSP_RTMP_SERVER}:5999;
    proxy_http_version 1.1;
    proxy_set_header Connection "";
    proxy_set_header Host \$host:\$server_port;
    proxy_set_header X-Real-IP \$remote_addr;
    proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto \$scheme;
    proxy_buffering off;
    proxy_cache off;
}
EOF
fi

# Proxy XMPP WebSocket (/ws) and BOSH (/http-bind/) directly to ejabberd, bypassing Flask/Gunicorn
if [ -n "${OSP_EJABBERD_RPCHOST:-}" ]; then
  cat > /usr/local/nginx/conf/locations/ejabberd.conf <<EOF
location /ws {
    proxy_pass http://${OSP_EJABBERD_RPCHOST}:5280/ws;
    proxy_http_version 1.1;
    proxy_set_header Upgrade \$http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_set_header Host \$host;
    proxy_set_header X-Real-IP \$remote_addr;
    proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto \$scheme;
    proxy_redirect off;
    proxy_buffering off;
    proxy_read_timeout 3600s;
    proxy_send_timeout 3600s;
    tcp_nodelay on;
}

location /http-bind/ {
    proxy_pass http://${OSP_EJABBERD_RPCHOST}:5280/bosh;
    proxy_http_version 1.1;
    proxy_set_header Connection "";
    proxy_set_header Host \$host;
    proxy_set_header X-Forwarded-For \$remote_addr;
    proxy_redirect off;
    proxy_buffering off;
    proxy_read_timeout 65s;
    proxy_send_timeout 65s;
    keepalive_timeout 65s;
    tcp_nodelay on;
}
EOF
fi

echo 'Setting up Directories'
mkdir -p /var/www && \
  mkdir -p /var/www/live && \
  mkdir -p /var/www/videos && \
  mkdir -p /var/www/live-adapt && \
  mkdir -p /var/www/stream-thumb && \
  mkdir -p /var/www/images  && \
  mkdir -p /var/www/keys && \
  mkdir -p /var/www/keys-adapt && \
  mkdir -p /var/www/pending && \
  mkdir -p /var/www/ingest && \
  mkdir -p /var/log/gunicorn && \
  mkdir -p /var/log/osp && \
  chown -R www-data:www-data /var/www && \
  chown -R www-data:www-data /var/log/gunicorn
echo 'Setting up OSP Configuration'

echo 'Performing DB Migrations'
cd /opt/osp

flask db upgrade
cd /

echo 'Fixing OSP Permissions Post Migration'
chown -R www-data:www-data /opt/osp

export OSP_CORE_TYPE

echo "Starting OSP-$OSP_CORE_TYPE"
case "$OSP_CORE_TYPE" in
 celery) supervisord --nodaemon --configuration /opt/osp/docker-files.d/supervisord-celery.conf ;;
 beat) supervisord --nodaemon --configuration /opt/osp/docker-files.d/supervisord-celery-beat.conf ;;
 core) supervisord --nodaemon --configuration /opt/osp/docker-files.d/supervisord.conf ;;
    *) supervisord --nodaemon --configuration /opt/osp/docker-files.d/supervisord.conf ;;
esac
