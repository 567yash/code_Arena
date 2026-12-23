"""Authenticated Socket.IO updates. REST polling remains available as reconnect recovery."""
from flask_login import current_user
from flask_socketio import join_room, emit
from services.battle_service import room_state, ready

def register(socketio):
    @socketio.on("subscribe_battle")
    def subscribe(data):
        if not current_user.is_authenticated:
            return {"ok":False,"error":"Sign in required."}
        code=str((data or {}).get("room_code", "")).upper()
        try:
            state=room_state(code,int(current_user.id))
            join_room("battle:"+code)
            emit("battle_state",state)
            return {"ok":True}
        except Exception as exc:
            return {"ok":False,"error":str(exc)}

    @socketio.on("battle_ready")
    def battle_ready_event(data):
        if not current_user.is_authenticated: return {"ok":False}
        code=str((data or {}).get("room_code", "")).upper()
        try:
            started=ready(int(current_user.id),code)
            emit("battle_changed",{"room_code":code,"started":started},room="battle:"+code)
            return {"ok":True,"started":started}
        except Exception as exc: return {"ok":False,"error":str(exc)}

