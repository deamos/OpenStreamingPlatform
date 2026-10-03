from sqlalchemy import and_, exists
from sqlalchemy.sql.expression import func
import datetime
from typing import Union

from classes import settings
from classes import Channel
from classes import RecordedVideo
from classes import Stream
from classes import subscriptions
from classes import Sec
from classes import topics
from classes import comments
from classes import panel
from classes import upvotes
from classes import views
from classes.shared import db
from classes.shared import Dict2Class
from classes.shared import cache

# System Settings Related DB Calls


@cache.memoize(timeout=600)
def getSystemSettings():
    """Get cached system settings from DB and returns if exists

    Returns:
        sysSettings: System Settings
    """
    return settings.settings.query.first()


@cache.memoize(timeout=1200)
def getOAuthProviders() -> list:
    """Get Cached List of oAuth Providers and their settings

    Returns:
        settings.oAuthProvider: List of oAuth Providers
    """
    SystemOAuthProviders = settings.oAuthProvider.query.all()
    return SystemOAuthProviders


@cache.memoize(timeout=300)
def getChannelLiveViewsByDate(channelId: str) -> list:
    """Get Cached List of DB Live Views for a given channel

    Args:
        channelId (str): UUID Channel identifier

    Returns:
        views.views: Live View Count Instances, grouped by Date
    """
    liveViewCountQuery = (
        db.session.query(
            func.date(views.views.date), func.count(views.views.id)
        )
        .filter(views.views.viewType == 0)
        .filter(views.views.itemID == channelId)
        .filter(
            views.views.date
            > (datetime.datetime.utcnow() - datetime.timedelta(days=30))
        )
        .group_by(func.date(views.views.date))
        .all()
    )
    return liveViewCountQuery

@cache.memoize(timeout=600)
def getVideoViewsByDate(videoId: int) -> list:
    """Get Cached DB Video View Count Per Video by Date

    Args:
        videoId (int): Video ID Number

    Returns:
        views.views: Video Count Instances, grouped by Date
    """
    videoViewCountQuery = (
        db.session.query(
            func.date(views.views.date), func.count(views.views.id)
        )
        .filter(views.views.viewType==1)
        .filter(views.views.itemID==videoId)
        .filter(views.views.date > (datetime.datetime.utcnow() - datetime.timedelta(days=30)))
        .group_by(func.date(views.views.date))
        .all()
    )
    return videoViewCountQuery

# Stream Related DB Calls
@cache.memoize(timeout=60)
def searchStreams(term: str) -> list:
    """Search for a DB cached stream with a given term

    Args:
        term (str): Search Term

    Returns:
        list: Stream List
    """
    if term is not None:
        StreamNameQuery = (
            Stream.Stream.query.filter(
                Stream.Stream.active == True,
                Stream.Stream.streamName.like("%" + term + "%"),
            )
            .join(Channel.Channel, Channel.Channel.id == Stream.Stream.linkedChannel)
            .with_entities(
                Stream.Stream.id,
                Stream.Stream.streamName,
                Channel.Channel.channelLoc,
                Stream.Stream.uuid,
                Stream.Stream.linkedChannel,
                Stream.Stream.topic,
                Stream.Stream.currentViewers,
                Stream.Stream.totalViewers,
                Stream.Stream.active,
                Stream.Stream.rtmpServer,
            )
            .all()
        )

        resultsArray = StreamNameQuery
        resultsArray = list(set(resultsArray))
        return resultsArray
    else:
        return []


# Channel Related DB Calls
@cache.memoize(timeout=60)
def getAllChannels() -> list:
    """Get all Cached DB Channels and return

    Returns:
        Channel.Channel: All Channels
    """
    return Channel.Channel.query.with_entities(
        Channel.Channel.id,
        Channel.Channel.owningUser,
        Channel.Channel.channelName,
        Channel.Channel.channelLoc,
        Channel.Channel.topic,
        Channel.Channel.views,
        Channel.Channel.currentViewers,
        Channel.Channel.record,
        Channel.Channel.chatEnabled,
        Channel.Channel.chatBG,
        Channel.Channel.chatTextColor,
        Channel.Channel.chatAnimation,
        Channel.Channel.imageLocation,
        Channel.Channel.offlineImageLocation,
        Channel.Channel.channelBannerLocation,
        Channel.Channel.description,
        Channel.Channel.allowComments,
        Channel.Channel.protected,
        Channel.Channel.channelMuted,
        Channel.Channel.showChatJoinLeaveNotification,
        Channel.Channel.defaultStreamName,
        Channel.Channel.autoPublish,
        Channel.Channel.vanityURL,
        Channel.Channel.private,
        Channel.Channel.streamKey,
        Channel.Channel.xmppToken,
        Channel.Channel.chatFormat,
        Channel.Channel.chatHistory,
        Channel.Channel.allowGuestNickChange,
        Channel.Channel.showHome,
        Channel.Channel.maxVideoRetention,
        Channel.Channel.maxClipRetention,
        Channel.Channel.hubEnabled,
        Channel.Channel.hubNSFW
    ).all()


@cache.memoize(timeout=60)
def getPublicChannels(showEmptyTables: bool = False) -> list:
    """Get all Cached Public Channels and return. If showEmptyTables is False,
    only returns channels that have at least one published, non-pending video.
    """
    query = Channel.Channel.query.with_entities(
        Channel.Channel.id,
        Channel.Channel.owningUser,
        Channel.Channel.channelName,
        Channel.Channel.channelLoc,
        Channel.Channel.views,
        Channel.Channel.imageLocation,
        Channel.Channel.private
    ).filter_by(private=False)
    
    if showEmptyTables is False:
        video_exists = db.session.query(RecordedVideo.RecordedVideo.id).filter(
            RecordedVideo.RecordedVideo.channelID == Channel.Channel.id,
            RecordedVideo.RecordedVideo.pending == False,
            RecordedVideo.RecordedVideo.published == True
        ).exists()
        query = query.filter(video_exists)
        
    query = query.order_by(Channel.Channel.channelName)
    return query.all()


