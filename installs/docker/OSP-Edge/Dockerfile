FROM alpine:latest
MAINTAINER David Lockwood

ARG OSP_VERSION="0.9.11"

ARG NGINX_VERSION=1.31.9
ARG NGINX_WEBRTC_VERSION=0.1.2-alpha
ARG NGINX_ZLIB_VERSION=1.3.2

ARG DEFAULT_COREIP="127.0.0.1"
ARG DEFAULT_RTMPIP="127.0.0.1"
ARG DEFAULT_WEBRTC_CANDIDATE_IP="auto"
ARG DEFAULT_WEBRTC_UDP_PORT=8000

ARG DEFAULT_TZ="ETC/UTC"

ENV OSPCOREIP=$DEFAULT_COREIP
ENV OSPRTMPIP=$DEFAULT_RTMPIP
ENV OSP_WEBRTC_CANDIDATE_IP=$DEFAULT_WEBRTC_CANDIDATE_IP
ENV OSP_WEBRTC_UDP_PORT=$DEFAULT_WEBRTC_UDP_PORT

EXPOSE 1935/tcp
EXPOSE 8000/udp

# Get initial dependancies
RUN apk update
RUN apk add alpine-sdk \
  pkgconf \
  pcre-dev \
  pcre2-dev \
  openssl-dev \
  libsrtp-dev \
  opus-dev \
  ffmpeg-dev \
  libffi-dev \
  wget \
  git \
  linux-headers \
  zlib-dev \
  postgresql-dev \
  gcc \
  libgcc \
  musl-dev \
  jpeg-dev

RUN apk add --no-cache tzdata

ENV TZ=$DEFAULT_TZ

RUN apk add --no-cache bash

# Download OSP from Repo
#RUN cd /tmp && \
#  wget "https://gitlab.com/Deamos/flask-nginx-rtmp-manager/-/archive/${OSP_VERSION}/flask-nginx-rtmp-manager-${OSP_VERSION}.tar.gz" && \
#  tar zxf flask-nginx-rtmp-manager-${OSP_VERSION}.tar.gz && \
#  rm flask-nginx-rtmp-manager-${OSP_VERSION}.tar.gz

# Build from Local Directory (repo root build context)
RUN mkdir -p /opt/osp-edge/installs
COPY installs/osp-edge /opt/osp-edge
COPY installs/nginx-core /opt/osp-edge/installs/nginx-core

# Transfer OSP Docker Files
COPY installs/docker/OSP-Edge/docker-files.d/entrypoint.sh /opt/osp-edge/
COPY installs/docker/OSP-Edge/docker-files.d/supervisord.conf /opt/osp-edge/

# Create the www-data user
RUN set -x ; \
  addgroup -g 82 -S www-data ; \
  adduser -u 82 -D -S -G www-data www-data && exit 0 ; exit 1

# Download NGINX
RUN cd /tmp && \
  wget https://nginx.org/download/nginx-${NGINX_VERSION}.tar.gz && \
  tar zxf nginx-${NGINX_VERSION}.tar.gz && \
  rm nginx-${NGINX_VERSION}.tar.gz

# Download the NGINX-HTTP-WEBRTC Module
RUN cd /tmp && \
  wget https://github.com/deamos/nginx-http-webrtc-module/archive/refs/tags/v${NGINX_WEBRTC_VERSION}.tar.gz && \
  tar zxf v${NGINX_WEBRTC_VERSION}.tar.gz && rm v${NGINX_WEBRTC_VERSION}.tar.gz

RUN cd /tmp && \
  wget "https://github.com/xuges/nginx-sticky-module-ng/archive/refs/heads/master.tar.gz" && \
  tar xxf master.tar.gz

# Compile NGINX with the NGINX-HTTP-WEBRTC Module
RUN cd /tmp/nginx-${NGINX_VERSION} && \
  ./configure \
  --with-http_ssl_module \
  --with-http_v2_module \
  --with-http_auth_request_module \
  --with-threads \
  --with-cc-opt="-O2 -Wimplicit-fallthrough=0" \
  --add-module=../nginx-http-webrtc-module-${NGINX_WEBRTC_VERSION} \
  --add-module=../nginx-sticky-module-ng-master && \
  cd /tmp/nginx-${NGINX_VERSION} && make && make install

RUN rm -rf /tmp/nginx-${NGINX_VERSION}

# Configure NGINX
RUN mkdir /usr/local/nginx/conf/locations
RUN mkdir /usr/local/nginx/conf/servers
RUN mkdir /usr/local/nginx/conf/services
RUN mkdir /usr/local/nginx/conf/custom
RUN cp /opt/osp-edge/installs/nginx-core/nginx.conf /usr/local/nginx/conf/
RUN cp /opt/osp-edge/installs/nginx-core/mime.types /usr/local/nginx/conf/
RUN cp /opt/osp-edge/setup/nginx/locations/* /usr/local/nginx/conf/locations
RUN cp /opt/osp-edge/setup/nginx/servers/* /usr/local/nginx/conf/servers
RUN cp /opt/osp-edge/setup/nginx/services/* /usr/local/nginx/conf/services
RUN cp /opt/osp-edge/setup/nginx/custom/* /usr/local/nginx/conf/custom


# Install Python, Gunicorn, and uWSGI
RUN apk add python3 \
  py3-pip \
  python3-dev \
  py3-gunicorn \
  uwsgi-python3

# Upgrade PIP
RUN pip3 install --upgrade pip

# Install OSP Dependancies
RUN pip3 install cryptography==3.3.2

# Setup FFMPEG for recordings and Thumbnails
RUN apk add ffmpeg

# Add Dialog (used in osp-config.sh)
RUN apk add dialog

# Install Supervisor
RUN apk add supervisor
RUN mkdir -p /var/log/supervisor

EXPOSE 1935
EXPOSE 80
EXPOSE 8000/udp

VOLUME ["/var/www", "/usr/local/nginx/conf"]

RUN chmod +x /opt/osp-edge/entrypoint.sh
ENTRYPOINT ["/bin/sh","-c", "/opt/osp-edge/entrypoint.sh"]
