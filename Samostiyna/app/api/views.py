from flask import jsonify, request, url_for
from flask_login import login_required, current_user
from sqlalchemy import func
from sqlalchemy.orm import joinedload, selectinload
from app import db
from app.notifications import notify_user
from app.posts.models import Post, Tag, Comment, post_likes
from app.users.models import User
from . import api_bp


@api_bp.route("/posts", methods=["GET"])
def api_posts():
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 6, type=int)
    stmt = (
        db.select(Post)
        .options(
            joinedload(Post.user),
            selectinload(Post.tags),
            selectinload(Post.liked_by),
            selectinload(Post.comments),
        )
        .where(Post.is_active == True)  # noqa: E712
        .order_by(Post.posted.desc())
    )
    pagination = db.paginate(stmt, page=page, per_page=per_page, error_out=False)
    items = [
        {
            "id": p.id,
            "title": p.title,
            "category": p.category,
            "author": p.user.username if p.user else "Anonymous",
            "tags": [t.name for t in p.tags],
            "likes_count": len(p.liked_by),
            "comments_count": len(p.comments),
            "posted": p.posted.isoformat() if p.posted else None,
        }
        for p in pagination.items
    ]
    return jsonify(
        {
            "items": items,
            "page": pagination.page,
            "pages": pagination.pages,
            "total": pagination.total,
        }
    )


@api_bp.route("/posts/<int:id>/like", methods=["POST"])
@login_required
def toggle_like(id: int):
    post = db.session.get(Post, id)
    if not post:
        return jsonify({"error": "Post not found"}), 404

    if post.is_liked_by(current_user):
        post.liked_by.remove(current_user)
        liked = False
    else:
        post.liked_by.append(current_user)
        liked = True
        if post.user and post.user.id != current_user.id:
            notify_user(
                post.user,
                f"{current_user.username} вподобав вашу публікацію «{post.title}».",
                url_for("posts.detail_post", id=post.id),
            )

    db.session.commit()
    return jsonify({"status": "ok", "liked": liked, "likes_count": len(post.liked_by)})


@api_bp.route("/posts/<int:id>/bookmark", methods=["POST"])
@login_required
def toggle_bookmark(id: int):
    post = db.session.get(Post, id)
    if not post:
        return jsonify({"error": "Post not found"}), 404

    if post.is_bookmarked_by(current_user):
        post.bookmarked_by.remove(current_user)
        bookmarked = False
    else:
        post.bookmarked_by.append(current_user)
        bookmarked = True

    db.session.commit()
    return jsonify({"status": "ok", "bookmarked": bookmarked, "bookmarks_count": len(post.bookmarked_by)})


@api_bp.route("/stats", methods=["GET"])
def api_stats():
    users_count = db.session.scalar(db.select(func.count(User.id))) or 0
    posts_count = db.session.scalar(db.select(func.count(Post.id))) or 0
    comments_count = db.session.scalar(db.select(func.count(Comment.id))) or 0
    likes_count = db.session.scalar(db.select(func.count()).select_from(post_likes)) or 0
    tags = db.session.scalars(db.select(Tag).options(selectinload(Tag.posts))).all()
    top_tags = sorted(
        [{"name": t.name, "posts_count": len(t.posts)} for t in tags],
        key=lambda x: x["posts_count"],
        reverse=True,
    )[:5]
    return jsonify(
        {
            "users_count": users_count,
            "posts_count": posts_count,
            "comments_count": comments_count,
            "likes_count": likes_count,
            "top_tags": top_tags,
        }
    )
