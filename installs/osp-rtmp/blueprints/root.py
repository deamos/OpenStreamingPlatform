import requests
from flask import (
    Blueprint,
    request,
    url_for,
    render_template,
    redirect,
    current_app,
    send_from_directory,
    abort,
    flash,
)

from globals.globalvars import apiLocation

root_bp = Blueprint("root", __name__)


@root_bp.route("/playbackAuth", methods=["POST"])
def playback_auth_handler():
    stream = request.form["name"]
    clientIP = request.form["addr"]
    flashver = request.form.get("flashver", "")
    username = request.form.get("username", "")
    secureHash = request.form.get("hash", "")

    # Allow internal localhost RTMP relays (e.g. ffmpeg adaptive/restream),
    # but always validate WebRTC WHEP and HTTP-FLV playback even when proxied locally.
    if clientIP in ("127.0.0.1", "localhost") and not flashver.startswith(("webrtc-whep", "flv_live")):
        return "OK"

    r = requests.post(
        apiLocation + "/apiv1/rtmp/playbackauth",
        data={
            "name": stream,
            "addr": clientIP,
            "username": username,
            "hash": secureHash,
            "flashver": flashver,
        },
    )
    results = r.json()
    if results == "OK" or (isinstance(results, dict) and results.get("results") is True):
        return "OK"
    else:
        return abort(400)
