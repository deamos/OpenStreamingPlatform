# -*- coding: UTF-8 -*-
from gevent import monkey

monkey.patch_all(thread=True)

# Import Standary Python Libraries

import sys
import logging
import os
import uuid

# Import 3rd Party Libraries
from flask import Flask, redirect, request, abort, flash
from flask_cors import CORS
from werkzeug.middleware.proxy_fix import ProxyFix

# Import Paths
cwp = sys.path[0]
sys.path.append(cwp)

version = "0.9.11"

# ----------------------------------------------------------------------------#
# Configuration Imports
# ----------------------------------------------------------------------------#
try:
    from conf import config

except:
    from dotenv import load_dotenv

    class configObj:
        pass

    load_dotenv()
    config = configObj()
    config.ospCoreAPI = os.getenv("OSP_API_HOST")
    config.secretKey = os.getenv("OSP_RTMP_SECRETKEY")
    config.debugMode = os.getenv("OSP_RTMP_DEBUG").lower() in ("true", "1", "t")

    config.redisHost = os.getenv("OSP_REDIS_HOST", "127.0.0.1")
    config.redisPort = int(os.getenv("OSP_REDIS_PORT", 6379))
    config.redisPassword = os.getenv("OSP_REDIS_PASSWORD", "")

# ----------------------------------------------------------------------------#
# Global Vars Imports
# ----------------------------------------------------------------------------#
from globals import globalvars

# ----------------------------------------------------------------------------#
# App Configuration Setup
# ----------------------------------------------------------------------------#
coreNginxRTMPAddress = "127.0.0.1"

globalvars.apiLocation = config.ospCoreAPI

app = Flask(__name__)

# Flask App Environment Setup
app.debug = config.debugMode
app.wsgi_app = ProxyFix(app.wsgi_app)
app.jinja_env.cache = {}
app.config["WEB_ROOT"] = globalvars.videoRoot

app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_NAME"] = "ospSession"
app.config["SECRET_KEY"] = config.secretKey

logger = logging.getLogger("gunicorn.error").handlers

# ----------------------------------------------------------------------------#
# Begin App Initialization
# ----------------------------------------------------------------------------#

####### Sentry.IO Metrics and Error Logging (Disabled by Default) #######
if hasattr(config, "sentryIO_Enabled") and hasattr(config, "sentryIO_DSN"):
    if config.sentryIO_Enabled:
        import sentry_sdk
        from sentry_sdk.integrations.flask import FlaskIntegration

        sentryEnv = "Not Specified"
        if hasattr(config, "sentryIO_Environment"):
            sentryEnv = config.sentryIO_Environment

        sentry_sdk.init(
            dsn=config.sentryIO_DSN,
            integrations=[
                FlaskIntegration()
            ],
            # Set traces_sample_rate to 1.0 to capture 100%
            # of transactions for performance monitoring.
            # We recommend adjusting this value in production.
            traces_sample_rate=1.0,
            release=version,
            environment=sentryEnv,
            server_name="osp_rtmp" + str(uuid.uuid4),
            _experiments={
                "profiles_sample_rate": 1.0,
            }
        )

# Initialize Flask-CORS Config
cors = CORS(app, resources={r"/apiv1/*": {"origins": "*"}})

# ----------------------------------------------------------------------------#
# Blueprint Filter Imports
# ----------------------------------------------------------------------------#
from blueprints.rtmp import rtmp_bp
from blueprints.root import root_bp
from blueprints.api import api_v1

# Register all Blueprints
app.register_blueprint(rtmp_bp)
app.register_blueprint(root_bp)
app.register_blueprint(api_v1)

# ----------------------------------------------------------------------------#
# Health Monitor and PID Cleanup
# ----------------------------------------------------------------------------#
import threading
import time
import signal
import requests

def cleanup_stale_pids():
    r = globalvars.get_redis()
    for key in r.scan_iter("osp:rtmp:pids:*"):
        for pid in r.smembers(key):
            try:
                os.kill(int(pid), signal.SIGTERM)
                app.logger.info(f"Killed stale ffmpeg process PID {pid} for {key}")
            except ProcessLookupError:
                pass
        r.delete(key)