@cache.memoize(timeout=60)
def getChannel(channelID: int) -> Union[list, None]:
    """Returns Cached Data on a given Channel

    Args:
        channelID (int): Channel ID

    Returns:
        Union[list, None]: Channel Data, if exists
    """
    return Channel.Channel.query.with_entities(
        Channel.Channel.id,
        Channel.Channel.owningUser,
        Channel.Channel.channelName,
        Channel.Channel.channelLoc,
        Channel.Channel.topic,
        Channel.Channel.views,
        Channel.Channel.currentViewers,
        Channel.Channel.record,
        Channel.Channel.chatEnabled,
        Channel.Channel.chatBG,
        Channel.Channel.chatTextColor,
        Channel.Channel.chatAnimation,
        Channel.Channel.imageLocation,
        Channel.Channel.offlineImageLocation,
        Channel.Channel.channelBannerLocation,
        Channel.Channel.description,
        Channel.Channel.allowComments,
        Channel.Channel.protected,
        Channel.Channel.channelMuted,
        Channel.Channel.showChatJoinLeaveNotification,
        Channel.Channel.defaultStreamName,
        Channel.Channel.autoPublish,
        Channel.Channel.vanityURL,
        Channel.Channel.private,
        Channel.Channel.streamKey,
        Channel.Channel.xmppToken,
        Channel.Channel.chatFormat,
        Channel.Channel.chatHistory,
        Channel.Channel.allowGuestNickChange,
        Channel.Channel.showHome,
        Channel.Channel.maxVideoRetention,
        Channel.Channel.maxClipRetention,
        Channel.Channel.hubEnabled,
        Channel.Channel.hubNSFW
    ).filter_by(id=channelID).first()


@cache.memoize(timeout=600)
def getChannelByLoc(channelLoc: str) -> Union[list, None]:
    """Get Cached DB Channel based on Channel UUID

    Args:
        channelLoc (str): Channel UUID

    Returns:
        Union[list, None]: Channel if Exists
    """
    return Channel.Channel.query.with_entities(
        Channel.Channel.id,
        Channel.Channel.owningUser,
        Channel.Channel.channelName,
        Channel.Channel.channelLoc,
        Channel.Channel.topic,
        Channel.Channel.views,
        Channel.Channel.currentViewers,
        Channel.Channel.record,
        Channel.Channel.chatEnabled,
        Channel.Channel.chatBG,
        Channel.Channel.chatTextColor,
        Channel.Channel.chatAnimation,
        Channel.Channel.imageLocation,
        Channel.Channel.offlineImageLocation,
        Channel.Channel.channelBannerLocation,
        Channel.Channel.description,
        Channel.Channel.allowComments,
        Channel.Channel.protected,
        Channel.Channel.channelMuted,
        Channel.Channel.showChatJoinLeaveNotification,
        Channel.Channel.defaultStreamName,
        Channel.Channel.autoPublish,
        Channel.Channel.vanityURL,
        Channel.Channel.private,
        Channel.Channel.streamKey,
        Channel.Channel.xmppToken,
        Channel.Channel.chatFormat,
        Channel.Channel.chatHistory,
        Channel.Channel.allowGuestNickChange,
        Channel.Channel.showHome,
        Channel.Channel.maxVideoRetention,
        Channel.Channel.maxClipRetention,
        Channel.Channel.hubEnabled,
        Channel.Channel.hubNSFW
    ).filter_by(channelLoc=channelLoc).first()


@cache.memoize(timeout=600)
def getChannelByStreamKey(StreamKey: str) -> Union[list, None]:
    return Channel.Channel.query.with_entities(
        Channel.Channel.id,
        Channel.Channel.owningUser,
        Channel.Channel.channelName,
        Channel.Channel.channelLoc,
        Channel.Channel.topic,
        Channel.Channel.views,
        Channel.Channel.currentViewers,
        Channel.Channel.record,
        Channel.Channel.chatEnabled,
        Channel.Channel.chatBG,
        Channel.Channel.chatTextColor,
        Channel.Channel.chatAnimation,
        Channel.Channel.imageLocation,
        Channel.Channel.offlineImageLocation,
        Channel.Channel.channelBannerLocation,
        Channel.Channel.description,
        Channel.Channel.allowComments,
        Channel.Channel.protected,
        Channel.Channel.channelMuted,
        Channel.Channel.showChatJoinLeaveNotification,
        Channel.Channel.defaultStreamName,
        Channel.Channel.autoPublish,
        Channel.Channel.vanityURL,
        Channel.Channel.private,
        Channel.Channel.streamKey,
        Channel.Channel.xmppToken,
        Channel.Channel.chatFormat,
        Channel.Channel.chatHistory,
        Channel.Channel.allowGuestNickChange,
        Channel.Channel.showHome,
        Channel.Channel.maxVideoRetention,
        Channel.Channel.maxClipRetention,
        Channel.Channel.hubEnabled,
        Channel.Channel.hubNSFW
    ).filter_by(streamKey=StreamKey).first()


@cache.memoize(timeout=600)
def getChannelsByOwnerId(OwnerId: int) -> list:
    return Channel.Channel.query.with_entities(
        Channel.Channel.id,
        Channel.Channel.owningUser,
        Channel.Channel.channelName,
        Channel.Channel.channelLoc,
        Channel.Channel.topic,
        Channel.Channel.views,
        Channel.Channel.currentViewers,
        Channel.Channel.record,
        Channel.Channel.chatEnabled,
        Channel.Channel.chatBG,
        Channel.Channel.chatTextColor,
        Channel.Channel.chatAnimation,
        Channel.Channel.imageLocation,
        Channel.Channel.offlineImageLocation,
        Channel.Channel.channelBannerLocation,
        Channel.Channel.description,
        Channel.Channel.allowComments,
        Channel.Channel.protected,
        Channel.Channel.channelMuted,
        Channel.Channel.showChatJoinLeaveNotification,
        Channel.Channel.defaultStreamName,
        Channel.Channel.autoPublish,
        Channel.Channel.vanityURL,
        Channel.Channel.private,
        Channel.Channel.streamKey,
        Channel.Channel.xmppToken,
        Channel.Channel.chatFormat,
        Channel.Channel.chatHistory,
        Channel.Channel.allowGuestNickChange,
        Channel.Channel.showHome,
        Channel.Channel.maxVideoRetention,
        Channel.Channel.maxClipRetention,
        Channel.Channel.hubEnabled,
        Channel.Channel.hubNSFW
    ).filter_by(owningUser=OwnerId).all()


@cache.memoize(timeout=30)
def serializeChannelByLocationID(channelLoc: str) -> dict:
    channel: Channel.Channel = getChannelByLoc(channelLoc)
    if channel != None:
        return serializeChannel(channel.id)
    else:
        return {}


