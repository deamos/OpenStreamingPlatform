#!/usr/bin/env bash
echo 'Placing Configuration Files'
cp -u -p /opt/osp-edge/setup/nginx/locations/* /usr/local/nginx/conf/locations
cp -u -p /opt/osp-edge/setup/nginx/servers/* /usr/local/nginx/conf/servers
cp -u -p /opt/osp-edge/setup/nginx/services/* /usr/local/nginx/conf/services
mkdir -p /usr/local/nginx/conf/custom
cp -u -p /opt/osp-edge/setup/nginx/custom/* /usr/local/nginx/conf/custom

echo 'Setting up Directories'
  mkdir -p /var/www && \
  mkdir -p /var/www/live && \
  mkdir -p /var/www/live-adapt && \
  mkdir -p /var/log/osp && \
  chown -R www-data:www-data /var/www && \
  chown -R www-data:www-data /var/log/gunicorn
echo 'Setting up OSP Configuration'

export OSPCOREIP
IFS="," read -a coreArray <<< $OSPCOREIP
coreString=""
for i in "${coreArray[@]}"
do
      coreString+="allow $i;\n"
done

export OSPRTMPIP
IFS="," read -a rtmpArray <<< $OSPRTMPIP
rtmpString=""
for i in "${rtmpArray[@]}"
do
      rtmpString+="allow publish $i;\n"
done

sed -i "s/#ALLOWRTMP/$rtmpString/g" /usr/local/nginx/conf/custom/osp-edge-custom-allowedpub.conf
sed -i "s/#ALLOWCORE/$coreString/g" /usr/local/nginx/conf/custom/osp-edge-custom-nginxstat.conf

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
} > /usr/local/nginx/conf/custom/osp-edge-custom-webrtc.conf


echo 'Starting OSP'
supervisord --nodaemon --configuration /opt/osp-edge/supervisord.conf
