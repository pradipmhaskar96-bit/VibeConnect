import eventlet
eventlet.monkey_patch()

import os
from flask import Flask, send_from_directory, request
from flask_socketio import SocketIO, emit

app = Flask(__name__, static_folder="public")
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="eventlet")

waiting_queue = []
pairs = {}
profiles = {}

@app.route("/")
def index():
    return send_from_directory("public", "index.html")

def cleanup_user(sid):
    if sid in waiting_queue:
        waiting_queue.remove(sid)
    partner = pairs.pop(sid, None)
    if partner:
        pairs.pop(partner, None)
        emit("partner-disconnected", to=partner)

def is_compatible(p1, p2):
    g1, pref1 = p1.get("gender", "Male"), p1.get("pref", "All")
    g2, pref2 = p2.get("gender", "Male"), p2.get("pref", "All")
    ok1 = (pref1 == "All") or (pref1 == g2)
    ok2 = (pref2 == "All") or (pref2 == g1)
    return ok1 and ok2

@socketio.on("connect")
def on_connect():
    emit("online-count", len(socketio.server.eio.sockets), broadcast=True)

@socketio.on("register-profile")
def on_register(data):
    profiles[request.sid] = {
        "name": str(data.get("name", "Guest"))[:25],
        "city": str(data.get("city", "India"))[:25],
        "gender": str(data.get("gender", "Male"))[:15],
        "pref": str(data.get("pref", "All"))[:15]
    }

@socketio.on("find-match")
def on_find():
    sid = request.sid
    cleanup_user(sid)
    p1 = profiles.get(sid, {"name": "User", "city": "India", "gender": "Male", "pref": "All"})
    matched_partner = None
    for candidate in list(waiting_queue):
        if candidate != sid:
            p2 = profiles.get(candidate, {"name": "User", "city": "India", "gender": "Male", "pref": "All"})
            if is_compatible(p1, p2):
                matched_partner = candidate
                break
    if matched_partner:
        waiting_queue.remove(matched_partner)
        pairs[sid] = matched_partner
        pairs[matched_partner] = sid
        p2 = profiles.get(matched_partner)
        emit("match-found", {"initiator": True, "partner": p2}, to=sid)
        emit("match-found", {"initiator": False, "partner": p1}, to=matched_partner)
    else:
        if sid not in waiting_queue:
            waiting_queue.append(sid)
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

@socketio.on("send-reaction")
def on_reaction(emoji):
    partner = pairs.get(request.sid)
    if partner:
        emit("receive-reaction", str(emoji)[:10], to=partner)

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