@cache.memoize(timeout=30)
def serializeChannel(channelID: int) -> dict:
    channelData = getChannel(channelID)
    if channelData != None:
        return {
            "id": channelData.id,
            "channelEndpointID": channelData.channelLoc,
            "owningUser": channelData.owningUser,
            "owningUsername": getUser(channelData.owningUser).username,
            "owningUserImage": getUserPhotoLocation(channelData.owningUser),
            "channelName": channelData.channelName,
            "description": channelData.description,
            "channelImage": "/images/" + str(channelData.imageLocation),
            "offlineImageLocation": "/images/" + str(channelData.offlineImageLocation),
            "channelBannerLocation": "/images/" + str(channelData.channelBannerLocation),
            "topic": channelData.topic,
            "views": channelData.views,
            "currentViews": channelData.currentViewers,
            "recordingEnabled": channelData.record,
            "chatEnabled": channelData.chatEnabled,
            "stream": [obj.id for obj in getChannelStreamIds(channelData.id)],
            "recordedVideoIDs": [obj.id for obj in getChannelVideos(channelData.id)],
            "upvotes": getChannelUpvotes(channelData.id),
            "protected": channelData.protected,
            "allowGuestNickChange": channelData.allowGuestNickChange,
            "vanityURL": channelData.vanityURL,
            "showHome": channelData.showHome,
            "maxVideoRetention": channelData.maxVideoRetention,
            "maxClipRetention": channelData.maxClipRetention,
            "subscriptions": getChannelSubCount(channelID),
            "hubEnabled": channelData.hubEnabled,
            "hubNSFW": channelData.hubNSFW,
            "tags": [getChannelTagName(obj.id) for obj in getChannelTagIds(channelData.id)],
        }
    else:
        return {}


@cache.memoize(timeout=30)
def serializeChannels(hubCheck: bool = False) -> list:
    if hubCheck is True:
        ChannelQuery = (
            Channel.Channel.query.filter_by(private=False, hubEnabled=True)
            .with_entities(Channel.Channel.id)
            .all()
        )
    else:
        ChannelQuery = (
            Channel.Channel.query.filter_by(private=False)
            .with_entities(Channel.Channel.id)
            .all()
        )
    returnData = []
    for channel in ChannelQuery:
        returnData.append(serializeChannel(channel.id))
    return returnData

@cache.memoize(timeout=30)
def getLiveChannels(hubCheck: bool = False) -> list:
    streamQuery = Stream.Stream.query.filter_by(active=True, complete=False).with_entities(Stream.Stream.id, Stream.Stream.linkedChannel).all()
    liveChannelIds = []
    for stream in streamQuery:
        if stream.linkedChannel not in liveChannelIds:
            liveChannelIds.append(stream.linkedChannel)
    liveChannelReturn = []
    for liveChannelId in liveChannelIds:
        serializedData = serializeChannel(liveChannelId)
        if hubCheck is True:
            if serializedData['hubEnabled'] is True:
                liveChannelReturn.append(serializedData)
        else:
            liveChannelReturn.append(serializeChannel(liveChannelId))
    return liveChannelReturn

@cache.memoize(timeout=60)
def getHubChannels() -> list:
    return serializeChannels(hubCheck=True)


@cache.memoize(timeout=30)
def getChannelSubCount(channelID: int) -> int:
    return subscriptions.channelSubs.query.filter_by(
        channelID=channelID
    ).count()


@cache.memoize(timeout=60)
def getChannelUpvotes(channelID):
    UpvoteQuery = upvotes.channelUpvotes.query.filter_by(channelID=channelID).count()
    return UpvoteQuery


@cache.memoize(timeout=5)
def getChannelStreamIds(channelID: int) -> list:
    return (
        Stream.Stream.query.filter_by(active=True, linkedChannel=channelID)
        .with_entities(Stream.Stream.id)
        .all()
    )


@cache.memoize(timeout=5)
def isChannelLive(channelID: int) -> bool:
    StreamQuery = Stream.Stream.query.filter_by(
        active=True, linkedChannel=channelID
    ).first()
    if StreamQuery is not None:
        return True
    else:
        return False


@cache.memoize(timeout=30)
def getChannelTagIds(channelID: int) -> list:
    return (
        Channel.channel_tags.query.filter_by(channelID=channelID)
        .with_entities(Channel.channel_tags.id)
        .all()
    )

@cache.memoize(timeout=240)
def getChannelTagName(tagId: int):
    return (
        Channel.channel_tags.query.filter_by(id=tagId)
        .with_entities(Channel.channel_tags.name)
        .scalar()
    )


@cache.memoize(timeout=10)
def getChannelVideos(channelID: int) -> list:
    VideoQuery = (
        RecordedVideo.RecordedVideo.query.filter_by(channelID=channelID)
        .with_entities(
            RecordedVideo.RecordedVideo.id,
            RecordedVideo.RecordedVideo.uuid,
            RecordedVideo.RecordedVideo.channelName,
            RecordedVideo.RecordedVideo.gifLocation,
            RecordedVideo.RecordedVideo.thumbnailLocation,
            RecordedVideo.RecordedVideo.videoLocation,
            RecordedVideo.RecordedVideo.topic,
            RecordedVideo.RecordedVideo.videoDate,
            RecordedVideo.RecordedVideo.length,
            RecordedVideo.RecordedVideo.description,
            RecordedVideo.RecordedVideo.allowComments,
            RecordedVideo.RecordedVideo.views,
            RecordedVideo.RecordedVideo.pending,
            RecordedVideo.RecordedVideo.published,
            RecordedVideo.RecordedVideo.channelID,
            RecordedVideo.RecordedVideo.owningUser,
        )
        .all()
    )
    return VideoQuery


@cache.memoize(timeout=1200)
def getChannelLocationFromID(channelID: int) -> Union[str, None]:
    ChannelQuery = (
        Channel.Channel.query.filter_by(id=channelID)
        .with_entities(Channel.Channel.id, Channel.Channel.channelLoc)
        .first()
    )
    if ChannelQuery is not None:
        return ChannelQuery.channelLoc
    else:
        return None


@cache.memoize(timeout=1200)
def getChannelIDFromLocation(channelLocation: str) -> Union[int, None]:
    ChannelQuery = (
        Channel.Channel.query.filter_by(channelLoc=channelLocation)
        .with_entities(Channel.Channel.id, Channel.Channel.channelLoc)
        .first()
    )
    if ChannelQuery is not None:
        return ChannelQuery.id
    else:
        return None


