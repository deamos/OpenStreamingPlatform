/**
 * OSPWebRTCPlayer — Native WebRTC (WHEP) live player with automatic HTTP-FLV & HLS fallback.
 * Works with nginx-http-webrtc-module (v0.1.1-alpha+), mpegts.js, and vendored hls.js.
 */
(function (window) {
    'use strict';

    function getVolumeCookie() {
        if (typeof window.getCookie === 'function') {
            var v = window.getCookie('ospvolume');
            if (v !== null && v !== '') {
                var num = parseFloat(v);
                if (!isNaN(num)) {
                    // Support both 0..1 (HTML5/Video.js) and legacy 0..100 (OvenPlayer) cookie values
                    if (num > 1) {
                        num = Math.min(100, Math.max(0, num)) / 100;
                    }
                    return Math.min(1, Math.max(0, num));
                }
            }
        }
        return null;
    }

    function setVolumeCookie(vol) {
        if (typeof window.setCookie === 'function') {
            window.setCookie('ospvolume', vol, 365);
        }
    }

    class OSPWebRTCPlayer {
        constructor(videoTarget, options) {
            this.video = typeof videoTarget === 'string'
                ? document.getElementById(videoTarget)
                : videoTarget;
            this.options = Object.assign({
                whepUrl: null,
                flvUrl: null,
                hlsUrl: null,
                hlsToken: null,
                iceServers: [],
                autoplay: true,
                muted: false,
                iceTimeoutMs: 5000,
                preferWebRTC: true,
                showControlsOverlay: true,
                onStateChange: null
            }, options || {});

            this.pc = null;
            this.flvPlayer = null;
            this.hls = null;
            this.whepLocation = null;
            this.iceTimer = null;
            this.disconnectTimer = null;
            this.videoCheckTimer = null;
            this._badgeHideTimer = null;
            this._badgeHovered = false;
            this._menuOpen = false;
            this._badgeWrap = null;
            this._badgeMenu = null;
            this.state = 'idle'; // idle | connecting | playing | paused | error
            this.mode = null;    // webrtc | flv | hls
            this._starting = false;
            this._whepCodecUnsupported = false;
            this._whepVideoRetried = false;
            this._unmuteBtn = null;
            this._badgeEl = null;

            this._bindVideoEvents();
            this._bindUnloadEvents();
            if (this.options.showControlsOverlay) {
                this._ensureOverlays();
            }
        }

        _setState(state, mode) {
            this.state = state;
            if (mode !== undefined) {
                this.mode = mode;
            }
            this._updateBadge();
            if (typeof this.options.onStateChange === 'function') {
                try {
                    this.options.onStateChange(this.state, this.mode);
                } catch (e) {
                    console.warn('OSPWebRTCPlayer onStateChange error:', e);
                }
            }
        }

        _bindVideoEvents() {
            if (!this.video) return;

            this.video.addEventListener('play', () => {
                if (!this.options.muted && !this.video.muted) {
                    var cookieVol = getVolumeCookie();
                    if (cookieVol !== null) {
                        this.video.volume = cookieVol;
                    }
                }
                if (this.state === 'paused') {
                    this._setState('playing');
                }
            });

            this.video.addEventListener('pause', () => {
                if (this.state === 'playing') {
                    this._setState('paused');
                }
            });

            this.video.addEventListener('volumechange', () => {
                if (!this.video.muted) {
                    this._hideUnmuteOverlay();
                    setVolumeCookie(this.video.volume);
                }
            });
        }

        _bindUnloadEvents() {
            this._unloadHandler = () => {
                this._sendDeleteBeacon();
            };
            window.addEventListener('pagehide', this._unloadHandler);
            window.addEventListener('beforeunload', this._unloadHandler);
        }

        _ensureOverlays() {
            if (!this.video || !this.video.parentElement) return;
            var parent = this.video.parentElement;
            if (window.getComputedStyle(parent).position === 'static') {
                parent.style.position = 'relative';
            }

            // Click-to-unmute overlay (shown only when browser blocks unmuted autoplay)
            var unmuteBtn = document.createElement('button');
            unmuteBtn.type = 'button';
            unmuteBtn.className = 'btn btn-dark btn-sm osp-unmute-overlay';
            unmuteBtn.innerHTML = '<i class="fas fa-volume-mute me-1"></i> Click to Unmute';
            unmuteBtn.style.cssText = 'position:absolute;top:12px;left:12px;z-index:20;display:none;opacity:0.9;';
            unmuteBtn.addEventListener('click', (e) => {
                e.stopPropagation();
                if (this.video) {
                    this.video.muted = false;
                    var cookieVol = getVolumeCookie();
                    if (cookieVol !== null && cookieVol > 0) {
                        this.video.volume = cookieVol;
                    }
                    this.video.play().catch(() => {});
                }
                this._hideUnmuteOverlay();
            });
            parent.appendChild(unmuteBtn);
            this._unmuteBtn = unmuteBtn;

            // Transport switcher dropdown (WebRTC / HTTP-FLV / HLS); auto-hides with controls
            var wrap = document.createElement('div');
            wrap.className = 'osp-transport-switcher';
            wrap.style.cssText = 'position:absolute;top:12px;right:12px;z-index:25;display:none;opacity:0;pointer-events:none;transition:opacity 0.25s ease;';

            var badge = document.createElement('button');
            badge.type = 'button';
            badge.className = 'badge bg-dark border border-secondary osp-transport-badge';
            badge.title = 'Select playback transport';
            badge.style.cssText = 'cursor:pointer;font-size:0.75rem;padding:5px 9px;display:inline-flex;align-items:center;gap:4px;';

            var menu = document.createElement('div');
            menu.className = 'osp-transport-menu';
            menu.style.cssText = 'display:none;position:absolute;top:calc(100% + 4px);right:0;min-width:128px;background:rgba(20,22,26,0.96);border:1px solid rgba(255,255,255,0.18);border-radius:6px;padding:4px 0;box-shadow:0 4px 14px rgba(0,0,0,0.5);z-index:30;';

            badge.addEventListener('click', (e) => {
                e.stopPropagation();
                if (this._menuOpen) {
                    this._closeTransportMenu();
                } else {
                    this._openTransportMenu();
                }
            });

            wrap.addEventListener('mouseenter', () => {
                this._badgeHovered = true;
                this._showBadgeTemporarily(false);
            });
            wrap.addEventListener('mouseleave', () => {
                this._badgeHovered = false;
                if (!this._menuOpen) {
                    this._scheduleBadgeHide();
                }
            });

            wrap.appendChild(badge);
            wrap.appendChild(menu);
            parent.appendChild(wrap);
            this._badgeWrap = wrap;
            this._badgeEl = badge;
            this._badgeMenu = menu;

            document.addEventListener('click', (e) => {
                if (this._menuOpen && this._badgeWrap && !this._badgeWrap.contains(e.target)) {
                    this._closeTransportMenu();
                }
            });
            document.addEventListener('keydown', (e) => {
                if (this._menuOpen && e.key === 'Escape') {
                    this._closeTransportMenu();
                }
            });

            var showOnActivity = () => {
                this._showBadgeTemporarily(true);
            };
            parent.addEventListener('mousemove', showOnActivity);
            parent.addEventListener('mouseenter', showOnActivity);
            parent.addEventListener('touchstart', showOnActivity, { passive: true });
            parent.addEventListener('mouseleave', () => {
                if (!this._badgeHovered && !this._menuOpen) {
                    this._hideBadgeVisual();
                }
            });
        }

        _getAvailableTransports() {
            var list = [];
            if (this.options.whepUrl && typeof window.RTCPeerConnection === 'function') {
                list.push({ id: 'webrtc', label: 'WebRTC' });
            }
            if (this.options.flvUrl && typeof window.mpegts !== 'undefined' && window.mpegts.isSupported()) {
                list.push({ id: 'flv', label: 'HTTP-FLV' });
            }
            if (this.options.hlsUrl) {
                list.push({ id: 'hls', label: 'HLS' });
            }
            return list;
        }

        _renderTransportMenu() {
            if (!this._badgeMenu) return;
            this._badgeMenu.innerHTML = '';
            var transports = this._getAvailableTransports();
            transports.forEach((t) => {
                var item = document.createElement('button');
                item.type = 'button';
                var isActive = this.mode === t.id;
                item.style.cssText = 'display:flex;align-items:center;justify-content:space-between;width:100%;background:transparent;border:none;color:' + (isActive ? '#fff' : 'rgba(255,255,255,0.8)') + ';font-size:0.78rem;padding:6px 12px;text-align:left;cursor:pointer;font-weight:' + (isActive ? '600' : '400') + ';';
                var labelSpan = document.createElement('span');
                labelSpan.textContent = t.label;
                var checkSpan = document.createElement('span');
                checkSpan.textContent = isActive ? '✓' : '';
                checkSpan.style.cssText = 'margin-left:10px;color:#4ade80;';
                item.appendChild(labelSpan);
                item.appendChild(checkSpan);
                item.addEventListener('mouseenter', () => {
                    item.style.background = 'rgba(255,255,255,0.12)';
                });
                item.addEventListener('mouseleave', () => {
                    item.style.background = 'transparent';
                });
                item.addEventListener('click', (e) => {
                    e.stopPropagation();
                    this._closeTransportMenu();
                    if (this.mode !== t.id) {
                        this.switchMode(t.id);
                    }
                });
                this._badgeMenu.appendChild(item);
            });
        }

        _openTransportMenu() {
            if (!this._badgeMenu) return;
            this._renderTransportMenu();
            this._menuOpen = true;
            this._badgeMenu.style.display = 'block';
            this._showBadgeTemporarily(false);
        }

        _closeTransportMenu() {
            this._menuOpen = false;
            if (this._badgeMenu) {
                this._badgeMenu.style.display = 'none';
            }
            if (!this._badgeHovered) {
                this._scheduleBadgeHide();
            }
        }

        _showBadgeTemporarily(autoHide) {
            if (!this._badgeWrap || this._badgeWrap.style.display === 'none') return;
            if (this._badgeHideTimer) {
                clearTimeout(this._badgeHideTimer);
                this._badgeHideTimer = null;
            }
            this._badgeWrap.style.opacity = '0.9';
            this._badgeWrap.style.pointerEvents = 'auto';
            if (autoHide !== false && !this._menuOpen) {
                this._scheduleBadgeHide();
            }
        }

        _scheduleBadgeHide() {
            if (this._badgeHideTimer) {
                clearTimeout(this._badgeHideTimer);
                this._badgeHideTimer = null;
            }
            if (this._badgeHovered || this._menuOpen) return;
            this._badgeHideTimer = setTimeout(() => {
                this._badgeHideTimer = null;
                if (!this._badgeHovered && !this._menuOpen && this.video && !this.video.paused) {
                    this._hideBadgeVisual();
                }
            }, 2500);
        }

        _hideBadgeVisual() {
            if (this._badgeHideTimer) {
                clearTimeout(this._badgeHideTimer);
                this._badgeHideTimer = null;
            }
            this._menuOpen = false;
            if (this._badgeMenu) {
                this._badgeMenu.style.display = 'none';
            }
            if (this._badgeWrap) {
                this._badgeWrap.style.opacity = '0';
                this._badgeWrap.style.pointerEvents = 'none';
            }
        }

        _showUnmuteOverlay() {
            if (this._unmuteBtn && !this.options.muted) {
                this._unmuteBtn.style.display = 'inline-block';
            }
        }

        _hideUnmuteOverlay() {
            if (this._unmuteBtn) {
                this._unmuteBtn.style.display = 'none';
            }
        }

        _updateBadge() {
            if (!this._badgeEl || !this._badgeWrap) return;
            if (this.state === 'playing' || this.state === 'connecting' || this.state === 'paused') {
                if (this.mode === 'webrtc') {
                    this._badgeEl.textContent = 'WebRTC ▾';
                } else if (this.mode === 'flv') {
                    this._badgeEl.textContent = 'HTTP-FLV ▾';
                } else if (this.mode === 'hls') {
                    this._badgeEl.textContent = 'HLS ▾';
                } else {
                    this._badgeWrap.style.display = 'none';
                    return;
                }
                this._badgeWrap.style.display = 'inline-block';
                if (this._menuOpen) {
                    this._renderTransportMenu();
                }
                this._showBadgeTemporarily(this.state !== 'paused');
            } else {
                this._hideBadgeVisual();
                this._badgeWrap.style.display = 'none';
            }
        }

        _sendDeleteBeacon() {
            if (!this.whepLocation) return;
            var loc = this.whepLocation;
            this.whepLocation = null;
            try {
                fetch(loc, { method: 'DELETE', keepalive: true }).catch(() => {});
            } catch (e) {
                // Ignore unload errors
            }
        }

        _attemptPlay() {
            if (!this.video || !this.options.autoplay) return;

            if (this.options.muted) {
                this.video.muted = true;
            } else {
                var cookieVol = getVolumeCookie();
                if (cookieVol !== null) {
                    this.video.volume = cookieVol;
                }
            }

            var playPromise = this.video.play();
            if (playPromise && typeof playPromise.catch === 'function') {
                playPromise.catch((err) => {
                    if (err && err.name === 'NotAllowedError') {
                        this.video.muted = true;
                        this._showUnmuteOverlay();
                        this.video.play().catch(() => {});
                    }
                });
            }
        }

        async start() {
            if (this._starting || !this.video) return;
            if (this.options.preferWebRTC && !this._whepCodecUnsupported && this.options.whepUrl && typeof window.RTCPeerConnection === 'function') {
                await this.startWhep();
            } else if (this.options.flvUrl && typeof window.mpegts !== 'undefined' && window.mpegts.isSupported()) {
                this.startFlv();
            } else if (this.options.hlsUrl) {
                this.startHls();
            }
        }

        async switchMode(targetMode) {
            if (targetMode === 'flv' && this.options.flvUrl && typeof window.mpegts !== 'undefined' && window.mpegts.isSupported()) {
                this.options.preferWebRTC = false;
                this.startFlv();
            } else if (targetMode === 'hls' && this.options.hlsUrl) {
                this.options.preferWebRTC = false;
                this.startHls();
            } else if (targetMode === 'webrtc' && this.options.whepUrl) {
                this.options.preferWebRTC = true;
                this._whepCodecUnsupported = false;
                await this.startWhep();
            }
        }

        async startWhep() {
            if (this._starting || !this.video || !this.options.whepUrl) return;
            this._starting = true;
            this._cleanupMedia();
            this._setState('connecting', 'webrtc');

            try {
                var iceServers = Array.isArray(this.options.iceServers) ? this.options.iceServers : [];
                var pc = new RTCPeerConnection({ iceServers: iceServers });
                this.pc = pc;

                pc.addTransceiver('video', { direction: 'recvonly' });
                pc.addTransceiver('audio', { direction: 'recvonly' });

                var remoteStream = new MediaStream();
                this.video.srcObject = remoteStream;

                pc.ontrack = (ev) => {
                    if (this.pc !== pc) return;
                    remoteStream.addTrack(ev.track);
                    this._attemptPlay();
                };

                var connected = false;
                this.iceTimer = setTimeout(() => {
                    if (!connected && this.pc === pc) {
                        console.warn('OSPWebRTCPlayer: ICE connection timed out, falling back to HLS.');
                        this._starting = false;
                        this._fallbackToHls();
                    }
                }, this.options.iceTimeoutMs);

                pc.oniceconnectionstatechange = () => {
                    if (this.pc !== pc) return;
                    var ist = pc.iceConnectionState;
                    if (ist === 'connected' || ist === 'completed') {
                        var wasConnected = connected;
                        connected = true;
                        if (this.iceTimer) { clearTimeout(this.iceTimer); this.iceTimer = null; }
                        if (this.disconnectTimer) { clearTimeout(this.disconnectTimer); this.disconnectTimer = null; }
                        this._setState('playing', 'webrtc');
                        if (!wasConnected) {
                            this._scheduleVideoCheck(pc);
                        }
                    } else if (ist === 'failed') {
                        if (this.iceTimer) { clearTimeout(this.iceTimer); this.iceTimer = null; }
                        if (!connected) {
                            console.warn('OSPWebRTCPlayer: ICE failed before connect, falling back to HLS.');
                            this._fallbackToHls();
                        } else {
                            this._setState('error', 'webrtc');
                        }
                    } else if (ist === 'disconnected') {
                        if (this.disconnectTimer) clearTimeout(this.disconnectTimer);
                        this.disconnectTimer = setTimeout(() => {
                            if (this.pc === pc && (pc.iceConnectionState === 'disconnected' || pc.iceConnectionState === 'failed')) {
                                this._setState('error', 'webrtc');
                            }
                        }, 3000);
                    }
                };

                var offer = await pc.createOffer();
                await pc.setLocalDescription(offer);

                var resp = await fetch(this.options.whepUrl, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/sdp' },
                    body: offer.sdp,
                    redirect: 'follow'
                });

                if (this.pc !== pc) {
                    this._starting = false;
                    return;
                }

                if (!resp.ok) {
                    var status = resp.status;
                    console.warn('OSPWebRTCPlayer: WHEP POST failed with HTTP ' + status);
                    this._starting = false;
                    // Fallback to HLS on codec mismatch (406), server errors, or unavailable WHEP
                    if (status === 406) {
                        this._whepCodecUnsupported = true;
                        console.warn('OSPWebRTCPlayer: Browser WebRTC does not support active stream video codec (HTTP 406); falling back to HTTP-FLV/HLS.');
                        this._fallbackToHls();
                    } else if (status >= 500 || status === 404) {
                        this._fallbackToHls();
                    } else {
                        this._cleanupMedia();
                        this._setState('error', null);
                    }
                    return;
                }

                var locHeader = resp.headers.get('Location');
                if (locHeader) {
                    try {
                        var baseUrl = new URL(resp.url || window.location.href);
                        var resolvedLoc = new URL(locHeader, baseUrl);
                        if (resolvedLoc.origin === baseUrl.origin) {
                            this.whepLocation = resolvedLoc.href;
                        } else {
                            console.warn('OSPWebRTCPlayer: Ignoring cross-origin WHEP Location header:', resolvedLoc.origin);
                        }
                    } catch (e) {
                        this.whepLocation = null;
                    }
                }

                var answerSdp = await resp.text();
                var rtpmaps = answerSdp.match(/a=rtpmap:\d+\s+[^\r\n]+/g);
                if (rtpmaps) {
                    console.info('OSPWebRTCPlayer: Negotiated WHEP codecs:', rtpmaps.join(', '));
                }
                if (this.pc !== pc) {
                    this._starting = false;
                    return;
                }
                await pc.setRemoteDescription({ type: 'answer', sdp: answerSdp });
            } catch (err) {
                console.warn('OSPWebRTCPlayer: WHEP error, falling back to HLS:', err);
                this._starting = false;
                this._fallbackToHls();
                return;
            }
            this._starting = false;
        }

        _scheduleVideoCheck(pc) {
            if (this.videoCheckTimer) {
                clearTimeout(this.videoCheckTimer);
                this.videoCheckTimer = null;
            }
            this.videoCheckTimer = setTimeout(async () => {
                if (this.pc !== pc || this.mode !== 'webrtc') return;
                try {
                    var stats = await pc.getStats();
                    var videoPackets = 0;
                    var videoBytes = 0;
                    var videoFrames = 0;
                    stats.forEach((report) => {
                        if (report.type === 'inbound-rtp' && report.kind === 'video') {
                            videoPackets += report.packetsReceived || 0;
                            videoBytes += report.bytesReceived || 0;
                            videoFrames += report.framesDecoded || 0;
                        }
                    });
                    if (videoBytes === 0 || videoFrames === 0) {
                        if (!this._whepVideoRetried) {
                            console.warn('OSPWebRTCPlayer: No WebRTC video frames after 4s (pkts=' + videoPackets + ', bytes=' + videoBytes + ', frames=' + videoFrames + '); re-negotiating WHEP...');
                            this._whepVideoRetried = true;
                            this.startWhep();
                        } else {
                            console.warn('OSPWebRTCPlayer: Still no WebRTC video frames after retry (pkts=' + videoPackets + ', bytes=' + videoBytes + ', frames=' + videoFrames + '); falling back to HTTP-FLV/HLS.');
                            this._whepCodecUnsupported = true;
                            this._fallbackToHls();
                        }
                    } else {
                        this._whepVideoRetried = false;
                    }
                } catch (e) {
                    // Ignore getStats errors
                }
            }, 4000);
        }

        _fallbackToHls() {
            if (this.options.flvUrl && typeof window.mpegts !== 'undefined' && window.mpegts.isSupported()) {
                this.startFlv();
            } else if (this.options.hlsUrl) {
                this.startHls();
            } else {
                this._cleanupMedia();
                this._setState('error', null);
            }
        }

        startFlv() {
            if (!this.video || !this.options.flvUrl) return;
            if (typeof window.mpegts === 'undefined' || !window.mpegts.isSupported()) {
                if (this.options.hlsUrl) {
                    this.startHls();
                } else {
                    this._setState('error', null);
                }
                return;
            }
            this._cleanupMedia();
            this._setState('connecting', 'flv');

            try {
                var flvUrl = this.options.flvUrl;
                if (flvUrl.charAt(0) === '/') {
                    flvUrl = window.location.origin + flvUrl;
                }
                var flvPlayer = window.mpegts.createPlayer(
                    { type: 'flv', isLive: true, url: flvUrl },
                    {
                        enableWorker: false,
                        enableStashBuffer: false,
                        liveBufferLatencyChasing: true
                    }
                );
                this.flvPlayer = flvPlayer;
                flvPlayer.on(window.mpegts.Events.ERROR, (errType, errDetail) => {
                    if (this.flvPlayer !== flvPlayer) return;
                    console.warn('OSPWebRTCPlayer: HTTP-FLV error (' + errType + ': ' + errDetail + '), falling back to HLS.');
                    if (this.options.hlsUrl) {
                        this.startHls();
                    } else {
                        this._setState('error', 'flv');
                    }
                });
                flvPlayer.attachMediaElement(this.video);
                flvPlayer.load();
                this._setState('playing', 'flv');
                this._attemptPlay();
            } catch (e) {
                console.warn('OSPWebRTCPlayer: HTTP-FLV init failed, falling back to HLS:', e);
                if (this.options.hlsUrl) {
                    this.startHls();
                } else {
                    this._setState('error', null);
                }
            }
        }

        startHls() {
            if (!this.video || !this.options.hlsUrl) return;
            this._cleanupMedia();
            this._setState('connecting', 'hls');

            if (typeof window.Hls !== 'undefined' && window.Hls.isSupported()) {
                var hlsConfig = {
                    enableWorker: true,
                    lowLatencyMode: true
                };
                if (this.options.hlsToken) {
                    var token = this.options.hlsToken;
                    hlsConfig.xhrSetup = function (xhr) {
                        xhr.setRequestHeader('X-Token-Session', token);
                    };
                }
                var hls = new window.Hls(hlsConfig);
                this.hls = hls;
                hls.loadSource(this.options.hlsUrl);
                hls.attachMedia(this.video);
                hls.on(window.Hls.Events.MANIFEST_PARSED, () => {
                    if (this.hls !== hls) return;
                    this._setState('playing', 'hls');
                    this._attemptPlay();
                });
                hls.on(window.Hls.Events.ERROR, (event, data) => {
                    if (this.hls !== hls) return;
                    if (data && data.fatal) {
                        this._setState('error', 'hls');
                    }
                });
            } else if (this.video.canPlayType('application/vnd.apple.mpegurl')) {
                this.video.src = this.options.hlsUrl;
                this._setState('playing', 'hls');
                this._attemptPlay();
            } else {
                this._setState('error', null);
            }
        }

        _cleanupMedia() {
            if (this.iceTimer) {
                clearTimeout(this.iceTimer);
                this.iceTimer = null;
            }
            if (this.disconnectTimer) {
                clearTimeout(this.disconnectTimer);
                this.disconnectTimer = null;
            }
            if (this.videoCheckTimer) {
                clearTimeout(this.videoCheckTimer);
                this.videoCheckTimer = null;
            }
            this._sendDeleteBeacon();
            if (this.pc) {
                try {
                    this.pc.ontrack = null;
                    this.pc.oniceconnectionstatechange = null;
                    this.pc.close();
                } catch (e) {}
                this.pc = null;
            }
            if (this.flvPlayer) {
                try {
                    this.flvPlayer.pause();
                    this.flvPlayer.unload();
                    this.flvPlayer.detachMediaElement();
                    this.flvPlayer.destroy();
                } catch (e) {}
                this.flvPlayer = null;
            }
            if (this.hls) {
                try {
                    this.hls.destroy();
                } catch (e) {}
                this.hls = null;
            }
            if (this.video) {
                try {
                    this.video.pause();
                    this.video.srcObject = null;
                    this.video.removeAttribute('src');
                    this.video.load();
                } catch (e) {}
            }
            this._hideUnmuteOverlay();
        }

        stop() {
            this._starting = false;
            this._whepCodecUnsupported = false;
            this._whepVideoRetried = false;
            this._cleanupMedia();
            this._setState('idle', null);
        }

        play() {
            if (this.state === 'idle' || this.state === 'error') {
                return this.start();
            }
            if (this.video) {
                return this.video.play().catch(() => {});
            }
        }

        pause() {
            if (this.video) {
                this.video.pause();
            }
        }

        paused() {
            return this.video ? this.video.paused : true;
        }

        getState() {
            return this.state;
        }

        getMode() {
            return this.mode;
        }

        getVolume() {
            return this.video ? this.video.volume : 1;
        }

        setVolume(val) {
            if (!this.video) return;
            var v = Math.min(1, Math.max(0, parseFloat(val)));
            if (!isNaN(v)) {
                this.video.volume = v;
                if (v > 0 && this.video.muted) {
                    this.video.muted = false;
                }
            }
        }

        toggleMute() {
            if (!this.video) return;
            this.video.muted = !this.video.muted;
            if (!this.video.muted) {
                this._hideUnmuteOverlay();
            }
        }

        isFullscreen() {
            return !!(document.fullscreenElement || document.webkitFullscreenElement);
        }

        toggleFullscreen() {
            if (!this.video) return;
            var target = this.video.parentElement || this.video;
            if (this.isFullscreen()) {
                if (document.exitFullscreen) {
                    document.exitFullscreen();
                } else if (document.webkitExitFullscreen) {
                    document.webkitExitFullscreen();
                }
            } else {
                if (target.requestFullscreen) {
                    target.requestFullscreen();
                } else if (target.webkitRequestFullscreen) {
                    target.webkitRequestFullscreen();
                } else if (this.video.webkitEnterFullscreen) {
                    this.video.webkitEnterFullscreen();
                }
            }
        }
    }

    window.OSPWebRTCPlayer = OSPWebRTCPlayer;
})(window);
