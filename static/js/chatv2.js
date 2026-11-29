var debug = false;
var connection = null;
var fullJID = null;
var AvatarCache = {};
var userListActive = false;
var modDisplayActive = false;
var awaitingNickChange = false;
var chatIntentionalDisconnect = false;
var chatKickedOrBanned = false;
var chatReconnectTimer = null;
var chatReconnectAttempts = 0;
var CHAT_MAX_RECONNECT_ATTEMPTS = 8;
var _chatTransportIndex = 0;
var _chatConnectedOnTransport = false;

var occupantCheck = null;
var occupantCheckDelay = null;
var chatDataUpdate = null;

function _getChatTransports() {
    var list = [];
    if (typeof window !== 'undefined' && typeof window.WebSocket === 'function') {
        var wsProto = (window.location.protocol === 'https:') ? 'wss://' : 'ws://';
        list.push(wsProto + window.location.host + '/ws');
    }
    list.push('/http-bind/');
    if (typeof BOSH_SERVICE === 'string' && BOSH_SERVICE && list.indexOf(BOSH_SERVICE) === -1) {
        list.push(BOSH_SERVICE);
    }
    return list;
}

const stickerRegex = /\:([A-Za-z0-9_-]+)\:/g;

function getBanList() {
    console.log("Requesting Ban List");
    socket.emit('getBanList', {channelLoc: channelLocation});
}

function clearBan(username) {
    unban(username);
    setTimeout(function(){
        getBanList();
    }, 2000);
    return true;
}

function toggleJoinPart() {
    joinPartIcon = document.getElementById('joinPartIcon');
    if (showpartjoin == "True") {
        showpartjoin = "False";
        joinPartIcon.className = 'far fa-user-circle';
    } else {
        showpartjoin = "True";
        joinPartIcon.className = 'fas fa-user-circle';
    }
}

function showOccupants() {
    var chatOccupantsDiv = document.getElementById('chatMembers');
    var chatElementsDiv = document.getElementById('chat');
    var modDisplay = document.getElementById('modDisplay');

    if (userListActive == false) {
        modDisplay.style.display = "none";
        chatOccupantsDiv.style.display = "block";
        chatElementsDiv.style.display = "none";
        modDisplayActive = false;
        userListActive = true;
    } else {
        modDisplay.style.display = "none";
        chatOccupantsDiv.style.display = "none";
        chatElementsDiv.style.display = "block";
        userListActive = false;
        scrollChatWindow();
    }
}

function openModDisplay() {
    var chatOccupantsDiv = document.getElementById('chatMembers');
    var chatElementsDiv = document.getElementById('chat');
    var modDisplay = document.getElementById('modDisplay');

    if (modDisplayActive == false) {
        getBanList();
        modDisplay.style.display = "block";
        chatOccupantsDiv.style.display = "none";
        chatElementsDiv.style.display = "none";
        userListActive = false;
        modDisplayActive = true;
    } else {
        modDisplay.style.display = "none";
        chatOccupantsDiv.style.display = "none";
        chatElementsDiv.style.display = "block";
        modDisplayActive = false;
        scrollChatWindow();
    }

}

function rawInput(data) {
  if (debug) console.log('RECV: ' + data);
}

function rawOutput(data) {
  if (debug) console.log('SENT: ' + data);
}

function log(msg) {
  $('#log').append('<div></div>').append(document.createTextNode(msg));
  if (debug) console.log(msg);
}

function _clearChatTimers() {
    if (occupantCheckDelay) {
        clearTimeout(occupantCheckDelay);
        occupantCheckDelay = null;
    }
    if (occupantCheck) {
        clearInterval(occupantCheck);
        occupantCheck = null;
    }
    if (chatDataUpdate) {
        clearInterval(chatDataUpdate);
        chatDataUpdate = null;
    }
}

function _scheduleChatReconnect() {
    if (chatIntentionalDisconnect || awaitingNickChange || chatKickedOrBanned) {
        return;
    }
    if (chatReconnectTimer) {
        return;
    }
    if (chatReconnectAttempts >= CHAT_MAX_RECONNECT_ATTEMPTS) {
        console.warn('XMPP max reconnect attempts reached.');
        return;
    }
    var delayMs = Math.min(30000, 1000 * Math.pow(2, chatReconnectAttempts));
    chatReconnectAttempts++;
    console.log('Scheduling XMPP reconnect attempt ' + chatReconnectAttempts + ' in ' + delayMs + 'ms...');
    chatReconnectTimer = setTimeout(function () {
        chatReconnectTimer = null;
        if (!chatIntentionalDisconnect && !awaitingNickChange && !chatKickedOrBanned) {
            connectChat(true);
        }
    }, delayMs);
}

window.addEventListener('online', function () {
    if (!chatIntentionalDisconnect && !awaitingNickChange && !chatKickedOrBanned && (!connection || !connection.connected)) {
        if (chatReconnectTimer) {
            clearTimeout(chatReconnectTimer);
            chatReconnectTimer = null;
        }
        chatReconnectAttempts = 0;
        connectChat(true);
    }
});

