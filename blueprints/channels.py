from flask import Blueprint, request, url_for, render_template, redirect, flash, render_template_string
from flask_security import current_user
from sqlalchemy import and_

from classes.shared import db
from classes import Channel
from classes import Stream
from classes import subscriptions
from classes import RecordedVideo

from functions import themes
from functions import cachedDbCalls
from functions import securityFunc

channels_bp = Blueprint("channel", __name__, url_prefix="/channel")


@channels_bp.route("/")
def channels_page():
    sysSettings = cachedDbCalls.getSystemSettings()
    
    query = Channel.Channel.query.with_entities(
        Channel.Channel.id,
        Channel.Channel.owningUser,
        Channel.Channel.channelName,
        Channel.Channel.channelLoc,
        Channel.Channel.views,
        Channel.Channel.imageLocation,
        Channel.Channel.private
    ).filter_by(private=False)
    
    if sysSettings.showEmptyTables is False:
        video_exists = db.session.query(RecordedVideo.RecordedVideo.id).filter(
            RecordedVideo.RecordedVideo.channelID == Channel.Channel.id,
            RecordedVideo.RecordedVideo.pending == False,
            RecordedVideo.RecordedVideo.published == True
        ).exists()
        query = query.filter(video_exists)
    query = query.order_by(Channel.Channel.channelName)
    channelList = query.limit(15).all()
    
    return render_template(
        themes.checkOverride("channels.html"), channelList=channelList
    )


@channels_bp.route("/load")
def channels_load_more():
    page = request.args.get("page", 2, type=int)
    limit = 15
    offset = (page - 1) * limit
    sysSettings = cachedDbCalls.getSystemSettings()
    
    query = Channel.Channel.query.with_entities(
        Channel.Channel.id,
        Channel.Channel.owningUser,
        Channel.Channel.channelName,
        Channel.Channel.channelLoc,
        Channel.Channel.views,
        Channel.Channel.imageLocation,
        Channel.Channel.private
    ).filter_by(private=False)
    
    if sysSettings.showEmptyTables is False:
        video_exists = db.session.query(RecordedVideo.RecordedVideo.id).filter(
            RecordedVideo.RecordedVideo.channelID == Channel.Channel.id,
            RecordedVideo.RecordedVideo.pending == False,
            RecordedVideo.RecordedVideo.published == True
        ).exists()
        query = query.filter(video_exists)
    query = query.order_by(Channel.Channel.channelName)
    channelList = query.offset(offset).limit(limit).all()
    
    template_str = """
    {% import "themes/" + sysSettings.systemTheme + "/macros/cards.html" as cards with context %}
    {% for channel in channelList %}
        {{ cards.channel_card(channel) }}
    {% endfor %}
    """
    return render_template_string(template_str, channelList=channelList, sysSettings=sysSettings)


@channels_bp.route("/<channelLoc>/")
def channel_view_page(channelLoc):
    channelData = cachedDbCalls.getChannelByLoc(channelLoc)
    if channelData is None:
        if channelLoc.isdigit():
            channelData = cachedDbCalls.getChannel(int(channelLoc))

    if channelData is not None:
        return redirect(url_for("liveview.view_page", loc=channelData.channelLoc))
    else:
        flash("No Such Channel", "error")
        return redirect(url_for("root.main_page"))


@channels_bp.route("/link/<channelLoc>/")
def channel_view_link_page(channelLoc):
    if channelLoc is not None:
        channelQuery = Channel.Channel.query.filter_by(
            channelLoc=str(channelLoc)
        ).first()
        if channelQuery is not None:
            return redirect(url_for(".channel_view_page", channelLoc=channelQuery.channelLoc))
    flash("Invalid Channel Location", "error")
    return redirect(url_for("root.main_page"))


# Allow a direct link to any open stream for a channel
@channels_bp.route("/<loc>/stream")
def channel_stream_link_page(loc):
    # requestedChannel = Channel.Channel.query.filter_by(id=int(loc)).first()
    requestedChannel = cachedDbCalls.getChannelByLoc(loc)
    if requestedChannel is not None:
        openStreamQuery = Stream.Stream.query.filter_by(
            active=True, linkedChannel=requestedChannel.id
        ).first()
        if openStreamQuery is not None:
            return redirect(url_for("liveview.view_page", loc=requestedChannel.channelLoc))
        else:
            flash("No Active Streams for the Channel", "error")
            return redirect(url_for(".channel_view_page", channelLoc=requestedChannel.channelLoc))
    else:
        flash("Unknown Channel", "error")
        return redirect(url_for("root.main_page"))

