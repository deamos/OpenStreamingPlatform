#!/usr/bin/env bash
# NOTE: Legacy standalone edge setup script. Prefer using ./osp-config.sh for full OSP-Edge installation.

cwd=$PWD

read -p 'Enter the IP Address of the Primary OSP Node:' ipaddress

NGINX_VERSION="1.31.9"
NGINX_WEBRTC_VERSION="0.1.3-alpha"
NGINX_ZLIB_VERSION="1.3.2"

# Get Dependancies
sudo apt-get update
sudo apt-get install build-essential pkg-config libpcre2-dev libssl-dev libsrtp2-dev libopus-dev libavcodec-dev libswresample-dev libavutil-dev unzip git -y

# Build Nginx with nginx-http-webrtc-module
if cd /tmp
then
        sudo wget "https://nginx.org/download/nginx-${NGINX_VERSION}.tar.gz"
        sudo wget -O "nginx-http-webrtc-module-${NGINX_WEBRTC_VERSION}.tar.gz" "https://github.com/deamos/nginx-http-webrtc-module/archive/refs/tags/v${NGINX_WEBRTC_VERSION}.tar.gz"
        sudo wget -O "zlib-${NGINX_ZLIB_VERSION}.tar.gz" "https://github.com/madler/zlib/archive/refs/tags/v${NGINX_ZLIB_VERSION}.tar.gz"
        sudo tar xvfz "nginx-${NGINX_VERSION}.tar.gz"
        sudo tar xvfz "nginx-http-webrtc-module-${NGINX_WEBRTC_VERSION}.tar.gz"
        sudo tar xvfz "zlib-${NGINX_ZLIB_VERSION}.tar.gz"
        if cd "nginx-${NGINX_VERSION}"
        then
                ./configure --with-http_ssl_module --with-http_v2_module --with-http_auth_request_module --with-threads --add-module="../nginx-http-webrtc-module-${NGINX_WEBRTC_VERSION}" --with-zlib="../zlib-${NGINX_ZLIB_VERSION}" --with-cc-opt="-O2 -Wimplicit-fallthrough=0"
                make -j"$(nproc)"
                sudo make install
        else
                echo "Unable to Build Nginx! Aborting."
                exit 1
        fi
else
        echo "Unable to Download Nginx due to missing /tmp! Aborting."
        exit 1
fi

cd $cwd

# Grab Configuration
sudo cp *.conf /usr/local/nginx/conf/

# Setup Configuration with IP
sed -i "s/CHANGEME/$ipaddress/g" /usr/local/nginx/conf/osp-rtmp.conf
sed -i "s/CHANGEME/$ipaddress/g" /usr/local/nginx/conf/nginx.conf

# Enable SystemD

sudo cp nginx-osp.service /etc/systemd/system/osp-edge.service
sudo systemctl daemon-reload
sudo systemctl enable osp-edge.service

# Create HLS directory
sudo mkdir -p /var/www
sudo mkdir -p /var/www/live
sudo mkdir -p /var/www/live-adapt

sudo chown -R www-data:www-data /var/www

#Setup FFMPEG for recordings and Thumbnails
sudo add-apt-repository ppa:jonathonf/ffmpeg-4 -y
sudo apt-get update
sudo apt-get install ffmpeg -y

# Start Nginx
sudo systemctl start osp-edge.service