@cache.memoize(timeout=120)
def searchChannels(term: str) -> list:
    if term is not None:
        search_term = "%" + term + "%"
        results = (
            Channel.Channel.query
            .join(Channel.channel_tags, isouter=True)
            .filter(
                (Channel.Channel.channelName.like(search_term)) |
                (Channel.Channel.description.like(search_term)) |
                (Channel.channel_tags.name.like(search_term))
            )
            .with_entities(
                Channel.Channel.id,
                Channel.Channel.channelName,
                Channel.Channel.channelLoc,
                Channel.Channel.private,
                Channel.Channel.imageLocation,
                Channel.Channel.owningUser,
                Channel.Channel.topic,
                Channel.Channel.views,
                Channel.Channel.currentViewers,
                Channel.Channel.record,
                Channel.Channel.chatEnabled,
                Channel.Channel.chatBG,
                Channel.Channel.chatTextColor,
                Channel.Channel.chatAnimation,
                Channel.Channel.offlineImageLocation,
                Channel.Channel.channelBannerLocation,
                Channel.Channel.description,
                Channel.Channel.allowComments,
                Channel.Channel.protected,
                Channel.Channel.channelMuted,
                Channel.Channel.showChatJoinLeaveNotification,
                Channel.Channel.defaultStreamName,
                Channel.Channel.autoPublish,
                Channel.Channel.vanityURL,
            )
            .distinct()
            .all()
        )
        return results
    else:
        return []


def invalidateChannelCache(channelId: int) -> bool:
    channelQuery = getChannel(channelId)
    if channelQuery is not None:
        lastCachedKey = channelQuery.streamKey
        channelLoc = getChannelLocationFromID(channelId)

        cache.delete_memoized(getChannel, channelId)
        cache.delete_memoized(getChannelByLoc, channelLoc)
        cache.delete_memoized(getChannelByStreamKey, lastCachedKey)

        return True
    return False

def invalidateGCMCache(user_uuid: str) -> bool:
    if Sec.User.query.filter_by(
        uuid=user_uuid
    ).with_entities(Sec.User.id).first() is None:
        return False
    
    cache.delete_memoized(IsUserGCMByUUID, user_uuid)

    return True

def invalidateVideoCache(videoId: int) -> bool:
    cachedVideo = getVideo(videoId)
    if cachedVideo is not None:
        cache.delete_memoized(getVideo, videoId)
        cache.delete_memoized(getAllVideoByOwnerId, cachedVideo.owningUser)
        cache.delete_memoized(getChannelVideos, cachedVideo.channelID)

        return True
    return False


@cache.memoize(timeout=5)
def getChanneActiveStreams(channelID: int) -> list:
    return (
        Stream.Stream.query.filter_by(
            linkedChannel=channelID, active=True, complete=False
        )
        .with_entities(
            Stream.Stream.id,
            Stream.Stream.topic,
            Stream.Stream.streamName,
            Stream.Stream.startTimestamp,
            Stream.Stream.uuid,
            Stream.Stream.currentViewers,
            Stream.Stream.totalViewers,
        )
        .all()
    )


@cache.memoize(timeout=10)
def getAllStreams() -> list:
    return (
        Stream.Stream.query.filter_by(active=True, complete=False)
        .join(Channel.Channel, and_(Channel.Channel.id == Stream.Stream.linkedChannel, Channel.Channel.private == False, Channel.Channel.protected == False))
        .with_entities(
            Stream.Stream.id,
            Stream.Stream.linkedChannel,
            Stream.Stream.topic,
            Stream.Stream.streamName,
            Stream.Stream.startTimestamp,
            Stream.Stream.uuid,
            Stream.Stream.currentViewers,
            Stream.Stream.totalViewers,
            Channel.Channel.channelLoc,
            Channel.Channel.owningUser,
        )
        .all()
    )


# Recorded Video Related DB Calls
@cache.memoize(timeout=60)
def getAllVideo_View(channelID: int) -> list:
    return (
        RecordedVideo.RecordedVideo.query.filter_by(
            channelID=channelID, pending=False, published=True
        )
        .with_entities(
            RecordedVideo.RecordedVideo.id,
            RecordedVideo.RecordedVideo.uuid,
            RecordedVideo.RecordedVideo.videoDate,
            RecordedVideo.RecordedVideo.owningUser,
            RecordedVideo.RecordedVideo.channelName,
            RecordedVideo.RecordedVideo.channelID,
            RecordedVideo.RecordedVideo.description,
            RecordedVideo.RecordedVideo.topic,
            RecordedVideo.RecordedVideo.views,
            RecordedVideo.RecordedVideo.length,
            RecordedVideo.RecordedVideo.videoLocation,
            RecordedVideo.RecordedVideo.thumbnailLocation,
            RecordedVideo.RecordedVideo.gifLocation,
            RecordedVideo.RecordedVideo.pending,
            RecordedVideo.RecordedVideo.allowComments,
            RecordedVideo.RecordedVideo.published,
            RecordedVideo.RecordedVideo.originalStreamID,
        )
        .all()
    )


@cache.memoize(timeout=60)
def getVideo(videoID) -> list:
    query = RecordedVideo.RecordedVideo.query
    if isinstance(videoID, int) or (isinstance(videoID, str) and videoID.isdigit()):
        query = query.filter_by(id=int(videoID))
    else:
        query = query.filter_by(uuid=str(videoID))
    return (
        query.with_entities(
            RecordedVideo.RecordedVideo.id,
            RecordedVideo.RecordedVideo.uuid,
            RecordedVideo.RecordedVideo.videoDate,
            RecordedVideo.RecordedVideo.owningUser,
            RecordedVideo.RecordedVideo.channelName,
            RecordedVideo.RecordedVideo.channelID,
            RecordedVideo.RecordedVideo.description,
            RecordedVideo.RecordedVideo.topic,
            RecordedVideo.RecordedVideo.views,
            RecordedVideo.RecordedVideo.length,
            RecordedVideo.RecordedVideo.videoLocation,
            RecordedVideo.RecordedVideo.thumbnailLocation,
            RecordedVideo.RecordedVideo.gifLocation,
            RecordedVideo.RecordedVideo.pending,
            RecordedVideo.RecordedVideo.allowComments,
            RecordedVideo.RecordedVideo.published,
            RecordedVideo.RecordedVideo.originalStreamID,
        )
        .first()
    )


