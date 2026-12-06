import os
import uuid
from datetime import datetime
from PIL import Image
from flask import render_template, request, redirect, url_for, flash, abort
from flask_login import login_required, current_user
from sqlalchemy import or_
from sqlalchemy.orm import joinedload, selectinload
from werkzeug.utils import secure_filename
from app import db
from app.notifications import notify_user
from . import post_bp
from .models import Post, Tag, Comment
from .forms import PostForm, CommentForm, CATEGORIES


def _save_post_image(file_storage) -> str:
    if not file_storage or not getattr(file_storage, "filename", ""):
        return ""
    filename = secure_filename(file_storage.filename)
    _, ext = os.path.splitext(filename)
    unique_name = f"{uuid.uuid4().hex}{ext.lower()}"
    upload_dir = os.path.join(post_bp.root_path, "static", "uploads")
    os.makedirs(upload_dir, exist_ok=True)
    save_path = os.path.join(upload_dir, unique_name)

    img = Image.open(file_storage.stream)
    img.thumbnail((1000, 1000))
    img.save(save_path)
    return f"uploads/{unique_name}"


def _resolve_tags(form: PostForm) -> list[Tag]:
    selected_tags = []
    if form.tags.data:
        selected_tags = list(
            db.session.scalars(db.select(Tag).where(Tag.id.in_(form.tags.data))).all()
        )
    if form.new_tags.data:
        raw_names = [t.strip() for t in form.new_tags.data.split(",") if t.strip()]
        existing_ids = {t.id for t in selected_tags}
        for name in raw_names:
            tag = db.session.scalar(db.select(Tag).where(Tag.name.ilike(name)))
            if not tag:
                tag = Tag(name=name[:64])
                db.session.add(tag)
                db.session.flush()
            if tag.id not in existing_ids:
                selected_tags.append(tag)
                existing_ids.add(tag.id)
    return selected_tags


@post_bp.route("", methods=["GET"])
@post_bp.route("/", methods=["GET"])
def all_posts():
    q = request.args.get("q", "").strip()
    tag_name = request.args.get("tag", "").strip()
    category = request.args.get("category", "").strip()
    page = request.args.get("page", 1, type=int)

    stmt = (
        db.select(Post)
        .options(
            joinedload(Post.user),
            selectinload(Post.tags),
            selectinload(Post.liked_by),
            selectinload(Post.comments),
        )
        .where(Post.is_active == True)  # noqa: E712
    )

    if q:
        stmt = stmt.where(or_(Post.title.ilike(f"%{q}%"), Post.content.ilike(f"%{q}%")))
    if category:
        stmt = stmt.where(Post.category == category)
    if tag_name:
        stmt = stmt.join(Post.tags).where(Tag.name == tag_name)

    stmt = stmt.order_by(Post.posted.desc())
    pagination = db.paginate(stmt, page=page, per_page=6, error_out=False)
    all_tags = db.session.scalars(db.select(Tag).order_by(Tag.name)).all()

    return render_template(
        "posts.html",
        posts=pagination.items,
        pagination=pagination,
        q=q,
        selected_tag=tag_name,
        selected_category=category,
        all_tags=all_tags,
        categories=CATEGORIES,
        feed_mode=False,
    )


@post_bp.route("/feed", methods=["GET"])
@login_required
def personal_feed():
    page = request.args.get("page", 1, type=int)
    followed_ids = [u.id for u in current_user.following] + [current_user.id]

    stmt = (
        db.select(Post)
        .options(
            joinedload(Post.user),
            selectinload(Post.tags),
            selectinload(Post.liked_by),
            selectinload(Post.comments),
        )
        .where(Post.is_active == True, Post.user_id.in_(followed_ids))  # noqa: E712
        .order_by(Post.posted.desc())
    )
    pagination = db.paginate(stmt, page=page, per_page=6, error_out=False)
    all_tags = db.session.scalars(db.select(Tag).order_by(Tag.name)).all()

    return render_template(
        "posts.html",
        posts=pagination.items,
        pagination=pagination,
        q="",
        selected_tag="",
        selected_category="",
        all_tags=all_tags,
        categories=CATEGORIES,
        feed_mode=True,
    )


@post_bp.route("/create", methods=["GET", "POST"])
@post_bp.route("/add_post", methods=["GET", "POST"])
@login_required
def create_post():
    form = PostForm()
    if request.method == "POST":
        if not form.content.data and request.form.get("text"):
            form.content.data = request.form.get("text")

    if form.validate_on_submit():
        is_active_val = (
            bool(form.is_active.data)
            if ("is_active" in request.form or "submit" in request.form)
            else True
        )
        image_path = _save_post_image(form.image.data)
        selected_tags = _resolve_tags(form)

        new_post = Post(
            title=form.title.data.strip(),
            content=form.content.data.strip(),
            is_active=is_active_val,
            posted=form.publish_date.data or datetime.utcnow(),
            category=form.category.data or "other",
            user_id=current_user.id,
            image=image_path,
            tags=selected_tags,
        )
        db.session.add(new_post)
        db.session.commit()
        flash("Post added successfully", "success")
        return redirect(url_for("posts.all_posts"))
    elif request.method == "POST":
        flash("Enter the correct data in the form!", "danger")

    return render_template("add_post.html", form=form, title="Create a New Post")


