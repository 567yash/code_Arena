"""CodeArena application entry point."""
import logging
import os
from flask import Flask, render_template, g, request
from flask_login import LoginManager, current_user
from flask_wtf.csrf import CSRFProtect
from config import Config
from routes.auth import User, auth_bp
from routes.pages import pages_bp
from routes.coding import coding_bp
from routes.social import social_bp
from routes.battles import battles_bp
from routes.admin import admin_bp
from services.avatar_service import avatar_url, available_avatars, user_avatar
try:
    from flask_socketio import SocketIO
    socketio = SocketIO()
except ImportError:  # Installation through requirements.txt enables realtime updates.
    socketio = None

csrf = CSRFProtect()
login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.login_message_category = "info"


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)
    csrf.init_app(app)
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        try:
            return User.get(user_id)
        except Exception:
            app.logger.exception("Could not load the signed-in user")
            return None

    @app.before_request
    def _load_current_avatar():
        """Attach the signed-in user's avatar to `g` for template rendering.

        Skips static asset requests so serving CSS/JS/images never hits MySQL.
        """
        g.current_avatar_name = None
        g.current_avatar_url = None
        if request.endpoint == "static":
            return
        if current_user.is_authenticated:
            g.current_avatar_name = user_avatar(current_user.id)
            g.current_avatar_url = avatar_url(g.current_avatar_name)

    app.jinja_env.globals["avatar_url"] = avatar_url
    app.jinja_env.globals["available_avatars"] = available_avatars
    app.jinja_env.globals["current_avatar_name"] = lambda: getattr(g, "current_avatar_name", None)

    for bp in (auth_bp, pages_bp, coding_bp, social_bp, battles_bp, admin_bp):
        app.register_blueprint(bp)
    if socketio:
        socketio.init_app(app, cors_allowed_origins=[], async_mode="threading")
        from sockets.battle_events import register
        register(socketio)

    @app.errorhandler(400)
    def bad_request(_):
        return render_template("errors/400.html"), 400

    @app.errorhandler(403)
    def forbidden(_):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(_):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def internal_error(error):
        app.logger.error("Request failed: %s", error)
        return render_template("errors/500.html"), 500

    @app.cli.command("init-db")
    def init_db_command():
        """Initialize a new CodeArena schema without dropping existing tables."""
        from services.setup_service import initialize_database
        initialize_database(app.config)
        print("CodeArena schema checked and seeded.")

    @app.cli.command("create-admin")
    def create_admin_command():
        """Interactively create an administrator; no default credentials are shipped."""
        from getpass import getpass
        from services.auth_service import register_user
        from database import execute
        name, username, email = (input("Full name: ").strip(), input("Username: ").strip(), input("Email: ").strip())
        password = getpass("Password (12+ chars): ")
        if len(password) < 12:
            raise SystemExit("Use at least 12 characters.")
        uid = register_user(name, username, email, password)
        execute("UPDATE users SET role='admin' WHERE id=%s", (uid,))
        print("Administrator account created.")

    return app


app = create_app()

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    options = {"host":"127.0.0.1", "port":int(os.getenv("PORT", "5000")), "debug":os.getenv("FLASK_DEBUG", "0") == "1"}
    if socketio:
        socketio.run(app, allow_unsafe_werkzeug=True, **options)
    else:
        app.run(**options)