function connectChat(isReconnect) {
    if (chatReconnectTimer) {
        clearTimeout(chatReconnectTimer);
        chatReconnectTimer = null;
    }
    _clearChatTimers();
    chatIntentionalDisconnect = false;
    chatKickedOrBanned = false;

    if (!isReconnect) {
        var chatEl = document.getElementById('chat');
        if (chatEl) chatEl.innerHTML = "";
    }
    if (connection && connection.connected) {
        try {
            connection.disconnect();
        } catch (e) {}
    }

    var transports = _getChatTransports();
    if (_chatTransportIndex >= transports.length) {
        _chatTransportIndex = 0;
    }
    var url = transports[_chatTransportIndex];
    _chatConnectedOnTransport = false;
    console.log('Connecting to XMPP via ' + url);
    connection = new Strophe.Connection(url);
    connection.rawInput = rawInput;
    connection.rawOutput = rawOutput;

    var trimmedUUID = (typeof userUUID === 'string') ? userUUID.trim() : '';
    if (trimmedUUID) {
        connection.connect(trimmedUUID + '@' + server, xmppPassword, onConnect);
    } else {
        // Fallback to SASL ANONYMOUS if guestUUID is missing so we never trip mod_fail2ban
        connection.connect(server, null, onConnect);
    }
}

// Function for Handling XMPP Connection, Joining a Room, and Initializing Intervals
function onConnect(status) {
  if (status == Strophe.Status.CONNECTING) {
    console.log('Connecting to XMPP Server...');
    document.getElementById('modDisplay').style.display = 'none';
    document.getElementById('unavailable').style.display = "none";
    document.getElementById('loader').style.display = "block";
    document.getElementById('chatPanel').style.display = "none";
    document.getElementById('guestUserName').style.display = "none";
  } else if (status == Strophe.Status.CONNFAIL || status == Strophe.Status.AUTHFAIL) {
    console.log('Connection to XMPP Server Failed (status=' + status + ')...');
    _clearChatTimers();
    if (status == Strophe.Status.CONNFAIL && !_chatConnectedOnTransport) {
        var transports = _getChatTransports();
        if (_chatTransportIndex + 1 < transports.length) {
            _chatTransportIndex++;
            console.log('XMPP transport failed; immediately falling back to ' + transports[_chatTransportIndex]);
            connectChat(true);
            return;
        }
    }
    document.getElementById('modDisplay').style.display = 'none';
    document.getElementById('unavailable').style.display = "block";
    document.getElementById('loader').style.display = "none";
    document.getElementById('chatPanel').style.display = "none";
    document.getElementById('guestUserName').style.display = "none";
    var connectBtn = document.getElementById('connect');
    if (connectBtn) {
        connectBtn.value = 'connect';
    }
    if (status == Strophe.Status.CONNFAIL) {
        _scheduleChatReconnect();
    }
  } else if (status == Strophe.Status.DISCONNECTING) {
    console.log('Disconnecting from XMPP Server...');
  } else if (status == Strophe.Status.DISCONNECTED) {
    console.log('Disconnected from XMPP Server...');
    _clearChatTimers();
    if (awaitingNickChange === false && !chatIntentionalDisconnect) {
        if (!_chatConnectedOnTransport && !chatKickedOrBanned) {
            var transports = _getChatTransports();
            if (_chatTransportIndex + 1 < transports.length) {
                _chatTransportIndex++;
                console.log('XMPP transport closed before connect; falling back to ' + transports[_chatTransportIndex]);
                connectChat(true);
                return;
            }
        }
        document.getElementById('modDisplay').style.display = 'none';
        document.getElementById('chatPanel').style.display = "none";
        document.getElementById('loader').style.display = "none";
        document.getElementById('unavailable').style.display = "block";
        document.getElementById('guestUserName').style.display = "none";

        document.getElementById('reasonCode').textContent = "999";
        document.getElementById('reasonText').textContent = chatKickedOrBanned ? "Disconnected." : "Disconnected. Reconnecting...";
        _scheduleChatReconnect();
    }
  } else if (status == Strophe.Status.CONNECTED) {
    awaitingNickChange = false;
    _chatConnectedOnTransport = true;
    chatReconnectAttempts = 0;
    if (chatReconnectTimer) {
        clearTimeout(chatReconnectTimer);
        chatReconnectTimer = null;
    }
    _clearChatTimers();
    console.log('Connected to XMPP Server.');
    fullJID = connection.jid; // full JID
    // Register client disco identity once per connection
    if (connection.disco) {
        connection.disco.addIdentity('client', 'web', 'OSP Webchat', 'en');
        connection.disco.addFeature(Strophe.NS.PING);
    }
    // set presence
    connection.send($pres());
    // set handlers
    connection.addHandler(onMessage, null, 'message', null, null, null);
    connection.addHandler(onSubscriptionRequest, null, "presence", "subscribe");
    connection.addHandler(onPresence, null, "presence");
    connection.ping.addPingHandler(onPing);

    enterRoom(ROOMNAME + '@' + ROOM_SERVICE);
    setTimeout(function () {
        scrollChatWindow();
    }, 1000);
    document.getElementById('loader').style.display = "none";
    document.getElementById('chatPanel').style.display = "flex";
    queryOccupants();

    CHATSTATUS['jid'] = fullJID;
    jointime = moment();
    messageDisplayThreshold = moment().subtract(chatHistory, 'days');
    occupantCheckDelay = setTimeout(() => {
        occupantCheckDelay = null;
        occupantCheck = setInterval(queryOccupants, 5000);
    }, 3000);
    chatDataUpdate = setInterval(statusCheck, 5000);
    return true;
  }
}

function showLoginWindow() {
    document.getElementById('modDisplay').style.display = 'none';
    document.getElementById('unavailable').style.display = "none";
    document.getElementById('loader').style.display = "none";
    document.getElementById('chatPanel').style.display = "none";
    document.getElementById('guestUserName').style.display = "block"
}

