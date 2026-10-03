// Socket.IO Connection
var conn_options = {'sync disconnect on unload':true};
var socket = io({ transports: ['websocket'] });

var easymdeClipEditor = new EasyMDE({ autoDownloadFontAwesome: false, spellChecker: false, element: document.getElementById("description")});

socket.on('connect', function () {
    console.log('Connected to SocketIO');
    socket.emit('getUpvoteTotal', {loc: clipID, vidType: 'clip'});
    socket.emit('newVideoViewer', { data: "clip-" + clipID });
    socket.emit('newClipViewer', { data: "clip-" + clipID });
});

window.addEventListener('beforeunload', function () {
    socket.emit('removeVideoViewer', { data: "clip-" + clipID });
    socket.emit('removeClipViewer', { data: "clip-" + clipID });
});

setInterval(function () {
    socket.emit('getUpvoteTotal', {loc: clipID, vidType: 'clip'});
}, 30000);

socket.on('upvoteTotalResponse', function (msg) {
    if (msg['type'] === 'clip') {
        upvoteDivID = 'totalUpvotes';
        upvoteIconID = 'upVoteIcon';
        upvoteButtonID = 'upvoteButton';
    } else if (msg['type'] === 'comment') {
        upvoteDivID = 'upvoteTotalComments-' + msg['loc'];
        upvoteIconID = 'commentUpvoteIcon-' + msg['loc'];
        upvoteButtonID = 'commentUpvoteButton-' + msg['loc'];
    }

    document.getElementById(upvoteDivID).innerHTML = msg['totalUpvotes'];

    if (msg['myUpvote'] === 'True') {
        if (document.getElementById(upvoteIconID).classList.contains('far')) {
            document.getElementById(upvoteIconID).classList.remove('far');
            document.getElementById(upvoteIconID).classList.add('fas');
        }
        if (document.getElementById(upvoteButtonID).classList.contains('btn-outline-success')) {
            document.getElementById(upvoteButtonID).classList.remove('btn-outline-success');
            document.getElementById(upvoteButtonID).classList.add('btn-success');
        }
    } else if (msg['myUpvote'] === 'False') {
        if (document.getElementById(upvoteIconID).classList.contains('fas')) {
            document.getElementById(upvoteIconID).classList.remove('fas');
            document.getElementById(upvoteIconID).classList.add('far');
        }
        if (document.getElementById(upvoteButtonID).classList.contains('btn-success')) {
            document.getElementById(upvoteButtonID).classList.remove('btn-success');
            document.getElementById(upvoteButtonID).classList.add('btn-outline-success');
        }
    }
});

socket.on('sendChanSubResults', function (msg) {
    var subButton = document.getElementById('chanSubStateButton');
    if (msg['state'] === true) {
        subButton.innerHTML = "<i class='fas fa-star'></i><span class='d-none d-sm-none d-md-inline'> Unsubscribe</span>";
        subButton.className = "btn boxshadow btn-success";
    } else {
        subButton.innerHTML = "<i class='far fa-star'></i><span class='d-none d-sm-none d-md-inline'> Subscribe</span>";
        subButton.className = "btn boxshadow btn-outline-success";
    }
});

function changeUpvote(type, id) {
    socket.emit('changeUpvote', {loc: id, vidType: type});
}

function toggleChannelSub(chanID) {
    socket.emit('toggleChannelSubscription', { channelID: chanID });
}

socket.on('checkClipScreenShot', function (msg) {
    document.getElementById("newScreenShotImg").src = msg['thumbnailLocation'];
    document.getElementById('screenshotPendingBox').style.display = "none";
    document.getElementById('screenshotImageBox').style.display = "block";
    document.getElementById('newScreenShotSetThumbButton').disabled = false;
});

function toggleShareTimestamp(requestURL, startTime) {
    if (document.getElementById('shareTimestamp').checked)
    {
        document.getElementById('embedURLInput').value = '<iframe src="' + requestURL + '?embedded=True&autoplay=True&startTime='.replace('?startTime=' + startTime,'') + player.currentTime() + '" width=600 height=345></iframe>';
        document.getElementById('linkShareInput').value = requestURL.replace('?startTime=' + startTime,'') + '?startTime=' + player.currentTime();
    } else {
        document.getElementById('embedURLInput').value = '<iframe src="' + requestURL + '?embedded=True&autoplay=True" width=600 height=345></iframe>'.replace('?startTime=' + startTime,'');
        document.getElementById('linkShareInput').value = requestURL.replace('?startTime=' + startTime,'');
    }
}