@cache.memoize(timeout=60)
def getAllVideoByOwnerId(ownerId: int) -> list:
    return (
        RecordedVideo.RecordedVideo.query.filter_by(
            owningUser=ownerId, pending=False, published=True
        )
        .with_entities(
            RecordedVideo.RecordedVideo.id,
            RecordedVideo.RecordedVideo.uuid,
            RecordedVideo.RecordedVideo.videoDate,
            RecordedVideo.RecordedVideo.owningUser,
            RecordedVideo.RecordedVideo.channelName,
            RecordedVideo.RecordedVideo.channelID,
            RecordedVideo.RecordedVideo.description,
            RecordedVideo.RecordedVideo.topic,
            RecordedVideo.RecordedVideo.views,
            RecordedVideo.RecordedVideo.length,
            RecordedVideo.RecordedVideo.videoLocation,
            RecordedVideo.RecordedVideo.thumbnailLocation,
            RecordedVideo.RecordedVideo.gifLocation,
            RecordedVideo.RecordedVideo.pending,
            RecordedVideo.RecordedVideo.allowComments,
            RecordedVideo.RecordedVideo.published,
            RecordedVideo.RecordedVideo.originalStreamID,
        )
        .all()
    )


@cache.memoize(timeout=60)
def getAllVideo() -> list:
    return (
        RecordedVideo.RecordedVideo.query.filter_by(pending=False, published=True)
        .join(
            Channel.Channel,
            and_(
                Channel.Channel.id == RecordedVideo.RecordedVideo.channelID,
                Channel.Channel.protected == False,
                Channel.Channel.private == False
            ),
        )
        .with_entities(
            RecordedVideo.RecordedVideo.id,
            RecordedVideo.RecordedVideo.uuid,
            RecordedVideo.RecordedVideo.videoDate,
            RecordedVideo.RecordedVideo.owningUser,
            RecordedVideo.RecordedVideo.channelName,
            RecordedVideo.RecordedVideo.channelID,
            RecordedVideo.RecordedVideo.description,
            RecordedVideo.RecordedVideo.topic,
            RecordedVideo.RecordedVideo.views,
            RecordedVideo.RecordedVideo.length,
            RecordedVideo.RecordedVideo.videoLocation,
            RecordedVideo.RecordedVideo.thumbnailLocation,
            RecordedVideo.RecordedVideo.gifLocation,
            RecordedVideo.RecordedVideo.pending,
            RecordedVideo.RecordedVideo.allowComments,
            RecordedVideo.RecordedVideo.published,
            RecordedVideo.RecordedVideo.originalStreamID,
        )
        .all()
    )

# Recorded Video Related DB Calls
@cache.memoize(timeout=60)
def getTopicsVideo_View(TopicID: int) -> list:
    return (
        RecordedVideo.RecordedVideo.query.filter_by(
            topic=TopicID, pending=False, published=True
        )
        .with_entities(
            RecordedVideo.RecordedVideo.id,
            RecordedVideo.RecordedVideo.uuid,
            RecordedVideo.RecordedVideo.videoDate,
            RecordedVideo.RecordedVideo.owningUser,
            RecordedVideo.RecordedVideo.channelName,
            RecordedVideo.RecordedVideo.channelID,
            RecordedVideo.RecordedVideo.description,
            RecordedVideo.RecordedVideo.topic,
            RecordedVideo.RecordedVideo.views,
            RecordedVideo.RecordedVideo.length,
            RecordedVideo.RecordedVideo.videoLocation,
            RecordedVideo.RecordedVideo.thumbnailLocation,
            RecordedVideo.RecordedVideo.gifLocation,
            RecordedVideo.RecordedVideo.pending,
            RecordedVideo.RecordedVideo.allowComments,
            RecordedVideo.RecordedVideo.published,
            RecordedVideo.RecordedVideo.originalStreamID,
        )
        .all()
    )


cache.memoize(timeout=60)
def getVideoDict(videoID: int) -> dict:
    videoReturn = getVideo(videoID)
    if videoReturn != None:
        return {
                "id": videoReturn.id,
                "uuid": videoReturn.uuid,
                "channelID": videoReturn.channelID,
                "owningUser": videoReturn.owningUser,
                "videoDate": str(videoReturn.videoDate),
                "videoName": videoReturn.channelName,
                "description": videoReturn.description,
                "topic": videoReturn.topic,
                "views": videoReturn.views,
                "length": videoReturn.length,
                "upvotes": getVideoUpvotes(videoReturn.id),
                "videoLocation": "/videos/" + videoReturn.videoLocation,
                "thumbnailLocation": "/videos/" + videoReturn.thumbnailLocation,
                "gifLocation": "/videos/" + videoReturn.gifLocation,
                "ClipIDs": [obj.id for obj in getClipsForVideo(videoReturn.id)],
                "tags": [obj.id for obj in getVideoTags(videoReturn.id)],
        }
    else:
        return {}

@cache.memoize(timeout=30)
def getVideoUpvotes(videoID: int) -> int:
    return upvotes.videoUpvotes.query.filter_by(videoID=videoID).count()

@cache.memoize(timeout=30)
def getVideoTags(videoID: int) -> list:
    return RecordedVideo.video_tags.query.filter_by(videoID=videoID).with_entities(RecordedVideo.video_tags.id, RecordedVideo.video_tags.name).all()

@cache.memoize(timeout=30)
def getClipTags(clipID: int) -> list:
    return RecordedVideo.clip_tags.query.filter_by(clipID=clipID).with_entities(RecordedVideo.clip_tags.id, RecordedVideo.clip_tags.name).all()


@cache.memoize(timeout=60)
def searchTags(term: str) -> list:
    """
    Returns up to 25 distinct tag names matching the partial term across
    video_tags, channel_tags, and clip_tags tables (case-insensitive LIKE).
    """
    if term is None or len(term) < 3:
        return []
    search_term = "%" + term + "%"
    video_q = (
        db.session.query(RecordedVideo.video_tags.name)
        .filter(RecordedVideo.video_tags.name.like(search_term))
    )
    channel_q = (
        db.session.query(Channel.channel_tags.name)
        .filter(Channel.channel_tags.name.like(search_term))
    )
    clip_q = (
        db.session.query(RecordedVideo.clip_tags.name)
        .filter(RecordedVideo.clip_tags.name.like(search_term))
    )
    combined = video_q.union(channel_q).union(clip_q).limit(25).all()
    return [row[0] for row in combined]