@post_bp.route("/<int:id>", methods=["GET"])
def detail_post(id: int):
    stmt = (
        db.select(Post)
        .options(
            joinedload(Post.user),
            selectinload(Post.tags),
            selectinload(Post.liked_by),
            selectinload(Post.bookmarked_by),
            selectinload(Post.comments).joinedload(Comment.user),
        )
        .where(Post.id == id)
    )
    post = db.session.scalar(stmt)
    if post is None:
        abort(404)
    comment_form = CommentForm()
    return render_template("detail_post.html", post=post, comment_form=comment_form)


@post_bp.route("/<int:id>/update", methods=["GET", "POST"])
@post_bp.route("/<int:id>/edit", methods=["GET", "POST"])
@login_required
def edit_post(id: int):
    post = db.session.get(Post, id)
    if not post:
        abort(404)
    if post.user_id != current_user.id and not current_user.is_admin:
        abort(403)

    form = PostForm(obj=post)
    if request.method == "GET":
        form.publish_date.data = post.posted
        form.tags.data = [t.id for t in post.tags]
    elif request.method == "POST":
        if not form.content.data and request.form.get("text"):
            form.content.data = request.form.get("text")

    if form.validate_on_submit():
        is_active_val = (
            bool(form.is_active.data)
            if ("is_active" in request.form or "submit" in request.form)
            else post.is_active
        )
        post.title = form.title.data.strip()
        post.content = form.content.data.strip()
        post.is_active = is_active_val
        if form.publish_date.data:
            post.posted = form.publish_date.data
        if form.category.data:
            post.category = form.category.data
        if form.image.data and getattr(form.image.data, "filename", ""):
            post.image = _save_post_image(form.image.data)
        post.tags = _resolve_tags(form)
        db.session.commit()
        flash("Post updated successfully! Пост оновлено!", "success")
        return redirect(url_for("posts.detail_post", id=post.id))

    return render_template("add_post.html", form=form, post=post, title="Редагувати пост")


@post_bp.route("/<int:id>/delete", methods=["GET", "POST"])
@post_bp.route("/delete/<int:id>", methods=["GET", "POST"])
@login_required
def delete_post(id: int):
    post = db.session.get(Post, id)
    if not post:
        abort(404)
    if post.user_id != current_user.id and not current_user.is_admin:
        abort(403)

    if request.method == "POST":
        db.session.delete(post)
        db.session.commit()
        flash("Post deleted successfully. Пост успішно видалено.", "danger")
        return redirect(url_for("posts.all_posts"))

    return render_template("delete_confirm.html", post=post)


@post_bp.route("/<int:id>/comment", methods=["POST"])
@login_required
def add_comment(id: int):
    post = db.session.get(Post, id)
    if not post:
        abort(404)

    form = CommentForm()
    if form.validate_on_submit():
        comment = Comment(
            content=form.content.data.strip(),
            user_id=current_user.id,
            post_id=post.id,
        )
        db.session.add(comment)
        if post.user and post.user.id != current_user.id:
            notify_user(
                post.user,
                f"{current_user.username} прокоментував вашу публікацію «{post.title}».",
                url_for("posts.detail_post", id=post.id),
            )
        db.session.commit()
        flash("Коментар додано!", "success")
    else:
        flash("Коментар не може бути порожнім.", "danger")
    return redirect(url_for("posts.detail_post", id=post.id))


@post_bp.route("/comment/<int:comment_id>/edit", methods=["POST"])
@login_required
def edit_comment(comment_id: int):
    comment = db.session.get(Comment, comment_id)
    if not comment:
        abort(404)
    if comment.user_id != current_user.id and not current_user.is_admin:
        abort(403)

    new_content = request.form.get("content", "").strip()
    if new_content:
        comment.content = new_content
        db.session.commit()
        flash("Коментар оновлено!", "success")
    else:
        flash("Текст коментаря не може бути порожнім.", "warning")
    return redirect(url_for("posts.detail_post", id=comment.post_id))


@post_bp.route("/comment/<int:comment_id>/delete", methods=["POST"])
@login_required
def delete_comment(comment_id: int):
    comment = db.session.get(Comment, comment_id)
    if not comment:
        abort(404)
    if comment.user_id != current_user.id and not current_user.is_admin:
        abort(403)

    post_id = comment.post_id
    db.session.delete(comment)
    db.session.commit()
    flash("Коментар видалено.", "info")
    return redirect(url_for("posts.detail_post", id=post_id))