function setGuestNickLogin() {
    var requestedUsername = document.getElementById('setNickName').value;
    if ((requestedUsername.trim() !== '') && (requestedUsername !== null)) {
        requestedUsername = format_nick(requestedUsername);
        username = requestedUsername;
    }
    connectChat();
    try {
        ChatInputBar.placeholder = "Send as " + username + "...";
    } catch {
        console.log("Chatbar Placeholder Username Not Set...");
    }
}

function onPing(ping) {
    connection.ping.pong(ping);
    return true;
}

function onSubscriptionRequest(stanza) {
  if (stanza.getAttribute("type") == "subscribe") {
    var from = $(stanza).attr('from');
    log('onSubscriptionRequest: from=' + from);
    // Send a 'subscribed' notification back to accept the incoming
    // subscription request
    connection.send($pres({
      to: from,
      type: "subscribed"
    }));
  }
  return true;
}

function onPresence(presence) {
  var presence_type = $(presence).attr('type'); // unavailable, subscribed, etc...
  var from = $(presence).attr('from'); // the jabber_id of the contact
  if (!presence_type) presence_type = "online";
  log(' >' + from + ' --> ' + presence_type);
  if (presence_type !== 'error') {
    if (presence_type === 'unavailable') {
      // Mark contact as offline
    } else {
      var show = $(presence).find("show").text(); // this is what gives away, dnd, etc.
      if (show === 'chat' || show === '') {
        // Mark contact as online
      } else {
        // etc...
      }
    }
  }
  return true;
}

function enterRoom(room) {
  console.log('Connecting to: ' + room);
  connection.muc.init(connection);
  if (CHANNELPROTECTED) {
      connection.muc.join(room, username, room_msg_handler, room_pres_handler, room_roster_handler, CHANNELTOKEN);
  } else {
      connection.muc.join(room, username, room_msg_handler, room_pres_handler, room_roster_handler);
  }
  connection.muc.setStatus(room, username + '@' + server, 'subscribed', 'chat');
  console.log('Connected to: ' + room);
  return true;
}

// Function for Sending Chat Input
function sendMessage() {
    var chatInput = document.getElementById('chatinput');
    var message = chatInput.value;
    if (message.length > 750) {
        message = message.slice(0,750);
    }

    // Testing Inline Commandline
    if (message.charAt(0) === '/') {
        var commandString = message.substring(1);
        var splitCommandString = commandString.split(' ');
        var channelId = ROOMNAME;
        var commandArray = {command: splitCommandString[0], argString: splitCommandString[1], channelId: channelId, userUUID: userUUID, xmppAuth: xmppPassword};
        console.log(commandArray);
        chatInput.value = "";
    } else {
        if (message !== '') {
            var o = {to: ROOMNAME + '@' + ROOM_SERVICE, type: 'groupchat'};
            var m = $msg(o);
            m.c('body', null, message);
            connection.send(m.tree());
            chatInput.value = "";
        }
    }
    return true;
}


function room_msg_handler(a, b, c) {
    if (debug === true) {
        console.log(a);
        console.log(b);
        console.log(c);
    }
  //log('MUC: room_msg_handler');
  return true;
}

function room_pres_handler(a, b, c) {
  if (debug == true) {
      console.log(a);
      console.log(b);
      console.log(c);
  }
  var presenceStatement = a;
  var from = presenceStatement.attributes.from.value;
  var to = presenceStatement.attributes.to.value;
  var status = [];
  var statusNodes = $(presenceStatement).find("status");
  for (let i = 0; i < statusNodes.length; i++) {
      var statuscode = statusNodes[i].attributes.code.value;
      status.push(statuscode);
  }

  if (presenceStatement.attributes.type !== undefined && presenceStatement.attributes.type !== null) {
    var presenceType = presenceStatement.attributes.type.value;
  } else {
    var presenceType = 'online';
  }

  // Handle Public Presence Notifications
  var messageTimestamp = moment().format('hh:mm A');
    if (presenceType === "unavailable") {
        var msgfrom = "SERVER";
        if (status.includes("301")) {
            msg = Strophe.getResourceFromJid(from) + " was banned from the room.";
            serverMessage(msg);
        } else if (showpartjoin == "True") {
            msg = Strophe.getResourceFromJid(from) + " has left the room.";
            serverMessage(msg);
        }
    } else if (presenceType === "online" && showpartjoin == "True") {
        // Hack to prevent join messages for every presence recieved on join
        if (moment().subtract(2, 'seconds') > jointime) {
            msg = Strophe.getResourceFromJid(from) + " joined the room.";
            setTimeout(function () {
                serverMessage(msg);
            }, 500);
        }
    }

  // Check if is own status change (Kicks/Bans/Etc)
  if (from === ROOMNAME + '@' + ROOM_SERVICE + '/' + username && to === fullJID) {
      console.log("Current User Status Change to: " + presenceType)
      if (presenceType === "unavailable") {
          chatKickedOrBanned = true;
          _clearChatTimers();

          document.getElementById('modDisplay').style.display = 'none';
          document.getElementById('chatPanel').style.display = "none";
          document.getElementById('loader').style.display = "none";
          document.getElementById('unavailable').style.display = "block";

          reasonCodeSpan = document.getElementById('reasonCode');
          reasonTextSpan = document.getElementById('reasonText');

          if (status.includes("301")) {
              reasonCodeSpan.textContent = "301";
              reasonTextSpan.textContent = "You have been banned from the room.";
          } else if (status.includes("321")) {
              reasonCodeSpan.textContent = "321";
              reasonTextSpan.textContent = "You have been removed from the room due to an affiliation change.";
          } else if (status.includes("322")) {
              reasonCodeSpan.textContent = "322";
              reasonTextSpan.textContent = "You have been removed from the room because it has been changed to members-only.";
          } else if (status.includes("332")) {
              reasonCodeSpan.textContent = "332";
              reasonTextSpan.textContent = "You have been removed from the room because of a system shutdown.";
          } else {
              reasonCodeSpan.textContent = "999";
              reasonTextSpan.textContent = "Disconnection";
          }
      } else if (presenceType === "error") {
          chatKickedOrBanned = true;
          error = $(presenceStatement).find("error");
          errorCode = error[0].attributes.code.value;
          _clearChatTimers();
          document.getElementById('modDisplay').style.display = 'none';
          document.getElementById('chatPanel').style.display = "none";
          document.getElementById('loader').style.display = "none";
          document.getElementById('unavailable').style.display = "block";
          reasonCodeSpan.textContent = errorCode;
          if (errorCode === "403") {
              reasonTextSpan.textContent = "Unauthorized to join room"
          }
      }
  }
  return true;
}

