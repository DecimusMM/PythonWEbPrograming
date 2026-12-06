import os
import uuid
from PIL import Image
from flask import (
    request,
    render_template,
    redirect,
    url_for,
    session,
    flash,
    make_response,
    abort,
)
from flask_login import login_user, logout_user, login_required, current_user
from sqlalchemy import or_
from sqlalchemy.orm import joinedload, selectinload
from werkzeug.utils import secure_filename
from app import db
from app.notifications import notify_user
from app.posts.models import Post
from . import users_bp
from .models import User, Notification
from .forms import RegistrationForm, LoginForm, EditProfileForm


def _save_avatar(file_storage) -> str:
    if not file_storage or not getattr(file_storage, "filename", ""):
        return ""
    filename = secure_filename(file_storage.filename)
    _, ext = os.path.splitext(filename)
    unique_name = f"{uuid.uuid4().hex}{ext.lower()}"
    avatar_dir = os.path.join(users_bp.root_path, "static", "avatars")
    os.makedirs(avatar_dir, exist_ok=True)
    save_path = os.path.join(avatar_dir, unique_name)

    img = Image.open(file_storage.stream)
    img.thumbnail((256, 256))
    img.save(save_path)
    return f"avatars/{unique_name}"


@users_bp.route("/hi/<string:name>")
def greetings(name):
    name = name.upper()
    age = request.args.get("age", None, int)
    return render_template("users/hi.html", name=name, age=age)


@users_bp.route("/admin")
def admin():
    to_url = url_for("users.greetings", name="administrator", age=45, _external=True)
    return redirect(to_url)


@users_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("users.account"))

    form = RegistrationForm()
    if form.validate_on_submit():
        user = User(
            username=form.username.data.strip(),
            email=form.email.data.strip(),
        )
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()
        flash(f"Account created for {form.username.data}!", "success")
        return redirect(url_for("users.login"))
    elif request.method == "POST":
        flash("Помилка реєстрації! Перевірте введені дані.", "danger")

    return render_template("users/register.html", form=form, title="Register")


@users_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("users.account"))

    form = LoginForm()
    if form.validate_on_submit():
        identifier = form.username.data.strip()
        password = form.password.data
        user = db.session.scalar(
            db.select(User).where(or_(User.username == identifier, User.email == identifier))
        )
        if user and user.check_password(password):
            login_user(user, remember=form.remember.data)
            session["username"] = user.username
            flash("You logged in successfully!", "success")
            next_page = request.args.get("next")
            if next_page and next_page.startswith("/"):
                return redirect(next_page)
            return redirect(url_for("users.account"))
        flash("Error: Invalid username or password.", "danger")

    return render_template("users/login.html", form=form, title="Login")


@users_bp.route("/logout", methods=["GET", "POST"])
def logout():
    logout_user()
    session.pop("username", None)
    flash("You have successfully logged out.", "info")
    return redirect(url_for("users.login"))


@users_bp.route("/account")
@login_required
def account():
    user_posts = db.session.scalars(
        db.select(Post)
        .options(selectinload(Post.tags), selectinload(Post.liked_by))
        .where(Post.user_id == current_user.id)
        .order_by(Post.posted.desc())
    ).all()
    return render_template("users/account.html", user=current_user, user_posts=user_posts)


@users_bp.route("/account/edit", methods=["GET", "POST"])
@login_required
def edit_profile():
    form = EditProfileForm(obj=current_user)
    if form.validate_on_submit():
        current_user.username = form.username.data.strip()
        current_user.email = form.email.data.strip()
        current_user.bio = (form.bio.data or "").strip()
        if form.avatar.data and getattr(form.avatar.data, "filename", ""):
            current_user.avatar = _save_avatar(form.avatar.data)
        db.session.commit()
        session["username"] = current_user.username
        flash("Профіль успішно оновлено!", "success")
        return redirect(url_for("users.public_profile", username=current_user.username))
    return render_template("users/edit_profile.html", form=form)


@users_bp.route("/u/<string:username>")
def public_profile(username: str):
    user = db.session.scalar(db.select(User).where(User.username == username))
    if not user:
        abort(404)
    posts = db.session.scalars(
        db.select(Post)
        .options(selectinload(Post.tags), selectinload(Post.liked_by), selectinload(Post.comments))
        .where(Post.user_id == user.id, Post.is_active == True)  # noqa: E712
        .order_by(Post.posted.desc())
    ).all()
    total_likes = sum(len(p.liked_by) for p in posts)
    return render_template(
        "users/public_profile.html",
        profile_user=user,
        posts=posts,
        total_likes=total_likes,
    )


