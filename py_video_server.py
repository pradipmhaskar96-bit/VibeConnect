import os
from flask import Flask, send_from_directory, request
from flask_socketio import SocketIO, emit

app = Flask(__name__, static_folder="public")
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="eventlet")

waiting_queue = []
pairs = {}
user_profiles = {}

def clean_pair(sid):
    partner = pairs.pop(sid, None)
    if partner:
        pairs.pop(partner, None)
        emit("partner-left", to=partner)
    if sid in waiting_queue:
        waiting_queue.remove(sid)

@app.route("/")
def index():
    return send_from_directory("public", "index.html")

@socketio.on("connect")
def on_connect():
    emit("online-count", len(user_profiles) + 1, broadcast=True)

@socketio.on("register-profile")
def on_register(data):
    sid = request.sid
    user_profiles[sid] = {
        "name": str(data.get("name", "Guest"))[:25],
        "city": str(data.get("city", "Global"))[:25],
        "bio": str(data.get("bio", "Looking to make new friends!"))[:80]
    }
    emit("online-count", len(user_profiles), broadcast=True)

@socketio.on("find-match")
def on_find():
    sid = request.sid
    clean_pair(sid)
    while waiting_queue:
        candidate = waiting_queue.pop(0)
        if candidate != sid and candidate in user_profiles:
            pairs[sid] = candidate
            pairs[candidate] = sid
            p1 = user_profiles.get(sid, {"name": "Friend", "city": "Global", "bio": ""})
            p2 = user_profiles.get(candidate, {"name": "Friend", "city": "Global", "bio": ""})
            emit("match-found", {"initiator": True, "partner": p2}, to=sid)
            emit("match-found", {"initiator": False, "partner": p1}, to=candidate)
            return
    waiting_queue.append(sid)
    emit("waiting", to=sid)

@socketio.on("signal")
def on_signal(data):
    partner = pairs.get(request.sid)
    if partner:
        emit("signal", data, to=partner)

@socketio.on("chat-msg")
def on_chat(msg):
    partner = pairs.get(request.sid)
    if partner:
        emit("chat-msg", str(msg)[:500], to=partner)

@socketio.on("friend-req")
def on_friend_req():
    partner = pairs.get(request.sid)
    if partner:
        sender = user_profiles.get(request.sid, {"name": "User", "city": "Global"})
        emit("friend-req", sender, to=partner)

@socketio.on("friend-accept")
def on_friend_accept():
    partner = pairs.get(request.sid)
    if partner:
        accepter = user_profiles.get(request.sid, {"name": "User", "city": "Global"})
        emit("friend-accepted", accepter, to=partner)

@socketio.on("stop-match")
def on_stop():
    clean_pair(request.sid)

@socketio.on("disconnect")
def on_disconnect():
    sid = request.sid
    clean_pair(sid)
    user_profiles.pop(sid, None)
    emit("online-count", len(user_profiles), broadcast=True)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 3000))
    print(f"VibeConnect Global Server LIVE on port {port}")
    socketio.run(app, host="0.0.0.0", port=port, allow_unsafe_werkzeug=True)