function room_roster_handler(a,b,c) {
    if (debug === true) {
        console.log(a);
        console.log(b);
        console.log(c);
    }
}

// Function for Showing Messages as Server to Client
function serverMessage(msg) {
    var msgfrom = "SERVER";
    var messageTimestamp = moment().format('hh:mm A');

    var tempNode = document.querySelector("div[data-type='chatmessagetemplate']").cloneNode(true);
    tempNode.querySelector("span.chatTimestamp").textContent = messageTimestamp;
    tempNode.querySelector("span.chatUsername").innerHTML = '<span class="user">' + msgfrom + '</span>';
    tempNode.querySelector("span.chatMessage").innerHTML = format_msg(msg);
    tempNode.style.display = "block";
    chatDiv = document.getElementById("chat");
    var needsScroll = checkChatScroll()
    chatDiv.appendChild(tempNode);
    if (needsScroll) {
        scrollChatWindow();
    }
}


function process_stickers(msg) {
  var result = msg.match(stickerRegex);
  if (result !== null) {
      for (var i = 0; i < result.length; i++) {
          //var stickerName = result[i].replaceAll(':', ''); - Changed due to incompatibility w/ OBS to below
          var stickerName = result[i].replace(/:/g, '');
          var stickerData = stickerList.filter(d => d.name === stickerName);
          if (stickerData.length !== 0) {
              var stickerFilename = stickerData[0]['file'];
              msg = msg.replace(`:${stickerName}:`, `<img src="${stickerFilename}" class="sticker lazy" alt="${stickerName}" title="${stickerName}" />`);
          } else {
              msg = msg.replace(`:${stickerName}:`, '');
          }
      }
  }
  return msg;
}


// Function to Handle New Messages
function onMessage(msg) {
  var to = msg.getAttribute('to');
  var from = msg.getAttribute('from');
  var type = msg.getAttribute('type');
  var messageElement = msg.getElementsByTagName('body');
  var timestampElement = msg.getElementsByTagName('delay');
  var messageBanned = false;

  if (Strophe.getResourceFromJid(from) == null) {
      from = ROOMNAME + "@" + ROOM_SERVICE + "/SERVER";
  }

  if  (!(CHATSTATUS.muteList.includes(Strophe.getResourceFromJid(from)))) {

      if (timestampElement[0] != undefined) {
          var messageTimestamp = moment(timestampElement[0].getAttribute("stamp"));
      } else {
          var messageTimestamp = moment();
      }
      if (msg.getElementsByTagName('stanza-id')[0] != undefined) {
          messageId = msg.getElementsByTagName('stanza-id')[0].getAttribute('id');
      }
      // Check if message is from history and not banned
      if (messageTimestamp < jointime) {
          if (bannedMessages.includes(messageId)) {
              messageBanned = true;
          }
      }
      if (type == "chat" && messageElement.length > 0) {
          var body = messageElement[0];
          console.log('CHAT: I got a message from ' + from + ': ' + Strophe.getText(body));
      // Check if message is of type groupchat, not null, within now and the message display threshold
      } else if (type == "groupchat" && messageElement.length > 0 && messageTimestamp > messageDisplayThreshold) {

          if ( messageBanned != true) {
              var body = messageElement[0];
              var room = Strophe.unescapeNode(Strophe.getNodeFromJid(from));
              var msg = Strophe.xmlunescape(Strophe.getText(body));

              var tempNode = document.querySelector("div[data-type='chatmessagetemplate']").cloneNode(true);
              tempNode.querySelector("span.chatTimestamp").textContent = messageTimestamp.format('hh:mm A');
              tempNode.id = messageId;
              if (Strophe.getResourceFromJid(from) == 'SERVER') {
                  tempNode.querySelector("span.chatUsername").innerHTML = '<span class="user">' + sanitize(Strophe.getResourceFromJid(from)) + '</span>';
              } else {
                  tempNode.querySelector("span.chatUsername").innerHTML = '<span class="user"><a href="javascript:void(0);" onclick="displayProfileBox(this)">' + sanitize(Strophe.getResourceFromJid(from)) + '</a></span>';
              }

              msg = format_msg(msg)
              msg = process_stickers(msg);

              tempNode.querySelector("span.chatMessage").innerHTML = msg;
              tempNode.style.display = "block";
              chatDiv = document.getElementById("chat");
              var needsScroll = checkChatScroll()
              chatDiv.appendChild(tempNode);
              if (needsScroll) {
                  scrollChatWindow();
              }
          }
      }
  }

  return true;
}