function newThumbnailRequest() {
    player.pause();
    window.whereYouAt = player.currentTime();
    document.getElementById('newScreenShotSetThumbButton').disabled = true;
    document.getElementById('screenshotPendingBox').style.display = "block";
    document.getElementById('screenshotImageBox').style.display = "none";
    document.getElementById("thumbnailTimestamp").value = window.whereYouAt;
    openModal('newSSModal')
    socket.emit('newScreenShot', { loc: null, timeStamp: window.whereYouAt, clipID: clipID, clip:true });
}

function setNewThumbnail() {
    var timestamp = document.getElementById("thumbnailTimestamp").value;
    socket.emit('setScreenShot', { clipID: clipID, timeStamp: timestamp });
    createNewBSAlert("New Thumbnail Set", "success")
}

function hideComments() {
    var commentsDiv = document.getElementById('sidePanel-comments');
    var contentsDiv = document.getElementById('mainContentPanel');
    if (commentsDiv) {
        commentsDiv.style.display = 'none';
    }
    if (contentsDiv) {
        contentsDiv.className = 'col-9 mx-auto';
    }
}

function submitClipComment(clipID) {
    var commentText = easymde_Comments.value();
    if (commentText.trim() === "") {
        return;
    }
    socket.emit('newClipComment', { clipID: clipID, commentText: commentText });
    easymde_Comments.value("");
}

function submitVideoComment(clipID) {
    submitClipComment(clipID);
}

socket.on('newClipCommentData', function (msg) {
    handleNewComment(msg.comment);
});

socket.on('newVideoCommentData', function (msg) {
    handleNewComment(msg.comment);
});

function handleNewComment(comment) {
    var emptyMessage = document.getElementById('emptyCommentsMessage');
    if (emptyMessage) {
        emptyMessage.style.display = 'none';
    }

    var commentHTML = `
<div class="comment" id="vidComment-${comment.id}">
    <div class="comment-container">
        <div class="comment-avatar">
            <a href="/profile/${comment.userName}">
                <img class="avatar-md" src="${comment.userPicture}" onerror="this.src='/static/img/user2.png';" alt="">
            </a>
        </div>
        <div class="comment-content">
            <div class="comment-header">
                <a href="/profile/${comment.userName}" class="comment-username">${comment.userName}</a>
                <span class="comment-date"><i class="bi bi-calendar-date"></i> ${comment.date}</span>
            </div>
            <div class="comment-body">
                ${comment.comment}
            </div>
            <div class="comment-actions">
                <button id="commentUpvoteButton-${comment.id}" type="button" class="btn btn-sm btn-outline-success" onclick="changeUpvote('comment', ${comment.id});">
                    <i id="commentUpvoteIcon-${comment.id}" class="far fa-thumbs-up"></i>
                    <span id="upvoteTotalComments-${comment.id}">0</span>
                </button>
                <button type="button" data-id="${comment.id}" class="btn btn-sm btn-danger deleteComment" onclick="confirmDeleteComment('${comment.id}');">
                    <i class="fas fa-trash-alt"></i>
                </button>
            </div>
        </div>
    </div>
</div>`;

    var commentsBody = document.getElementById('commentsBody');
    if (commentsBody) {
        commentsBody.insertAdjacentHTML('afterbegin', commentHTML);
    }
}

function confirmDeleteComment(commentId) {
    document.getElementById('deleteCommentId').value = commentId;
    openModal('confirmDeleteCommentModal');
}

function deleteComment() {
    var commentId = document.getElementById('deleteCommentId').value;
    document.getElementById('deleteCommentId').value = '';
    socket.emit('deleteClipComment', { commentID: commentId });
    socket.emit('deleteVideoComment', { commentID: commentId });
}

socket.on('deleteClipCommentData', function (msg) {
    handleDeleteComment(msg.commentID);
});

socket.on('deleteVideoCommentData', function (msg) {
    handleDeleteComment(msg.commentID);
});

function handleDeleteComment(commentId) {
    var commentDiv = document.getElementById('vidComment-' + commentId);
    if (commentDiv) {
        commentDiv.parentElement.removeChild(commentDiv);
    }

    var commentsBody = document.getElementById('commentsBody');
    if (commentsBody && commentsBody.children.length === 0) {
        var emptyMessage = document.getElementById('emptyCommentsMessage');
        if (emptyMessage) {
            emptyMessage.style.display = 'block';
        }
    }
}
