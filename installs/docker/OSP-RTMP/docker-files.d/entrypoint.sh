#!/usr/bin/env bash
echo 'Placing Configuration Files'
cp -u -p /opt/osp-rtmp/setup/nginx/servers/* /usr/local/nginx/conf/servers
cp -u -p /opt/osp-rtmp/setup/nginx/services/* /usr/local/nginx/conf/services
cp -u -p /opt/osp-rtmp/setup/nginx/custom/osp-rtmp-custom-webrtc.conf /usr/local/nginx/conf/custom
rm -f /usr/local/nginx/conf/custom/osp-rtmp-custom-ome.conf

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
  chown -R www-data:www-data /var/log/gunicorn && \
  chown -R www-data:www-data /var/log/osp
echo 'Setting up OSP Configuration'

export OSP_API_HOST
export OSP_RTMP_SECRETKEY
export OSP_RTMP_DEBUG
export OSP_WEBRTC_CANDIDATE_IP
export OSP_WEBRTC_UDP_PORT
export OSP_WEBRTC_STUN_SERVER
export OSP_WEBRTC_STUN_REFRESH

_sanitize_nginx_val() {
  printf '%s' "$1" | tr -d ';\r\n"'\'' '
}

{
  echo "webrtc_candidate_ip $(_sanitize_nginx_val "${OSP_WEBRTC_CANDIDATE_IP:-auto}");"
  echo "webrtc_udp_port $(_sanitize_nginx_val "${OSP_WEBRTC_UDP_PORT:-8000}");"
  echo "webrtc_stun_server $(_sanitize_nginx_val "${OSP_WEBRTC_STUN_SERVER:-stun:stun.l.google.com:19302}");"
  echo "webrtc_stun_refresh $(_sanitize_nginx_val "${OSP_WEBRTC_STUN_REFRESH:-60s}");"
  echo "webrtc_max_sessions 256;"
  echo "webrtc_opus_complexity $(_sanitize_nginx_val "${OSP_WEBRTC_OPUS_COMPLEXITY:-5}");"
  echo "webrtc_opus_bitrate $(_sanitize_nginx_val "${OSP_WEBRTC_OPUS_BITRATE:-96000}");"
} > /usr/local/nginx/conf/custom/osp-rtmp-custom-webrtc.conf


echo 'Fixing OSP Permissions Post Migration'
chown -R www-data:www-data /opt/osp-rtmp

echo 'Starting OSP'
supervisord --nodaemon --configuration /opt/osp-rtmp/docker-files.d/supervisord.conf