// format message
function format_msg(msg){
    msg = msg.replace(/<\/?[^>]+(>|$)/ig, '');
    msg = msg.replace(/(?:\r\n|\r|\n)/ig, '<br>');

    for (var i = 0; i < bannedWords.length; i++) {
        var searchMask = bannedWords[i];
        if (searchMask !== '') {
            var regEx = new RegExp(searchMask, "ig");
            var replaceMask = "****";
            msg = msg.replace(regEx, replaceMask);
        }
    }
    return msg
}

function format_nick(nick) {
    nick = sanitize(nick);
    nick = nick.slice(0,24);
    nick = nick + ' (g)'
    return nick
}

function sanitize(text) {
    text = text.replace(/<\/?[^>]+(>|$)/ig, '');
    text = text.replace(/(?:\r\n|\r|\n)/ig, '');
    for (var i = 0; i < bannedWords.length; i++) {
        var searchMask = bannedWords[i];
        if (searchMask !== '') {
            var regEx = new RegExp(searchMask, "ig");
            var replaceMask = "****";
            text = text.replace(regEx, replaceMask);
        }
    }
    return text;
}

// Handle Stick Chat Window Scroll
function checkChatScroll() {
  return (ChatContentWindow.scrollHeight - ChatContentWindow.offsetHeight) - ChatContentWindow.scrollTop <= 150;
}

function scrollChatWindow() {
  ChatContentWindow.scrollTop = ChatContentWindow.scrollHeight - ChatContentWindow.clientHeight;
}

function clickRefreshMembers() {
    clearInterval(occupantCheck);
    queryOccupants();
    occupantCheck = setInterval(queryOccupants, 5000);
}

function clickRefreshStatus() {
    clearInterval(chatDataUpdate);
    statusCheck();
    chatDataUpdate = setInterval(statusCheck, 5000);
}

// Retrieve Room Roster and Pass to Function to Parse Occupants
function queryOccupants() {
    document.getElementById('btnRefreshMembers').disabled = true;
    socket.emit('getChannelOccups', {channelLoc: ROOMNAME}, (responseMsg) => {
        document.getElementById('btnRefreshMembers').disabled = false;
        if (responseMsg !== 'OK') {
            createNewBSAlert(responseMsg, "Query Occupants Failed");
            return;
        }
    });
  return true;
}

// Send query to update CHATSTATUS Variable
function statusCheck() {
    document.getElementById('btnRefreshSelf').disabled = true;
    const roomsData = connection.muc.rooms[ROOMNAME + '@' + ROOM_SERVICE];
    CHATSTATUS['username'] = roomsData.nick;
    if (!roomsData.roster.hasOwnProperty(CHATSTATUS['username'])){
      CHATSTATUS['affiliation'] = "none";
      CHATSTATUS['role'] = "none";

      document.getElementById('joinPartButton').style.display = "none";
      document.getElementById('modDisplayButton').style.display = "none";

      return;
    }

    const presumedUserObj = roomsData.roster[CHATSTATUS['username']];
    CHATSTATUS['role'] = presumedUserObj['role'];

    socket.emit('statusTrueAffil', {
        "channelLoc": ROOMNAME,
        "uuid": CHATSTATUS['jid'].split('@',2)[0]
    }, (responseMsg) => {
        document.getElementById('btnRefreshSelf').disabled = false;
        if (responseMsg !== 'OK') {
            createNewBSAlert(responseMsg, "Status Check Failed");
            return;
        }
    });
    return true;
}

// Update CHATSTATUS Variable with Username, Role, & Affiliation
socket.on('trueAffilUpdate', function (trueAffil) {
    if (trueAffil !== "member" && trueAffil !== "none") {
        document.getElementById('joinPartButton').style.display = "inline";
        document.getElementById('modDisplayButton').style.display = "inline";
    }

    CHATSTATUS['affiliation'] = trueAffil;

    return true;
});

