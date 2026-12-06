from datetime import datetime
from flask import render_template, request, redirect, url_for, flash, abort
from sqlalchemy.orm import joinedload, selectinload
from app import db
from . import post_bp
from .models import Post, Tag
from .forms import PostForm


@post_bp.route("", methods=["GET"])
@post_bp.route("/", methods=["GET"])
def all_posts():
    stmt = (
        db.select(Post)
        .options(joinedload(Post.user), selectinload(Post.tags))
        .where(Post.is_active == True)  # noqa: E712
        .order_by(Post.posted.desc())
    )
    posts = db.session.scalars(stmt).all()
    return render_template("posts.html", posts=posts)


@post_bp.route("/create", methods=["GET", "POST"])
@post_bp.route("/add_post", methods=["GET", "POST"])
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
        selected_tags = []
        if form.tags.data:
            selected_tags = list(
                db.session.scalars(db.select(Tag).where(Tag.id.in_(form.tags.data))).all()
            )
        new_post = Post(
            title=form.title.data.strip(),
            content=form.content.data.strip(),
            is_active=is_active_val,
            posted=form.publish_date.data or datetime.utcnow(),
            category=form.category.data or "other",
            user_id=form.author_id.data if form.author_id.data else None,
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
        .options(joinedload(Post.user), selectinload(Post.tags))
        .where(Post.id == id)
    )
    post = db.session.scalar(stmt)
    if post is None:
        abort(404)
    return render_template("detail_post.html", post=post)


@post_bp.route("/<int:id>/update", methods=["GET", "POST"])
@post_bp.route("/<int:id>/edit", methods=["GET", "POST"])
def edit_post(id: int):
    post = db.session.get(Post, id)
    if not post:
        abort(404)

    form = PostForm(obj=post)
    if request.method == "GET":
        form.publish_date.data = post.posted
        if post.user_id:
            form.author_id.data = post.user_id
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
        if form.author_id.data:
            post.user_id = form.author_id.data
        if form.tags.data is not None:
            post.tags = list(
                db.session.scalars(db.select(Tag).where(Tag.id.in_(form.tags.data))).all()
            )
        db.session.commit()
        flash("Post updated successfully! Пост оновлено!", "success")
        return redirect(url_for("posts.detail_post", id=post.id))

    return render_template("add_post.html", form=form, post=post, title="Редагувати пост")


@post_bp.route("/<int:id>/delete", methods=["GET", "POST"])
@post_bp.route("/delete/<int:id>", methods=["GET", "POST"])
def delete_post(id: int):
    post = db.session.get(Post, id)
    if not post:
        abort(404)

    if request.method == "POST":
        db.session.delete(post)
        db.session.commit()
        flash("Post deleted successfully. Пост успішно видалено.", "danger")
        return redirect(url_for("posts.all_posts"))

    return render_template("delete_confirm.html", post=post)