@cache.memoize(timeout=120)
def getAllTagsWithCounts() -> list:
    """
    Returns a list of (name, total_count) tuples across video_tags, channel_tags,
    and clip_tags, sorted by count descending. Used for the tag cloud page.
    """
    from sqlalchemy import func, union_all, literal_column

    video_q = db.session.query(
        RecordedVideo.video_tags.name.label("name")
    ).filter(RecordedVideo.video_tags.name != None, RecordedVideo.video_tags.name != "")
    channel_q = db.session.query(
        Channel.channel_tags.name.label("name")
    ).filter(Channel.channel_tags.name != None, Channel.channel_tags.name != "")
    clip_q = db.session.query(
        RecordedVideo.clip_tags.name.label("name")
    ).filter(RecordedVideo.clip_tags.name != None, RecordedVideo.clip_tags.name != "")

    union_sq = union_all(video_q, channel_q, clip_q).alias("all_tags")
    results = (
        db.session.query(
            union_sq.c.name,
            func.count(union_sq.c.name).label("cnt"),
        )
        .group_by(union_sq.c.name)
        .order_by(func.count(union_sq.c.name).desc())
        .all()
    )
    return results  # list of Row(name, cnt)


@cache.memoize(timeout=60)
def getContentByTagName(tagName: str) -> dict:
    """
    Returns channels, videos, and clips that carry the given tag name.
    """
    channels = (
        Channel.Channel.query
        .join(Channel.channel_tags, Channel.channel_tags.channelID == Channel.Channel.id)
        .filter(Channel.channel_tags.name == tagName, Channel.Channel.private == False)
        .with_entities(
            Channel.Channel.id,
            Channel.Channel.channelName,
            Channel.Channel.channelLoc,
            Channel.Channel.imageLocation,
            Channel.Channel.description,
            Channel.Channel.owningUser,
            Channel.Channel.topic,
            Channel.Channel.views,
            Channel.Channel.currentViewers,
            Channel.Channel.protected,
        )
        .distinct()
        .all()
    )

    videos = (
        RecordedVideo.RecordedVideo.query
        .join(RecordedVideo.video_tags, RecordedVideo.video_tags.videoID == RecordedVideo.RecordedVideo.id)
        .filter(
            RecordedVideo.video_tags.name == tagName,
            RecordedVideo.RecordedVideo.published == True,
            RecordedVideo.RecordedVideo.pending == False,
        )
        .with_entities(
            RecordedVideo.RecordedVideo.id,
            RecordedVideo.RecordedVideo.uuid,
            RecordedVideo.RecordedVideo.channelName,
            RecordedVideo.RecordedVideo.channelID,
            RecordedVideo.RecordedVideo.videoDate,
            RecordedVideo.RecordedVideo.videoLocation,
            RecordedVideo.RecordedVideo.thumbnailLocation,
            RecordedVideo.RecordedVideo.gifLocation,
            RecordedVideo.RecordedVideo.description,
            RecordedVideo.RecordedVideo.topic,
            RecordedVideo.RecordedVideo.views,
            RecordedVideo.RecordedVideo.length,
            RecordedVideo.RecordedVideo.owningUser,
            RecordedVideo.RecordedVideo.published,
            RecordedVideo.RecordedVideo.pending,
            RecordedVideo.RecordedVideo.allowComments,
            RecordedVideo.RecordedVideo.originalStreamID,
        )
        .order_by(RecordedVideo.RecordedVideo.videoDate.desc())
        .distinct()
        .all()
    )

    clips = (
        RecordedVideo.Clips.query
        .join(RecordedVideo.clip_tags, RecordedVideo.clip_tags.clipID == RecordedVideo.Clips.id)
        .filter(
            RecordedVideo.clip_tags.name == tagName,
            RecordedVideo.Clips.published == True,
        )
        .join(Channel.Channel, Channel.Channel.id == RecordedVideo.Clips.channelID)
        .filter(Channel.Channel.protected == False, Channel.Channel.private == False)
        .with_entities(
            RecordedVideo.Clips.id,
            RecordedVideo.Clips.uuid,
            RecordedVideo.Clips.clipName,
            RecordedVideo.Clips.channelID,
            RecordedVideo.Clips.owningUser,
            RecordedVideo.Clips.views,
            RecordedVideo.Clips.length,
            RecordedVideo.Clips.videoLocation,
            RecordedVideo.Clips.thumbnailLocation,
            RecordedVideo.Clips.gifLocation,
            RecordedVideo.Clips.description,
            RecordedVideo.Clips.topic,
            RecordedVideo.Clips.parentVideo,
            RecordedVideo.Clips.published,
            Channel.Channel.protected,
            Channel.Channel.channelName,
        )
        .order_by(RecordedVideo.Clips.views.desc())
        .distinct()
        .all()
    )

    return {"channels": channels, "videos": videos, "clips": clips}



@cache.memoize(timeout=60)
def getVideoCommentCount(videoID: int) -> int:
    videoCommentsQuery = comments.videoComments.query.filter_by(videoID=videoID).count()
    return videoCommentsQuery


@cache.memoize(timeout=60)
def getClipCommentCount(clipID: int) -> int:
    clipCommentsQuery = comments.videoComments.query.filter_by(clipID=clipID).count()
    return clipCommentsQuery


@cache.memoize(timeout=120)
def searchVideos(term: str) -> list:
    if term is not None:
        search_term = "%" + term + "%"
        results = (
            RecordedVideo.RecordedVideo.query
            .join(RecordedVideo.video_tags, isouter=True)
            .filter(
                RecordedVideo.RecordedVideo.published == True,
                (RecordedVideo.RecordedVideo.channelName.like(search_term)) |
                (RecordedVideo.RecordedVideo.description.like(search_term)) |
                (RecordedVideo.video_tags.name.like(search_term))
            )
            .with_entities(
                RecordedVideo.RecordedVideo.id,
                RecordedVideo.RecordedVideo.channelName,
                RecordedVideo.RecordedVideo.uuid,
                RecordedVideo.RecordedVideo.thumbnailLocation,
                RecordedVideo.RecordedVideo.owningUser,
                RecordedVideo.RecordedVideo.channelID,
                RecordedVideo.RecordedVideo.description,
                RecordedVideo.RecordedVideo.topic,
                RecordedVideo.RecordedVideo.views,
                RecordedVideo.RecordedVideo.length,
                RecordedVideo.RecordedVideo.videoLocation,
                RecordedVideo.RecordedVideo.gifLocation,
                RecordedVideo.RecordedVideo.pending,
                RecordedVideo.RecordedVideo.videoDate,
                RecordedVideo.RecordedVideo.allowComments,
                RecordedVideo.RecordedVideo.published,
                RecordedVideo.RecordedVideo.originalStreamID,
            )
            .distinct()
            .all()
        )
        return results
    else:
        return []