socket.on('channelOccups', function (occupantsString) {
  const occupantsRaw = JSON.parse(occupantsString);
  const OccupantsArray = [];

  // Parse Occupant Data and Store in Occupants Array
  for (const user of occupantsRaw) {
      var role = user['role'];
      if (role == null) {
        continue;
      }
      var username = sanitize(user['nick']);
      if (OccupantsArray.some(el => el.username === username)) {
        continue;
      }

      OccupantsArray.push({
        "username": username,
        "affiliation": user['affiliation'],
        "role": role,
        "jid": user['jid']
    });
  }
  // Handle User Count
  var userCount = OccupantsArray.length;
  document.getElementById('chatTotal').innerHTML = userCount;

  const chatListMap = {
    "gcm":'GlobalChatModList',
    "owner":'OwnerList',
    "admin":'ModeratorList',
    "member":'ParticipantList',
    "none":'VisitorList'
  };

  const counts = {
    "gcm": 0,
    "owner": 0,
    "admin": 0,
    "member": 0,
    "none": 0
  };

  // Update the chatMembers Div with listing of Members
  for (const affil in chatListMap) {
    document.getElementById(chatListMap[affil]).textContent = "";
  }
  for (const user of OccupantsArray) {
    const userDiv = document.createElement('div');
    userDiv.className = "member d-flex align-items-center my-1";

    const { username, affiliation, role:userRole } = user;

    let listSection = chatListMap[affiliation];
    let countSection = affiliation;
    if (affiliation === 'none' && userRole === 'participant') {
        listSection = "ParticipantList";
        countSection = "member";
    }

    // Set the click handler and proper ID for GCM/Owner/etc so they all can open the profile dialog
    let htmlString = `<img src="/static/img/user2.png" id="member-avatar-${username}" class="member-avatar rounded-circle me-2" alt=""><span class="user"><a href="javascript:void(0);" onclick="displayProfileBox(this)" id="a-${affiliation}-${username}">${username}</a></span>`;

    userDiv.innerHTML = htmlString;
    userDiv.setAttribute('data-username', username.toLowerCase());

    document.getElementById(listSection).appendChild(userDiv);
    
    // Load the user's avatar image asynchronously
    loadMemberAvatar(username, document.getElementById(`member-avatar-${username}`));

    if (counts[countSection] !== undefined) {
        counts[countSection]++;
    }
  }

  // Update headers and visibility
  for (const affil in chatListMap) {
    const countEl = document.getElementById(`count-${affil}`);
    if (countEl) {
      countEl.textContent = `(${counts[affil]})`;
    }
    const sectionEl = document.getElementById(`section-${affil}`);
    if (sectionEl) {
      if (counts[affil] === 0) {
        sectionEl.style.display = "none";
      } else {
        sectionEl.style.display = "block";
      }
    }
  }

  // Re-apply filter if a search query is active
  filterChatMembers();

  return true;
});

function filterChatMembers() {
    var searchInput = document.getElementById('chatMembersSearch');
    if (!searchInput) return;
    
    var query = searchInput.value.toLowerCase().trim();
    var members = document.querySelectorAll('.chat-members-section-body .member');
    
    members.forEach(function(member) {
        var username = member.getAttribute('data-username') || '';
        if (query === '' || username.indexOf(query) !== -1) {
            member.style.setProperty('display', 'block', 'important');
        } else {
            member.style.setProperty('display', 'none', 'important');
        }
    });

    // Recalculate visible counts and show/hide empty sections
    const chatListMap = {
        "gcm": 'GlobalChatModList',
        "owner": 'OwnerList',
        "admin": 'ModeratorList',
        "member": 'ParticipantList',
        "none": 'VisitorList'
    };

    for (const affil in chatListMap) {
        const sectionId = chatListMap[affil];
        const sectionEl = document.getElementById(`section-${affil}`);
        if (sectionEl) {
            const bodyEl = document.getElementById(sectionId);
            const visibleMembers = bodyEl.querySelectorAll('.member:not([style*="display: none"])').length;
            
            const countEl = document.getElementById(`count-${affil}`);
            if (countEl) {
                countEl.textContent = `(${visibleMembers})`;
            }

            if (visibleMembers === 0) {
                sectionEl.style.display = 'none';
            } else {
                sectionEl.style.display = 'block';
            }
        }
    }
}

function exitRoom(room) {
  console.log("Left Room: " + room);
  connection.muc.leave(room, username + '@' + server, null, null);
}

function hideUserMessages(nickname) {
    var msgDivs = $("div > .chatUsername:contains('" + nickname + "')");
    msgDivs.parent().parent().parent().parent().hide();
    return true;
}

// Mod Controls
function ban(username) {
    const banPackage = { "channelLoc": ROOMNAME, "banUsername": username };
    if (connection.muc.rooms[ROOMNAME + '@' + ROOM_SERVICE].roster.hasOwnProperty(username)) {
        const userData = connection.muc.rooms[ROOMNAME + '@' + ROOM_SERVICE].roster[username];
        if (userData['jid'] !== null) {
            banPackage['banUserUUID'] = userData['jid'].split('@')[0];
        }
    }

    socket.emit('banUser', banPackage, (responseMsg) => {
        if (responseMsg !== "OK") {
            createNewBSAlert(responseMsg, "Failed");
            return;
        }

        createNewBSAlert(`${username} banned!`, "Success");
    });
    return true;
}

function unban(uuid) {
    socket.emit('unbanUser', {channelLoc: ROOMNAME, userUUID: uuid}, (responseMsg) => {
        if (responseMsg !== "OK") {
            createNewBSAlert(responseMsg, "Failed");
        }
    });
    return true;
}

// User Controls
function mute(username) {
    CHATSTATUS.muteList.push(username);
    return true;
}

function unmute(username) {
    var index = CHATSTATUS.muteList.indexOf(username);
    if (index > -1) {
        CHATSTATUS.muteList.splice(index,1);
    }
    return true;
}

function toggleMute() {
    var username = document.getElementById('newProfileBox').querySelector("span#profileBox-username").textContent;
    var iconSpan = document.getElementById('newProfileBox').querySelector('span#iconBar-muted');
    var muteButton = document.getElementById('newProfileBox').querySelector('button#profileBox-muteButton');
    if (CHATSTATUS.muteList.includes(username)) {
        unmute(username);
        muteButton.innerHTML = '<i class="fas fa-toggle-off me-1"></i> Mute';
        iconSpan.style.display='none';
    } else {
        mute(username);
        muteButton.innerHTML = '<i class="fas fa-toggle-on me-1"></i> Mute';
        iconSpan.style.display='inline';
    }
}

function modBan() {
    var username = document.getElementById('newProfileBox').querySelector("span#profileBox-username").textContent;
    ban(username);
    closeProfileBox();
}

