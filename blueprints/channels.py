from flask import Blueprint, request, url_for, render_template, redirect, flash
from flask_security import current_user

from classes import Channel
from classes import Stream
from classes import subscriptions

from functions import themes
from functions import cachedDbCalls
from functions import securityFunc

channels_bp = Blueprint("channel", __name__, url_prefix="/channel")


@channels_bp.route("/")
def channels_page():
    sysSettings = cachedDbCalls.getSystemSettings()

    channelList = cachedDbCalls.getAllChannels()

    if sysSettings.showEmptyTables is False:
        channelListArray = []
        for channel in channelList:
            chanVidQuery = cachedDbCalls.getChannelVideos(channel.id)
            if len(chanVidQuery) > 0:
                channelListArray.append(channel)
        channelList = channelListArray
    return render_template(
        themes.checkOverride("channels.html"), channelList=channelList
    )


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

