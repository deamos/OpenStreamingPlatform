from flask import Blueprint, render_template, request, render_template_string
from sqlalchemy import and_

from classes import RecordedVideo
from classes import Channel
from functions import themes
from functions import cachedDbCalls

clips_bp = Blueprint("clips", __name__, url_prefix="/clips")


@clips_bp.route("/")
def clips_page():
    query = RecordedVideo.Clips.query.filter_by(published=True).join(
        Channel.Channel,
        and_(
            Channel.Channel.id == RecordedVideo.Clips.channelID,
            Channel.Channel.protected == False,
            Channel.Channel.private == False
        )
    ).order_by(RecordedVideo.Clips.views.desc())
    
    clipList = query.limit(15).all()
    return render_template(
        themes.checkOverride("clips.html"),
        clipList=clipList,
        title="Clips",
    )


@clips_bp.route("/load")
def clips_load_more():
    page = request.args.get("page", 2, type=int)
    channelId = request.args.get("channelId", type=int)
    limit = 15
    offset = (page - 1) * limit
    sysSettings = cachedDbCalls.getSystemSettings()
    
    query = RecordedVideo.Clips.query.filter_by(published=True)
    if channelId is not None:
        query = query.filter_by(channelID=channelId)
    else:
        query = query.join(
            Channel.Channel,
            and_(
                Channel.Channel.id == RecordedVideo.Clips.channelID,
                Channel.Channel.protected == False,
                Channel.Channel.private == False
            )
        )
    query = query.order_by(RecordedVideo.Clips.views.desc())
    
    clipList = query.offset(offset).limit(limit).all()
    
    template_str = """
    {% import "themes/" + sysSettings.systemTheme + "/macros/cards.html" as cards with context %}
    {% for clip in clipList %}
        {{ cards.clip_card(clip) }}
    {% endfor %}
    """
    return render_template_string(template_str, clipList=clipList, sysSettings=sysSettings)
