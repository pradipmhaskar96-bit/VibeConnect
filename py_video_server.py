import eventlet
eventlet.monkey_patch()

import os
from flask import Flask, send_from_directory, request
from flask_socketio import SocketIO, emit

app = Flask(__name__, static_folder="public")
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="eventlet")

waiting_user = None
pairs = {}
profiles = {}

@app.route("/")
def index():
    return send_from_directory("public", "index.html")

def cleanup_user(sid):
    global waiting_user
    if waiting_user == sid:
        waiting_user = None
    partner = pairs.pop(sid, None)
    if partner:
        pairs.pop(partner, None)
        emit("partner-disconnected", to=partner)

@socketio.on("connect")
def on_connect():
    emit("online-count", len(socketio.server.eio.sockets), broadcast=True)

@socketio.on("register-profile")
def on_register(data):
    profiles[request.sid] = {
        "name": str(data.get("name", "Guest"))[:25],
        "city": str(data.get("city", "Global"))[:25],
        "bio": str(data.get("bio", ""))[:80]
    }

@socketio.on("find-match")
def on_find():
    global waiting_user
    sid = request.sid
    cleanup_user(sid)
    if waiting_user and waiting_user != sid:
        partner = waiting_user
        waiting_user = None
        pairs[sid] = partner
        pairs[partner] = sid
        p1 = profiles.get(sid, {"name": "User", "city": "Global", "bio": ""})
        p2 = profiles.get(partner, {"name": "User", "city": "Global", "bio": ""})
        emit("match-found", {"initiator": True, "partner": p2}, to=sid)
        emit("match-found", {"initiator": False, "partner": p1}, to=partner)
    else:
        waiting_user = sid
        emit("waiting", to=sid)

@socketio.on("offer")
def on_offer(offer):
    partner = pairs.get(request.sid)
    if partner:
        emit("offer", offer, to=partner)

@socketio.on("answer")
def on_answer(answer):
    partner = pairs.get(request.sid)
    if partner:
        emit("answer", answer, to=partner)

@socketio.on("ice-candidate")
def on_ice(cand):
    partner = pairs.get(request.sid)
    if partner:
        emit("ice-candidate", cand, to=partner)

@socketio.on("chat-message")
def on_chat(msg):
    partner = pairs.get(request.sid)
    if partner:
        emit("chat-message", str(msg)[:500], to=partner)

@socketio.on("stop-match")
def on_stop():
    cleanup_user(request.sid)

@socketio.on("disconnect")
def on_disconnect():
    sid = request.sid
    cleanup_user(sid)
    profiles.pop(sid, None)
    emit("online-count", max(0, len(socketio.server.eio.sockets) - 1), broadcast=True)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 3000))
    socketio.run(app, host="0.0.0.0", port=port)