# Clip Related DB Calls
@cache.memoize(timeout=30)
def getClipChannelID(clipID) -> Union[int, None]:
    if isinstance(clipID, int) or (isinstance(clipID, str) and clipID.isdigit()):
        ClipQuery = RecordedVideo.Clips.query.filter_by(id=int(clipID)).first()
    else:
        ClipQuery = RecordedVideo.Clips.query.filter_by(uuid=str(clipID)).first()
    if ClipQuery is None:
        return None
    return ClipQuery.channelID

@cache.memoize(timeout=30)
def getClipsForVideo(videoID: int) -> list:
    return (
        RecordedVideo.Clips.query.filter_by(parentVideo=videoID)
        .with_entities(
            RecordedVideo.Clips.id,
            RecordedVideo.Clips.uuid,
            RecordedVideo.Clips.parentVideo,
            RecordedVideo.Clips.startTime,
            RecordedVideo.Clips.endTime,
            RecordedVideo.Clips.length,
            RecordedVideo.Clips.views,
            RecordedVideo.Clips.clipName,
            RecordedVideo.Clips.videoLocation,
            RecordedVideo.Clips.description,
            RecordedVideo.Clips.thumbnailLocation,
            RecordedVideo.Clips.gifLocation,
            RecordedVideo.Clips.published
        ).all()
    )

@cache.memoize(timeout=60)
def getAllClipsForChannel_View(channelID: int) -> list:
    return RecordedVideo.Clips.query.filter_by(
        channelID=channelID, published=True
    ).all()


@cache.memoize(timeout=60)
def getAllClipsForUser(userId: int) -> list:
    return RecordedVideo.Clips.query.filter(
        RecordedVideo.Clips.published == True,
        RecordedVideo.Clips.owningUser == userId,
    ).join(
        Channel.Channel, Channel.Channel.id == RecordedVideo.Clips.channelID
    ).join(
        Sec.User, Sec.User.id == RecordedVideo.Clips.owningUser
    ).with_entities(
        RecordedVideo.Clips.id,
        RecordedVideo.Clips.clipName,
        RecordedVideo.Clips.uuid,
        RecordedVideo.Clips.thumbnailLocation,
        RecordedVideo.Clips.owningUser,
        RecordedVideo.Clips.views,
        RecordedVideo.Clips.length,
        Channel.Channel.protected,
        RecordedVideo.Clips.channelID,
        Channel.Channel.channelName,
        RecordedVideo.Clips.topic,
        Sec.User.pictureLocation,
        Sec.User.bannerLocation,
        RecordedVideo.Clips.parentVideo,
        RecordedVideo.Clips.description,
        RecordedVideo.Clips.published,
    ).all()


@cache.memoize(timeout=60)
def getAllClips() -> list:
    """Returns all published clips from public, non-protected channels."""
    return (
        RecordedVideo.Clips.query.filter_by(published=True)
        .join(
            Channel.Channel,
            and_(
                Channel.Channel.id == RecordedVideo.Clips.channelID,
                Channel.Channel.protected == False,
                Channel.Channel.private == False,
            ),
        )
        .join(Sec.User, Sec.User.id == RecordedVideo.Clips.owningUser)
        .with_entities(
            RecordedVideo.Clips.id,
            RecordedVideo.Clips.clipName,
            RecordedVideo.Clips.uuid,
            RecordedVideo.Clips.thumbnailLocation,
            RecordedVideo.Clips.owningUser,
            RecordedVideo.Clips.views,
            RecordedVideo.Clips.length,
            Channel.Channel.protected,
            RecordedVideo.Clips.channelID,
            Channel.Channel.channelName,
            RecordedVideo.Clips.topic,
            Sec.User.pictureLocation,
            Sec.User.bannerLocation,
            RecordedVideo.Clips.parentVideo,
            RecordedVideo.Clips.description,
            RecordedVideo.Clips.published,
        )
        .all()
    )

@cache.memoize(timeout=60)
def getClip(clipId: int) -> Union[dict, None]:
    return (
        RecordedVideo.Clips.query.filter_by(id=clipId, published=True)
        .with_entities(
            RecordedVideo.Clips.id,
            RecordedVideo.Clips.uuid,
            RecordedVideo.Clips.parentVideo,
            RecordedVideo.Clips.startTime,
            RecordedVideo.Clips.endTime,
            RecordedVideo.Clips.length,
            RecordedVideo.Clips.views,
            RecordedVideo.Clips.clipName,
            RecordedVideo.Clips.videoLocation,
            RecordedVideo.Clips.description,
            RecordedVideo.Clips.thumbnailLocation,
            RecordedVideo.Clips.gifLocation,
            RecordedVideo.Clips.published,
            RecordedVideo.Clips.owningUser,
            RecordedVideo.Clips.channelID
        )
        .first()    
    )

@cache.memoize(timeout=120)
def searchClips(term: str) -> list:
    if term is None:
        return []

    containsTermLikeString = "%" + term + "%"
    
    return RecordedVideo.Clips.query.filter(
        (RecordedVideo.Clips.clipName.like(containsTermLikeString) | RecordedVideo.Clips.description.like(containsTermLikeString)),
        RecordedVideo.Clips.published == True,
    ).join(
        Channel.Channel,
        Channel.Channel.id == RecordedVideo.Clips.channelID,
    ).join(
        Sec.User, Sec.User.id == RecordedVideo.Clips.owningUser
    ).with_entities(
        RecordedVideo.Clips.id,
        RecordedVideo.Clips.clipName,
        RecordedVideo.Clips.uuid,
        RecordedVideo.Clips.thumbnailLocation,
        RecordedVideo.Clips.owningUser,
        RecordedVideo.Clips.views,
        RecordedVideo.Clips.length,
        Channel.Channel.protected,
        RecordedVideo.Clips.channelID,
        Channel.Channel.channelName,
        RecordedVideo.Clips.topic,
        Sec.User.pictureLocation,
        Sec.User.bannerLocation,
        RecordedVideo.Clips.parentVideo,
    ).all()


