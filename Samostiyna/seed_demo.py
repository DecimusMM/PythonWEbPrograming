"""Seed rich demo data for Flask Social Network (Samostiyna)."""
from datetime import datetime, timedelta
from app import create_app, db
from app.users.models import User, Notification
from app.posts.models import Post, Tag, Comment


def seed():
    app = create_app("development")
    with app.app_context():
        # Ensure maksym is admin and add rich bio
        maksym = db.session.scalar(db.select(User).where(User.username == "maksym"))
        if not maksym:
            maksym = User(username="maksym", email="maksym@gmail.com", role="admin")
            maksym.set_password("secret123")
            db.session.add(maksym)
        maksym.role = "admin"
        maksym.bio = "Python/Flask developer & administrator. Розробник підсумкового проєкту."

        user1 = db.session.scalar(db.select(User).where(User.username == "user1"))
        if user1:
            user1.bio = "Backend-ентузіаст. Пишу про SQLAlchemy, ORM та архітектуру."

        user2 = db.session.scalar(db.select(User).where(User.username == "user2"))
        if user2:
            user2.bio = "UI/UX дизайнер та фронтенд-розробник."

        olena = db.session.scalar(db.select(User).where(User.username == "olena_dev"))
        if not olena:
            olena = User(
                username="olena_dev",
                email="olena@example.com",
                bio="Data Engineer. Досліджую REST API, Docker та тестування.",
                role="user",
            )
            olena.set_password("password123")
            db.session.add(olena)

        db.session.commit()

        # Follow relationships
        maksym.follow(user1)
        maksym.follow(olena)
        user1.follow(maksym)
        user2.follow(maksym)
        olena.follow(maksym)
        db.session.commit()

        # Tags
        tag_names = ["Python", "Flask", "Tech", "Science", "Art", "SQLAlchemy", "REST_API"]
        tags_map = {}
        for name in tag_names:
            t = db.session.scalar(db.select(Tag).where(Tag.name == name))
            if not t:
                t = Tag(name=name)
                db.session.add(t)
                db.session.flush()
            tags_map[name] = t
        db.session.commit()

        # Add extra posts so there are 8+ posts (2 pages of pagination)
        extra_posts = [
            (
                "Flask Social Network: Архітектура проєкту",
                "У цьому пості розглянемо **модульну архітектуру** проєкту:\n\n- `users` — профілі, підписки та сповіщення\n- `posts` — стрічка, коментарі та Markdown\n- `api` — REST JSON endpoints для лайків і закладок\n- `admin` — модерація контенту",
                "publication",
                maksym,
                ["Flask", "Python", "Tech"],
            ),
            (
                "Асинхронні лайки через Fetch API",
                "Використання `fetch()` дозволяє оновлювати стан кнопки вподобання **без перезавантаження сторінки** та миттєво зберігати результат у базі даних.",
                "tech",
                olena,
                ["REST_API", "Tech"],
            ),
            (
                "Захист від XSS та CSRF у Flask",
                "Усі форми захищено через `CSRFProtect`, а перед рендерингом **Markdown** виконується `html.escape()` для запобігання XSS-атакам.",
                "news",
                maksym,
                ["Flask", "SQLAlchemy"],
            ),
        ]

        now = datetime.utcnow()
        for idx, (title, content, cat, author, tlist) in enumerate(extra_posts, start=1):
            exists = db.session.scalar(db.select(Post).where(Post.title == title))
            if not exists:
                p = Post(
                    title=title,
                    content=content,
                    category=cat,
                    user=author,
                    posted=now + timedelta(minutes=idx * 5),
                    tags=[tags_map[tn] for tn in tlist],
                )
                db.session.add(p)
        db.session.commit()

        # Comments, likes, bookmarks, notifications
        first_post = db.session.scalars(db.select(Post).order_by(Post.posted.desc())).first()
        if first_post and not first_post.comments:
            c1 = Comment(content="Чудова архітектура! Дуже зручний поділ на Blueprints.", user=olena, post=first_post)
            c2 = Comment(content="Дякую! Додав також пагінацію та адмін-панель.", user=maksym, post=first_post)
            db.session.add_all([c1, c2])
            if not first_post.is_liked_by(olena):
                first_post.liked_by.append(olena)
            if not first_post.is_liked_by(user1):
                first_post.liked_by.append(user1)
            if not first_post.is_bookmarked_by(maksym):
                first_post.bookmarked_by.append(maksym)

        if not maksym.notifications:
            db.session.add(
                Notification(
                    user_id=maksym.id,
                    message="olena_dev вподобав вашу публікацію та підписався на вас.",
                    link=f"/post/{first_post.id}" if first_post else "/post",
                )
            )
        db.session.commit()
        print("Demo seed complete!")


if __name__ == "__main__":
    seed()