@users_bp.route("/follow/<int:user_id>", methods=["POST"])
@login_required
def follow_user(user_id: int):
    target = db.session.get(User, user_id)
    if not target:
        abort(404)
    if target.id == current_user.id:
        flash("Ви не можете підписатися на самого себе.", "warning")
    elif not current_user.is_following(target):
        current_user.follow(target)
        notify_user(
            target,
            f"Користувач {current_user.username} підписався на вас.",
            url_for("users.public_profile", username=current_user.username),
        )
        db.session.commit()
        flash(f"Ви підписалися на {target.username}!", "success")
    return redirect(url_for("users.public_profile", username=target.username))


@users_bp.route("/unfollow/<int:user_id>", methods=["POST"])
@login_required
def unfollow_user(user_id: int):
    target = db.session.get(User, user_id)
    if not target:
        abort(404)
    if current_user.is_following(target):
        current_user.unfollow(target)
        db.session.commit()
        flash(f"Ви відписалися від {target.username}.", "info")
    return redirect(url_for("users.public_profile", username=target.username))


@users_bp.route("/notifications")
@login_required
def notifications():
    items = db.session.scalars(
        db.select(Notification)
        .where(Notification.user_id == current_user.id)
        .order_by(Notification.created_at.desc())
    ).all()
    return render_template("users/notifications.html", notifications=items)


@users_bp.route("/notifications/read-all", methods=["POST"])
@login_required
def mark_notifications_read():
    items = db.session.scalars(
        db.select(Notification).where(Notification.user_id == current_user.id, Notification.is_read == False)  # noqa: E712
    ).all()
    for item in items:
        item.is_read = True
    db.session.commit()
    flash("Усі сповіщення позначено як прочитані.", "info")
    return redirect(url_for("users.notifications"))


@users_bp.route("/bookmarks")
@login_required
def bookmarks():
    posts = db.session.scalars(
        db.select(Post)
        .join(Post.bookmarked_by)
        .options(joinedload(Post.user), selectinload(Post.tags), selectinload(Post.liked_by))
        .where(User.id == current_user.id, Post.is_active == True)  # noqa: E712
        .order_by(Post.posted.desc())
    ).all()
    return render_template("users/bookmarks.html", posts=posts)


@users_bp.route("/list")
@users_bp.route("/")
@login_required
def users_list():
    q = request.args.get("q", "").strip()
    stmt = db.select(User).order_by(User.id)
    if q:
        stmt = stmt.where(or_(User.username.ilike(f"%{q}%"), User.email.ilike(f"%{q}%")))
    users = db.session.scalars(stmt).all()
    return render_template("users/users_list.html", users=users, q=q)


@users_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    if request.method == "POST":
        action = request.form.get("action")
        resp = make_response(redirect(url_for("users.profile")))

        if action == "add_cookie":
            key = request.form.get("cookie_key", "").strip()
            value = request.form.get("cookie_value", "").strip()
            max_age_raw = request.form.get("cookie_max_age", "").strip()
            if key:
                max_age = int(max_age_raw) if max_age_raw.isdigit() else None
                resp.set_cookie(key, value, max_age=max_age)
                flash(f"Кукі '{key}' успішно додано!", "success")
            else:
                flash("Ключ кукі не може бути порожнім.", "warning")
            return resp

        elif action == "delete_cookie":
            key = request.form.get("delete_key", "").strip()
            if key and key in request.cookies:
                resp.delete_cookie(key)
                flash(f"Кукі '{key}' успішно видалено!", "success")
            else:
                flash(f"Кукі з ключем '{key}' не знайдено.", "warning")
            return resp

        elif action == "delete_all_cookies":
            deleted_count = 0
            for key in request.cookies:
                if key != "session":
                    resp.delete_cookie(key)
                    deleted_count += 1
            flash(f"Усі кукі користувача ({deleted_count}) успішно видалено!", "info")
            return resp

    theme = request.cookies.get("theme", session.get("theme", "light"))
    return render_template(
        "users/profile.html",
        username=current_user.username,
        cookies=request.cookies,
        theme=theme,
    )


@users_bp.route("/theme/<string:theme>", methods=["GET", "POST"])
@login_required
def set_theme(theme):
    if theme not in ("light", "dark"):
        theme = "light"

    session["theme"] = theme
    resp = make_response(redirect(url_for("users.profile")))
    resp.set_cookie("theme", theme, max_age=30 * 24 * 3600)
    flash(f"Кольорову схему змінено на '{theme}'.", "info")
    return resp
