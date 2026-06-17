from flask import Blueprint, render_template, request, render_template_string
from sqlalchemy import and_

from classes import RecordedVideo
from classes import Channel
from functions import themes
from functions import cachedDbCalls

videos_bp = Blueprint("videos", __name__, url_prefix="/video")


@videos_bp.route("/")
def videos_page():
    query = RecordedVideo.RecordedVideo.query.filter_by(pending=False, published=True).join(
        Channel.Channel,
        and_(
            Channel.Channel.id == RecordedVideo.RecordedVideo.channelID,
            Channel.Channel.protected == False,
            Channel.Channel.private == False
        )
    ).order_by(RecordedVideo.RecordedVideo.videoDate.desc())
    
    videoList = query.limit(15).all()
    return render_template(
        themes.checkOverride("videos.html"),
        videoList=videoList,
        title="Videos",
    )


@videos_bp.route("/load")
def videos_load_more():
    page = request.args.get("page", 2, type=int)
    channelId = request.args.get("channelId", type=int)
    limit = 15
    offset = (page - 1) * limit
    sysSettings = cachedDbCalls.getSystemSettings()
    
    query = RecordedVideo.RecordedVideo.query.filter_by(pending=False, published=True)
    if channelId is not None:
        query = query.filter_by(channelID=channelId)
    else:
        query = query.join(
            Channel.Channel,
            and_(
                Channel.Channel.id == RecordedVideo.RecordedVideo.channelID,
                Channel.Channel.protected == False,
                Channel.Channel.private == False
            )
        )
    query = query.order_by(RecordedVideo.RecordedVideo.videoDate.desc())
    
    videoList = query.offset(offset).limit(limit).all()
    
    template_str = """
    {% import "themes/" + sysSettings.systemTheme + "/macros/cards.html" as cards with context %}
    {% for video in videoList %}
        {{ cards.video_card(video) }}
    {% endfor %}
    """
    return render_template_string(template_str, videoList=videoList, sysSettings=sysSettings)