function modSetRole(role) {
    const username = document.getElementById('newProfileBox').querySelector("span#profileBox-username").textContent;
    const roster = connection.muc.rooms[ROOMNAME + '@' + ROOM_SERVICE].roster;
    if (
        !roster.hasOwnProperty(username)
    ) {
        createNewBSAlert(`${username} not found!`, "Failed");
        return;
    }
    roster[username].modifyRole(role);
    closeProfileBox();
}

// Generate Profile Box on Username Click
function displayProfileBox(elem) {
    closeProfileBox();
    var username = elem.textContent;
    var messageDivId = $(elem).closest('div.chatEntryContainer').attr('id');
    var div = document.querySelector("div[data-type='profileBoxTemplate']").cloneNode(true);
    div.id="newProfileBox";

    // Check User Data for Icon Bar
    var xmppData = connection.muc.rooms[ROOMNAME + '@' + ROOM_SERVICE].roster[username];
    if (xmppData !== null && xmppData !== undefined) {
        // Affiliation Checks to Display Icon
        if (xmppData.affiliation === "owner") {
            div.querySelector("span#iconBar-owner").style.display = "inline";
        } else if (xmppData.affiliation === "admin") {
            div.querySelector("span#iconBar-admin").style.display = "inline";
        } else if (xmppData.affiliation === "member") {
            div.querySelector("span#iconBar-member").style.display = "inline";
        }

        // Role Checks to Display Icon
        if (xmppData.role === "moderator") {
            div.querySelector("span#iconBar-mod").style.display = "inline";
        } else if (xmppData.role === "participant") {
            div.querySelector("span#iconBar-voice").style.display = "inline";
        } else if (xmppData.role === "vistor") {
            div.querySelector("span#iconBar-visitor").style.display = "inline";
        }
    }

    // Check if Muted by User
    if  (CHATSTATUS.muteList.includes(username)) {
        div.querySelector("span#iconBar-muted").style.display = "inline";
        div.querySelector('button#profileBox-muteButton').innerHTML = '<i class="fas fa-toggle-on me-1"></i> Mute';
    }

    openProfilebutton = div.querySelector('button#profileBox-openProfileButton');
    if ( /Guest[\d]+/.test(username) ) {
        openProfilebutton.style.disabled = true;
        openProfilebutton.classList.add('disabled');
    } else {
        destinationWindow = 'window.open("/profile/' + username + '", "OSP Profile","modal=yes,alwaysRaised=yes")';
        openProfilebutton.setAttribute('onclick', destinationWindow);
    }

    var modControlsBox = div.querySelector('div#profileBox-modControls');
    var deleteMessageButton = div.querySelector('div#profileBox-deleteMessage');

    modControlsBox.style.display = "none";
    if (CHATSTATUS['affiliation'] !== "member" && CHATSTATUS['affiliation'] !== "none") {
        if (document.getElementById(`a-gcm-${username}`) !== null) {
            // Never display controls when looking at a Global Chat Mod
            modControlsBox.style.display = "none";
        } else {
            modControlsBox.style.display = "block";
        }
        if (messageDivId != undefined) {
            deleteMessageButton.style.display = "block";
            $(deleteMessageButton).click(function () { messageDeleteRequest(messageDivId, username); });
        }
    }

    //Begin Async Call to Update Profile Data from API
    updateProfileBox(div, username);

    // Calculate position relative to page viewport and scroll offsets
    var rect = elem.getBoundingClientRect();
    var absoluteY = rect.top + window.pageYOffset;
    var absoluteX = rect.left + window.pageXOffset;

    // Prevent horizontal overflow off the screen
    var boxWidth = 380;
    var leftOffset = absoluteX - 75;
    if (leftOffset + boxWidth > window.innerWidth) {
        leftOffset = window.innerWidth - boxWidth - 15;
    }
    if (leftOffset < 10) {
        leftOffset = 10;
    }

    // Format ProfileBox
    div.style.position = 'absolute';
    div.style.top =  absoluteY + "px";
    div.style.left = leftOffset + "px";
    div.style.zIndex = 10;
    div.style.display= "block";

    // Add to Document Body
    document.body.appendChild(div);
}

// Close Profile Box
function closeProfileBox() {
  var profileBox = document.getElementById('newProfileBox');
  if (profileBox != null) {
    document.getElementById('newProfileBox').remove();
  }
}

function sleep(milliseconds) {
  var start = new Date().getTime();
  for (var i = 0; i < 1e7; i++) {
    if ((new Date().getTime() - start) > milliseconds){
      break;
    }
  }
}

function changeNickName() {
    awaitingNickChange = true;
    exitRoom(ROOMNAME + '@' + ROOM_SERVICE);
    connection.flush();
    connection.disconnect();
    showLoginWindow();
}

function messageDeleteRequest(messageDivId, messageUsername) {
    socket.emit('deleteMessageRequest', { channelLoc: channelLocation, messageId: messageDivId, messageUser: messageUsername }, (responseMsg) => {
        if (responseMsg !== "OK") {
            createNewBSAlert(responseMsg, "Failed");
        }
    });
}

socket.on('deleteMessage', function (messageId) {
    $('#' + messageId).fadeOut('slow');
    setTimeout(function () {
        $('#' + messageId).remove();
    }, 1000);
    closeProfileBox();
});

