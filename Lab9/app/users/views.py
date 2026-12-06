from flask import (
    request,
    render_template,
    redirect,
    url_for,
    session,
    flash,
    make_response,
)
from flask_login import login_user, logout_user, login_required, current_user
from sqlalchemy import or_
from app import db
from . import users_bp
from .models import User
from .forms import RegistrationForm, LoginForm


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
    return render_template("users/account.html", user=current_user)


@users_bp.route("/list")
@users_bp.route("/")
@login_required
def users_list():
    users = db.session.scalars(db.select(User).order_by(User.id)).all()
    return render_template("users/users_list.html", users=users)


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
