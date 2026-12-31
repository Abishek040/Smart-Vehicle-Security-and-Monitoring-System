"""Owner authentication routes (HTML login/logout + JSON API)."""

from flask import (
    Blueprint,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from backend.extensions import db, limiter
from backend.models.user import User
from backend.utils.security import hash_password, login_required_api, verify_password
from backend.utils.validators import is_valid_email, utc_now

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=["GET", "POST"])
@limiter.limit("30 per minute")
def login_page():
    if session.get("user_id") and request.method == "GET":
        return redirect(url_for("dashboard.overview_page"))

    has_users = User.query.count() > 0

    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        user = User.query.filter(
            (User.username == username) | (User.email == username)
        ).first()

        if not user or not user.is_active or not verify_password(user.password_hash, password):
            flash("Invalid username or password.", "danger")
            return render_template("login.html", has_users=has_users), 401

        session.clear()
        session["user_id"] = user.id
        session["username"] = user.username
        session["full_name"] = user.full_name
        session["role"] = user.role
        session.permanent = True

        user.last_login_at = utc_now()
        db.session.commit()

        next_url = request.args.get("next") or ""
        if not next_url.startswith("/") or next_url.startswith("//") or "\\" in next_url:
            next_url = url_for("dashboard.overview_page")
        return redirect(next_url)

    return render_template(
        "login.html",
        has_users=has_users,
        system_mode=current_app.config.get("SYSTEM_MODE", "SIMULATION"),
    )


@auth_bp.route("/logout", methods=["GET", "POST"])
def logout_page():
    session.clear()
    flash("You have been signed out.", "info")
    return redirect(url_for("auth.login_page"))


@auth_bp.route("/api/auth/login", methods=["POST"])
@limiter.limit("20 per minute")
def api_login():
    data = request.get_json(silent=True) or {}
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))
    user = User.query.filter(
        (User.username == username) | (User.email == username)
    ).first()
    if not user or not user.is_active or not verify_password(user.password_hash, password):
        return jsonify({"ok": False, "error": "Invalid credentials."}), 401

    session.clear()
    session["user_id"] = user.id
    session["username"] = user.username
    session["full_name"] = user.full_name
    session["role"] = user.role
    session.permanent = True
    user.last_login_at = utc_now()
    db.session.commit()
    return jsonify({"ok": True, "user": user.to_dict()})


@auth_bp.route("/api/auth/logout", methods=["POST"])
def api_logout():
    session.clear()
    return jsonify({"ok": True, "message": "Signed out."})


@auth_bp.route("/api/auth/me", methods=["GET"])
@login_required_api
def api_me():
    user = db.session.get(User, session["user_id"])
    if not user:
        session.clear()
        return jsonify({"ok": False, "error": "Session expired."}), 401
    return jsonify({"ok": True, "user": user.to_dict()})


@auth_bp.route("/api/auth/setup-first-owner", methods=["POST"])
@limiter.limit("10 per minute")
def api_setup_first_owner():
    """Bootstrap the initial owner account ONLY when zero users exist."""
    if User.query.count() > 0:
        return (
            jsonify({"ok": False, "error": "Owner account already exists."}),
            403,
        )
    data = request.get_json(silent=True) or {}
    username = str(data.get("username", "")).strip()
    email = str(data.get("email", "")).strip()
    full_name = str(data.get("full_name", "Fleet Owner")).strip() or "Fleet Owner"
    password = str(data.get("password", ""))

    if len(username) < 3:
        return jsonify({"ok": False, "error": "Username must be at least 3 characters."}), 400
    if not email or not is_valid_email(email):
        return jsonify({"ok": False, "error": "Valid email address is required."}), 400
    if len(password) < 8:
        return jsonify({"ok": False, "error": "Password must be at least 8 characters."}), 400

    user = User(
        username=username,
        email=email,
        full_name=full_name,
        password_hash=hash_password(password),
        role="OWNER",
        is_active=True,
    )
    db.session.add(user)
    db.session.commit()
    return jsonify({"ok": True, "user": user.to_dict()}), 201
