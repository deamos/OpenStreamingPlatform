import sys
from os import path, remove

sys.path.append(path.dirname(path.dirname(path.abspath(__file__))))

from flask import Blueprint, request, url_for, render_template, redirect, flash, render_template_string
from sqlalchemy import or_

from classes.shared import db
from classes import settings
from classes import Channel
from classes import RecordedVideo
from classes import Stream
from classes import Sec

from functions import themes
from functions import cachedDbCalls

streamers_bp = Blueprint("streamers", __name__, url_prefix="/streamer")


@streamers_bp.route("/")
def streamers_page():
    sysSettings = cachedDbCalls.getSystemSettings()

    if sysSettings.showEmptyTables:
        query = Sec.User.query.join(
            Channel.Channel,
            Sec.User.id == Channel.Channel.owningUser
        ).distinct()
    else:
        stream_owner_subquery = db.session.query(Channel.Channel.owningUser).join(
            Stream.Stream, Channel.Channel.id == Stream.Stream.linkedChannel
        ).filter(Stream.Stream.active == True).subquery()

        video_owner_subquery = db.session.query(RecordedVideo.RecordedVideo.owningUser).filter(
            RecordedVideo.RecordedVideo.pending == False,
            RecordedVideo.RecordedVideo.published == True
        ).subquery()

        query = Sec.User.query.filter(
            or_(
                Sec.User.id.in_(stream_owner_subquery),
                Sec.User.id.in_(video_owner_subquery)
            )
        )

    query = query.order_by(Sec.User.username)
    streamerList = query.limit(15).all()

    return render_template(
        themes.checkOverride("streamers.html"), streamerList=streamerList
    )


@streamers_bp.route("/load")
def streamers_load_more():
    page = request.args.get("page", 2, type=int)
    limit = 15
    offset = (page - 1) * limit
    sysSettings = cachedDbCalls.getSystemSettings()

    if sysSettings.showEmptyTables:
        query = Sec.User.query.join(
            Channel.Channel,
            Sec.User.id == Channel.Channel.owningUser
        ).distinct()
    else:
        stream_owner_subquery = db.session.query(Channel.Channel.owningUser).join(
            Stream.Stream, Channel.Channel.id == Stream.Stream.linkedChannel
        ).filter(Stream.Stream.active == True).subquery()

        video_owner_subquery = db.session.query(RecordedVideo.RecordedVideo.owningUser).filter(
            RecordedVideo.RecordedVideo.pending == False,
            RecordedVideo.RecordedVideo.published == True
        ).subquery()

        query = Sec.User.query.filter(
            or_(
                Sec.User.id.in_(stream_owner_subquery),
                Sec.User.id.in_(video_owner_subquery)
            )
        )

    query = query.order_by(Sec.User.username)
    streamerList = query.offset(offset).limit(limit).all()

    template_str = """
    {% import "themes/" + sysSettings.systemTheme + "/macros/cards.html" as cards with context %}
    {% for streamer in streamerList %}
        {{ cards.streamer_card(streamer) }}
    {% endfor %}
    """
    return render_template_string(template_str, streamerList=streamerList, sysSettings=sysSettings)


@streamers_bp.route("/<userUUID>/")
def streamers_view_page(userUUID):
    if userUUID.isdigit():
        streamerQuery = Sec.User.query.filter_by(id=int(userUUID)).first()
    else:
        streamerQuery = Sec.User.query.filter_by(uuid=str(userUUID)).first()

    if streamerQuery is not None:
        userID = streamerQuery.id
        if streamerQuery.has_role("Streamer"):
            userChannels = cachedDbCalls.getChannelsByOwnerId(userID)
            channelIds = []
            for channel in userChannels:
                channelIds.append(channel.id)

            streams = (
                Stream.Stream.query.filter(
                    Stream.Stream.active == True,
                    Stream.Stream.linkedChannel.in_(channelIds),
                )
                .with_entities(
                    Stream.Stream.id,
                    Stream.Stream.linkedChannel,
                    Stream.Stream.currentViewers,
                    Stream.Stream.topic,
                    Stream.Stream.streamName,
                    Stream.Stream.totalViewers,
                    Stream.Stream.startTimestamp,
                    Stream.Stream.uuid,
                    Stream.Stream.active,
                )
                .all()
            )

            recordedVideoQuery = cachedDbCalls.getAllVideoByOwnerId(userID)

            # Sort Video to Show Newest First
            recordedVideoQuery.sort(key=lambda x: x.videoDate, reverse=True)

            clipsList = cachedDbCalls.getAllClipsForUser(userID)

            clipsList.sort(key=lambda x: x.views, reverse=True)

            return render_template(
                themes.checkOverride("videoListView.html"),
                openStreams=streams,
                recordedVids=recordedVideoQuery,
                userChannels=userChannels,
                clipsList=clipsList,
                title=streamerQuery.username,
                streamerData=streamerQuery,
            )
    flash("Invalid Streamer", "error")
    return redirect(url_for("root.main_page"))