# Topic Related DB Calls
@cache.memoize(timeout=120)
def getAllTopics() -> list:
    topicQuery = topics.topics.query.all()
    return topicQuery


@cache.memoize(timeout=120)
def searchTopics(term: str) -> list:
    if term is not None:
        topicNameQuery = (
            topics.topics.query.filter(topics.topics.name.like("%" + term + "%"))
            .with_entities(topics.topics.id, topics.topics.name)
            .all()
        )
        resultsArray = topicNameQuery
        resultsArray = list(set(resultsArray))
        return resultsArray
    else:
        return []


# User Related DB Calls
@cache.memoize(timeout=300)
def getUserPhotoLocation(userID: int) -> str:
    UserQuery = (
        Sec.User.query.filter_by(id=userID)
        .with_entities(Sec.User.id, Sec.User.pictureLocation)
        .first()
    )
    if UserQuery is not None:
        if UserQuery.pictureLocation is None or UserQuery.pictureLocation == "":
            return "/static/img/user2.png"
        return UserQuery.pictureLocation
    else:
        return "/static/img/user2.png"

@cache.memoize(timeout=300)
def getUserBannerLocation(userID: int) -> str:
    UserQuery = (
        Sec.User.query.filter_by(id=userID)
        .with_entities(Sec.User.id, Sec.User.bannerLocation)
        .first()
    )
    if UserQuery is not None:
        if UserQuery.bannerLocation is None or UserQuery.bannerLocation == "":
            return "/static/img/user-banner-placeholder.jpg"
        return UserQuery.bannerLocation
    else:
        return "/static/img/user-banner-placeholder.jpg"

@cache.memoize(timeout=30)
def getUser(userID: int):
    returnData = {}
    UserQuery = Sec.User.query.filter_by(id=userID).with_entities(Sec.User.id, Sec.User.uuid, Sec.User.username, Sec.User.biography, Sec.User.pictureLocation, Sec.User.bannerLocation).first()
    if UserQuery is not None:
        OwnedChannels = getChannelsByOwnerId(UserQuery.id)
        returnData = {
            "id": str(UserQuery.id),
            "uuid": UserQuery.uuid,
            "username": UserQuery.username,
            "biography": UserQuery.biography,
            "pictureLocation": "/images/" + str(UserQuery.pictureLocation),
            "bannerLocation": "/images/" + str(UserQuery.bannerLocation),
            "channels": OwnedChannels,
            "page": "/profile/" + str(UserQuery.username) + "/"
        }
        return Dict2Class(returnData)
    else:
        return Dict2Class({})

@cache.memoize(timeout=30)
def getUserByUsernameDict(username: str) -> dict:
    returnData = {}
    UserQuery = Sec.User.query.filter_by(username=username).with_entities(Sec.User.id, Sec.User.uuid, Sec.User.username, Sec.User.biography, Sec.User.pictureLocation, Sec.User.bannerLocation).first()
    if UserQuery is not None:
        OwnedChannels = getChannelsByOwnerId(UserQuery.id)
        channelsReturn = []
        for channel in OwnedChannels:
            channelsReturn.append(channel.channelLoc)
        returnData = {
            "id": str(UserQuery.id),
            "uuid": UserQuery.uuid,
            "username": UserQuery.username,
            "biography": UserQuery.biography,
            "pictureLocation": "/images/" + str(UserQuery.pictureLocation),
            "bannerLocation": "/images/" + str(UserQuery.bannerLocation),
            "channels": channelsReturn,
            "page": "/profile/" + str(UserQuery.username) + "/"
        }
    return returnData

@cache.memoize(timeout=600)
def IsUserGCMByUUID(user_uuid: str) -> bool:
    return Sec.Role.query.filter_by(
        name="GlobalChatMod"
    ).one().users.filter_by(
        uuid=user_uuid
    ).with_entities(Sec.User.id).first() is not None

@cache.memoize(timeout=60)
def getUsers() -> list:
    return Sec.User.query.filter_by(active=True).with_entities(Sec.User.id, Sec.User.username, Sec.User.uuid).all()

@cache.memoize(timeout=120)
def searchUsers(term: str) -> list:
    if term is not None:
        userNameQuery = (
            Sec.User.query.filter(
                Sec.User.username.like("%" + term + "%"), Sec.User.active == True
            )
            .with_entities(
                Sec.User.id, Sec.User.username, Sec.User.uuid, Sec.User.pictureLocation, Sec.User.bannerLocation
            )
            .all()
        )
        userDescriptionQuery = (
            Sec.User.query.filter(
                Sec.User.biography.like("%" + term + "%"), Sec.User.active == True
            )
            .with_entities(
                Sec.User.id, Sec.User.username, Sec.User.uuid, Sec.User.pictureLocation, Sec.User.bannerLocation
            )
            .all()
        )
        resultsArray = userNameQuery + userDescriptionQuery
        resultsArray = list(set(resultsArray))
        return resultsArray
    else:
        return []

@cache.memoize(timeout=600)
def checkUserHasRoleByName(user_id: int, role_name: str) -> bool:
    """Checks if a user has a specific role by name using an efficient cached query."""

    has_role_query = db.session.query(exists().where(
        (Sec.roles_users.c.user_id == user_id) &
        (Sec.roles_users.c.role_id == Sec.Role.id) &
        (Sec.Role.name == role_name)
    ))

    return has_role_query.scalar()

@cache.memoize(timeout=30)
def getGlobalPanel(panelId: int):
    return panel.globalPanel.query.filter_by(id=panelId).first()


@cache.memoize(timeout=30)
def getUserPanel(panelId: int):
    return panel.userPanel.query.filter_by(id=panelId).first()


@cache.memoize(timeout=30)
def getChannelPanel(panelId: int):
    return panel.channelPanel.query.filter_by(id=panelId).first()


@cache.memoize(timeout=1200)
def getStaticPages() -> list:
    return settings.static_page.query.all()


@cache.memoize(timeout=1200)
def getStaticPage(pageName: str) -> list:
    return settings.static_page.query.filter_by(name=pageName).first()
