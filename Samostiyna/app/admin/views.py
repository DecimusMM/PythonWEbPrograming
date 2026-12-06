from functools import wraps
from flask import abort, flash, redirect, render_template, url_for
from flask_login import current_user, login_required
from sqlalchemy import func
from sqlalchemy.orm import joinedload
from app import db
from app.posts.models import Post, Comment, post_likes
from app.users.models import User
from . import admin_bp


def admin_required(f):
    @wraps(f)
    @login_required
    def decorated(*args, **kwargs):
        if not current_user.is_admin:
            abort(403)
        return f(*args, **kwargs)
    return decorated


@admin_bp.route("/")
@admin_required
def dashboard():
    users = db.session.scalars(db.select(User).order_by(User.id)).all()
    posts = db.session.scalars(
        db.select(Post).options(joinedload(Post.user)).order_by(Post.posted.desc())
    ).all()
    comments = db.session.scalars(
        db.select(Comment).options(joinedload(Comment.user), joinedload(Comment.post)).order_by(Comment.created_at.desc())
    ).all()
    likes_count = db.session.scalar(db.select(func.count()).select_from(post_likes)) or 0

    return render_template(
        "admin/dashboard.html",
        users=users,
        posts=posts,
        comments=comments,
        likes_count=likes_count,
    )


@admin_bp.route("/users/<int:user_id>/toggle-role", methods=["POST"])
@admin_required
def toggle_user_role(user_id: int):
    user = db.session.get(User, user_id)
    if not user:
        abort(404)
    if user.id == current_user.id:
        flash("Ви не можете змінити власну роль.", "warning")
    else:
        user.role = "admin" if user.role != "admin" else "user"
        db.session.commit()
        flash(f"Роль користувача {user.username} змінено на '{user.role}'.", "success")
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/posts/<int:post_id>/toggle-active", methods=["POST"])
@admin_required
def toggle_post_active(post_id: int):
    post = db.session.get(Post, post_id)
    if not post:
        abort(404)
    post.is_active = not post.is_active
    db.session.commit()
    flash(f"Статус публікації «{post.title}» оновлено.", "info")
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/posts/<int:post_id>/delete", methods=["POST"])
@admin_required
def delete_post(post_id: int):
    post = db.session.get(Post, post_id)
    if not post:
        abort(404)
    db.session.delete(post)
    db.session.commit()
    flash("Публікацію видалено адміністратором.", "danger")
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/comments/<int:comment_id>/delete", methods=["POST"])
@admin_required
def delete_comment(comment_id: int):
    comment = db.session.get(Comment, comment_id)
    if not comment:
        abort(404)
    db.session.delete(comment)
    db.session.commit()
    flash("Коментар видалено адміністратором.", "danger")
    return redirect(url_for("admin.dashboard"))
