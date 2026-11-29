FROM ubuntu:24.04
MAINTAINER David Lockwood

ARG OSP_VERSION=0.9.11
ARG OSP_GIT_BRANCH=build/0.9.x

ARG NGINX_VERSION=1.31.9
ARG NGINX_WEBRTC_VERSION=0.1.3-alpha
ARG NGINX_ZLIB_VERSION=1.3.2

ARG DEFAULT_API=http://127.0.0.1:5010
ARG DEFAULT_FLASK_SECRET=CHANGEME
ARG DEFAULT_DEBUG=false

ARG DEFAULT_REDIS_HOST=redis
ARG DEFAULT_REDIS_PORT=6379
ARG DEFAULT_REDIS_PASSWORD=

ARG DEFAULT_WEBRTC_CANDIDATE_IP=auto
ARG DEFAULT_WEBRTC_UDP_PORT=8000

ARG DEFAULT_TZ="ETC/UTC"

ENV OSP_API_HOST=$DEFAULT_API
ENV OSP_RTMP_SECRETKEY=$DEFAULT_FLASK_SECRET
ENV OSP_RTMP_DEBUG=$DEFAULT_DEBUG

ENV OSP_REDIS_HOST=$DEFAULT_REDIS_HOST
ENV OSP_REDIS_PORT=$DEFAULT_REDIS_PORT
ENV OSP_REDIS_PASSWORD=$DEFAULT_REDIS_PASSWORD

ENV OSP_WEBRTC_CANDIDATE_IP=$DEFAULT_WEBRTC_CANDIDATE_IP
ENV OSP_WEBRTC_UDP_PORT=$DEFAULT_WEBRTC_UDP_PORT

EXPOSE 1935/tcp
EXPOSE 5999/tcp
EXPOSE 8000/udp

# Get initial dependancies
RUN apt update
RUN apt install -y wget build-essential pkg-config libpcre3 libpcre3-dev libpcre2-dev libssl-dev unzip libpq-dev curl git \
  libsrtp2-dev libopus-dev libavcodec-dev libswresample-dev libavutil-dev

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get -y install tzdata

ENV TZ=$DEFAULT_TZ

RUN apt install -y bash

# Download OSP from Repo
#RUN cd /tmp && \
#  wget "https://gitlab.com/Deamos/flask-nginx-rtmp-manager/-/archive/${OSP_VERSION}/flask-nginx-rtmp-manager-${OSP_VERSION}.tar.gz" && \
#  tar zxf flask-nginx-rtmp-manager-${OSP_VERSION}.tar.gz && \
#  rm flask-nginx-rtmp-manager-${OSP_VERSION}.tar.gz

# Clone Branch Instead
#RUN mkdir /repo
#RUN cd /repo && git clone https://gitlab.com/Deamos/flask-nginx-rtmp-manager.git && cd flask-nginx-rtmp-manager && git checkout ${OSP_GIT_BRANCH}

# Build from Local Directory (repo root build context)
RUN mkdir -p /opt/osp-rtmp/installs /opt/osp-rtmp/docker-files.d
COPY installs/nginx-core /opt/osp-rtmp/installs/nginx-core
COPY installs/osp-rtmp /opt/osp-rtmp
COPY installs/docker/OSP-RTMP/docker-files.d /opt/osp-rtmp/docker-files.d

# Make OSP Install Directory
#RUN mkdir -p /opt/osp-rtmp
#RUN cp -R /opt/osp-rtmp/installs/osp-rtmp/* /opt/osp-rtmp/

# Transfer OSP Docker Files
#COPY docker-files.d/entrypoint.sh /opt/osp-rtmp
#COPY docker-files.d/supervisord.conf /opt/osp-rtmp

# Create the www-data user
#RUN set -x ; \
#  addgroup -g 82 -S www-data ; \
#  adduser -u 82 -D -S -G www-data www-data && exit 0 ; exit 1

# Set the OSP directory to www-data
RUN chown -R www-data:www-data /opt/osp-rtmp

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

RUN cd /tmp && \
    wget -q "https://github.com/madler/zlib/archive/refs/tags/v${NGINX_ZLIB_VERSION}.tar.gz" && \
    tar xfz v${NGINX_ZLIB_VERSION}.tar.gz

# Compile NGINX with the NGINX-HTTP-WEBRTC Module
RUN cd /tmp/nginx-${NGINX_VERSION} && \
  ./configure \
  --with-http_ssl_module \
  --with-http_v2_module \
  --with-http_auth_request_module \
  --with-http_stub_status_module \
  --with-threads \
  --with-cc-opt="-O2 -Wimplicit-fallthrough=0" \
  --add-module=../nginx-http-webrtc-module-${NGINX_WEBRTC_VERSION} \
  --add-module=../nginx-sticky-module-ng-master \
  --with-zlib=../zlib-${NGINX_ZLIB_VERSION} && \
  cd /tmp/nginx-${NGINX_VERSION} && make && make install

RUN rm -rf /tmp/nginx-${NGINX_VERSION}

# Configure NGINX
RUN mkdir /usr/local/nginx/conf/servers
RUN mkdir /usr/local/nginx/conf/services
RUN mkdir /usr/local/nginx/conf/custom
RUN mkdir /opt/osp-rtmp/rtmpsocket
RUN cp /opt/osp-rtmp/installs/nginx-core/nginx.conf /usr/local/nginx/conf/
RUN cp /opt/osp-rtmp/installs/nginx-core/mime.types /usr/local/nginx/conf/
RUN cp /opt/osp-rtmp/installs/nginx-core/osp-custom-*.conf /usr/local/nginx/conf/custom
RUN cp /opt/osp-rtmp/setup/nginx/custom/* /usr/local/nginx/conf/custom
RUN cp /opt/osp-rtmp/setup/nginx/servers/* /usr/local/nginx/conf/servers
RUN cp /opt/osp-rtmp/setup/nginx/services/* /usr/local/nginx/conf/services
RUN chown -R www-data:www-data /opt/osp-rtmp/rtmpsocket

# Install Python, Gunicorn, and uWSGI
RUN apt install -y python3 python3-pip uwsgi-plugin-python3 python3-dev python3-setuptools python3-venv

# Setup Python Virtual Environment
RUN python3 -m venv /opt/venv
# Enable venv
ENV PATH="/opt/venv/bin:$PATH"

# Upgrade PIP
RUN pip3 install --upgrade pip

# Install OSP Dependancies
RUN pip3 install -r /opt/osp-rtmp/setup/requirements.txt
RUN pip3 install cryptography==3.3.2

# Setup FFMPEG for recordings and Thumbnails
RUN apt install -y ffmpeg

# Add Dialog (used in osp-config.sh)
RUN apt install -y dialog

# Install Supervisor
RUN apt install -y supervisor
RUN mkdir -p /var/log/supervisor

EXPOSE 1935
EXPOSE 5999
EXPOSE 8000/udp
EXPOSE 9000

VOLUME ["/var/www", "/usr/local/nginx/conf", "/opt/osp-rtmp/conf"]

RUN chmod +x /opt/osp-rtmp/docker-files.d/entrypoint.sh
ENTRYPOINT ["/bin/sh","-c", "/opt/osp-rtmp/docker-files.d/entrypoint.sh"]
