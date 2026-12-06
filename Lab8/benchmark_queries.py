"""Step 13: SQL query optimization benchmark (lazy loading vs joinedload + selectinload)."""
import os
from sqlalchemy import event, select
from sqlalchemy.orm import joinedload, selectinload
from app import create_app, db
from app.posts.models import Post


def run_benchmark(eager: bool) -> tuple[int, int, list[tuple]]:
    os.environ["FLASK_ENV"] = "development"
    app = create_app("development")
    app.config["SQLALCHEMY_ECHO"] = True

    select_count = 0
    rows = []

    with app.app_context():
        engine = db.engine

        def count_selects(conn, cursor, statement, parameters, context, executemany):
            nonlocal select_count
            if statement.lstrip().upper().startswith("SELECT"):
                select_count += 1

        event.listen(engine, "before_cursor_execute", count_selects)
        try:
            if eager:
                stmt = (
                    select(Post)
                    .options(joinedload(Post.user), selectinload(Post.tags))
                    .order_by(Post.id.desc())
                )
            else:
                stmt = select(Post).order_by(Post.id.desc())

            posts = db.session.scalars(stmt).all()
            for post in posts:
                author_name = post.user.username if post.user else "Anonymous"
                tag_names = [tag.name for tag in post.tags]
                rows.append((post.id, post.title, author_name, tag_names))
        finally:
            event.remove(engine, "before_cursor_execute", count_selects)
            db.session.remove()

    return len(rows), select_count, rows


if __name__ == "__main__":
    print("=== Варіант 1: Без .options() (Lazy Loading) ===")
    n1, s1, r1 = run_benchmark(eager=False)
    for row in r1:
        print(" ", row)
    print(f"Posts: {n1}, SELECT queries: {s1}\n")

    print("=== Варіант 2: Із joinedload(Post.user) та selectinload(Post.tags) ===")
    n2, s2, r2 = run_benchmark(eager=True)
    for row in r2:
        print(" ", row)
    print(f"Posts: {n2}, SELECT queries: {s2}")