def restream_monitor_thread():
    import subprocess
    import time
    logger = logging.getLogger("osp-rtmp")
    while True:
        try:
            r = globalvars.get_redis()
            if not hasattr(globalvars, 'restreamMetadata'):
                globalvars.restreamMetadata = {}
                
            now = time.time()
            for channel_loc, meta_dict in list(globalvars.restreamMetadata.items()):
                status_payload = {}
                for dest_id, meta in list(meta_dict.items()):
                    proc = globalvars.restreamSubprocesses.get(channel_loc, {}).get(dest_id)
                    retcode = proc.poll() if proc is not None else -1
                    
                    if proc is not None and retcode is None:
                        # Process is running normally
                        # If running smoothly for > 30 seconds, reset retry counter
                        if now - meta.get("last_start_time", now) > 30:
                            meta["retry_count"] = 0
                        meta["state"] = "Running"
                        status_payload[dest_id] = {"state": "Running", "message": ""}
                    else:
                        # Process is terminated or never started
                        if proc is not None:
                            logger.warning(f"[HealthMonitor] Restream ffmpeg for {channel_loc} to dest {dest_id} exited with {retcode}")
                            try:
                                del globalvars.restreamSubprocesses[channel_loc][dest_id]
                            except KeyError:
                                pass
                        
                        retry_count = meta.get("retry_count", 0)
                        # Progressive backoff:
                        # Attempts 0-4: 5s delay
                        # Attempts 5-9: 30s delay
                        # Attempts 10+: 60s delay
                        if retry_count < 5:
                            backoff_delay = 5
                        elif retry_count < 10:
                            backoff_delay = 30
                        else:
                            backoff_delay = 60
                            
                        time_since_retry = now - meta.get("last_retry_time", 0)
                        
                        if time_since_retry >= backoff_delay:
                            meta["retry_count"] = retry_count + 1
                            meta["last_retry_time"] = now
                            meta["state"] = "Retrying"
                            logger.info(f"[HealthMonitor] Retrying restream for {channel_loc} to dest {dest_id} (Attempt {meta['retry_count']}, backoff {backoff_delay}s)")
                            
                            try:
                                p = subprocess.Popen(
                                    meta["cmd"],
                                    stdout=subprocess.DEVNULL,
                                    stderr=subprocess.PIPE,
                                )
                                if channel_loc not in globalvars.restreamSubprocesses:
                                    globalvars.restreamSubprocesses[channel_loc] = {}
                                globalvars.restreamSubprocesses[channel_loc][dest_id] = p
                                r.sadd(f"osp:rtmp:pids:{channel_loc}", str(p.pid))
                                
                                from blueprints.rtmp import log_stream
                                t = threading.Thread(target=log_stream, args=(p.stderr, channel_loc, meta["name"]), daemon=True)
                                t.start()
                                
                                meta["last_start_time"] = now
                                meta["state"] = "Running"
                                status_payload[dest_id] = {"state": "Running", "message": ""}
                            except Exception as restart_err:
                                logger.error(f"[HealthMonitor] Failed to restart restream: {restart_err}")
                                meta["state"] = "Error"
                                status_payload[dest_id] = {"state": "Error", "message": str(restart_err)}
                        else:
                            remaining = int(backoff_delay - time_since_retry)
                            meta["state"] = "Retrying"
                            status_payload[dest_id] = {
                                "state": "Retrying",
                                "message": f"Retry in {remaining}s (Attempt {retry_count})"
                            }
                
                if status_payload:
                    try:
                        requests.post(
                            globalvars.apiLocation + "/apiv1/rtmp/restreamStatus",
                            json={"channelLoc": channel_loc, "status": status_payload},
                            timeout=5
                        )
                    except Exception as e:
                        logger.error(f"Failed to push restream status to core: {e}")
        except Exception as e:
            app.logger.error(f"[HealthMonitor] Error in monitor loop: {e}")
        time.sleep(5)

cleanup_stale_pids()
monitor = threading.Thread(target=restream_monitor_thread, daemon=True)
monitor.start()

# ----------------------------------------------------------------------------#
# Finalize App Init
# ----------------------------------------------------------------------------#
if __name__ == "__main__":
    app.run(Debug=config.debugMode)