function updateProfileBox(elem, username) {
    var apiEndpoint = '/apiv1/user/' + username;

    // Retreive API Profile from OSP
    fetch(apiEndpoint) // Call the fetch function passing the url of the API as a parameter
    .then((resp) => resp.json())
    .then(function (data) {
        var profileData = data['results'];
        if (profileData.length > 0) { // Check if user exists
            elem.querySelector("span#profileBox-username").textContent = profileData[0]['username'];
            var pictureData = profileData[0]['pictureLocation'];
            if (pictureData !== null && pictureData !== '/images/None' && pictureData !== 'None') { // Check for invalid profile picture location
                // Set Picture if Valid
                elem.querySelector("img#profileBox-photo").src = pictureData;
            }
        } else {
            elem.querySelector("span#profileBox-username").textContent = username;
        }
    })
    .catch(function(error) {
        console.log('Unable to get api: ' + apiEndpoint);
        console.log(error);
    });
}

// Get Position to Generate Location for Profile Box
function getPos(el) {
    for (var lx=0, ly=0;
         el != null;
         lx += el.offsetLeft, ly += el.offsetTop, el = el.offsetParent);
    return {x: lx,y: ly};
}

// Sticker Selector Popup Handler
$(document).on("click","#openEmojiButton",function(e){
   e.stopPropagation();
    $('.chatsticker-composer-emoji-popover').toggleClass("active");
});

$(document).click(function (e) {
    if ($(e.target).attr('class') !== '.chatsticker-composer-emoji-popover' && $(e.target).parents(".chatsticker-composer-emoji-popover").length === 0) {
        $(".chatsticker-composer-emoji-popover").removeClass("active");
    }
});

$(document).on("click",".chatsticker-emoji-picker-emoji",function(e){
  var chatInputBox = document.getElementById('chatinput');
  var selectedEmoji = ' :' + $(this).attr('title') + ': ';
  chatInputBox.value = chatInputBox.value + selectedEmoji;
});

function searchSticker() {
    var query = $('.chatsticker-composer-popover-input')[0].value;
    if(query !== ""){
      $(".chatsticker-emoji-picker-emoji:not([title*="+ query +"])").hide();
    }
    else{
      $(".chatsticker-emoji-picker-emoji").show();
    }
}

socket.on('returnBanList', function(msg) {
    console.log("Receiving Ban List");

    document.getElementById('modDisplay').style.display = 'block';
    document.getElementById('chatMembers').style.display = 'none';
    document.getElementById('chat').style.display = 'none';

    var banList = document.getElementById('OutcastList');
    banList.innerHTML = "";
    
    var countBanned = document.getElementById('count-banned');
    if (countBanned) {
        countBanned.textContent = `(${msg['results'].length})`;
    }

    for (let i = 0; i < msg['results'].length; i++){
        var username = msg["results"][i]["username"];
        var useruuid = msg["results"][i]["useruuid"];
        
        var iDiv = document.createElement('div');
        iDiv.className = 'member d-flex align-items-center justify-content-between my-2 p-1';
        iDiv.setAttribute('data-username', username.toLowerCase());
        
        // Unban button
        var onclickCmd = "clearBan('" + useruuid + "');";
        
        var htmlContent = `
            <div class="d-flex align-items-center min-w-0">
                <img src="/static/img/user2.png" id="banned-avatar-${username}" class="member-avatar rounded-circle me-2" alt="">
                <span class="user text-truncate" style="color: var(--font-color); font-weight: 500;">${username}</span>
            </div>
            <button class="btn btn-sm btn-ban-trash" onclick="${onclickCmd}" data-toggle="tooltip" data-placement="bottom" title="Unban ${username}">
                <i class="fas fa-trash-alt"></i>
            </button>
        `;
        iDiv.innerHTML = htmlContent;
        banList.appendChild(iDiv);
        
        // Load the user's avatar image asynchronously
        loadMemberAvatar(username, document.getElementById(`banned-avatar-${username}`));
    }
    
    // Maintain active search filter if there is one
    filterBannedUsers();
});

function loadMemberAvatar(username, imgElement) {
    if (!imgElement) return;
    if (/Guest[\d]+/.test(username)) {
        imgElement.src = '/static/img/user2.png';
        return;
    }
    var apiEndpoint = '/apiv1/user/' + username;
    fetch(apiEndpoint)
        .then((resp) => resp.json())
        .then(function (data) {
            var profileData = data['results'];
            if (profileData && profileData.length > 0) {
                var pictureData = profileData[0]['pictureLocation'];
                if (pictureData !== null && pictureData !== '/images/None' && pictureData !== 'None' && pictureData !== '') {
                    imgElement.src = pictureData.startsWith('/') ? pictureData : ('/images/' + pictureData);
                    return;
                }
            }
            imgElement.src = '/static/img/user2.png';
        })
        .catch(function(err) {
            imgElement.src = '/static/img/user2.png';
        });
}

function filterBannedUsers() {
    var searchInput = document.getElementById('banSearch');
    if (!searchInput) return;
    
    var filterValue = searchInput.value.toLowerCase().trim();
    var listBody = document.getElementById('OutcastList');
    if (!listBody) return;
    
    var bannedRows = listBody.getElementsByClassName('member');
    var visibleCount = 0;
    
    for (let i = 0; i < bannedRows.length; i++) {
        var row = bannedRows[i];
        var username = row.getAttribute('data-username');
        if (username) {
            if (username.indexOf(filterValue) > -1) {
                row.style.display = 'flex';
                visibleCount++;
            } else {
                row.style.display = 'none';
            }
        }
    }
    
    var countEl = document.getElementById('count-banned');
    if (countEl) {
        countEl.textContent = `(${visibleCount})`;
    }
}
