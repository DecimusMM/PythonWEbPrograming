import unittest
from sqlalchemy import event, select
from sqlalchemy.orm import joinedload, selectinload
from app import create_app, db
from app.users.models import User
from app.posts.models import Post, Tag


class RelationshipsTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app("testing")
        self.client = self.app.test_client()
        with self.app.app_context():
            db.create_all()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()

    def test_user_post_one_to_many(self):
        """1:N User <-> Post та каскадне видалення."""
        with self.app.app_context():
            u1 = User(username="user1", email="u1@ex.com", password="123")
            u2 = User(username="user2", email="u2@ex.com", password="456")
            db.session.add_all([u1, u2])
            db.session.commit()

            p1 = Post(title="Post U1", content="Body 1", user=u1)
            p2 = Post(title="Post U2", content="Body 2", user=u2)
            db.session.add_all([p1, p2])
            db.session.commit()

            self.assertEqual(len(u1.posts), 1)
            self.assertEqual(u2.posts[0].title, "Post U2")

            db.session.delete(u1)
            db.session.commit()
            self.assertIsNone(db.session.scalar(select(Post).where(Post.title == "Post U1")))
            self.assertIsNotNone(db.session.scalar(select(Post).where(Post.title == "Post U2")))

    def test_post_tag_many_to_many_and_form(self):
        """M:N Post <-> Tag та створення поста через форму з автором і тегами."""
        with self.app.app_context():
            u = User(username="author1", email="a1@ex.com")
            u.set_password("123")
            t1 = Tag(name="Tech")
            t2 = Tag(name="Science")
            db.session.add_all([u, t1, t2])
            db.session.commit()
            t1_id, t2_id = t1.id, t2.id

        self.client.post("/users/login", data={"username": "author1", "password": "123"})
        resp = self.client.post(
            "/post/create",
            data={
                "title": "Tagged Post",
                "content": "Content with tags",
                "category": "tech",
                "tags": [str(t1_id), str(t2_id)],
                "is_active": "y",
            },
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"author1", resp.data)
        self.assertIn(b"Tech", resp.data)
        self.assertIn(b"Science", resp.data)

    def test_eager_loading_reduces_queries(self):
        """Перевірка зменшення кількості SELECT з joinedload та selectinload."""
        with self.app.app_context():
            u1 = User(username="a1", email="a1@ex.com", password="123")
            u2 = User(username="a2", email="a2@ex.com", password="123")
            t1 = Tag(name="T1")
            t2 = Tag(name="T2")
            db.session.add_all([u1, u2, t1, t2])
            for i in range(5):
                p = Post(title=f"P{i}", content=f"C{i}", user=u1 if i % 2 == 0 else u2)
                p.tags.extend([t1, t2])
                db.session.add(p)
            db.session.commit()
            db.session.expunge_all()

            eager_selects = 0

            def count_sql(conn, cursor, statement, parameters, context, executemany):
                nonlocal eager_selects
                if statement.lstrip().upper().startswith("SELECT"):
                    eager_selects += 1

            event.listen(db.engine, "before_cursor_execute", count_sql)
            try:
                posts = db.session.scalars(
                    select(Post)
                    .options(joinedload(Post.user), selectinload(Post.tags))
                    .order_by(Post.id.desc())
                ).all()
                for p in posts:
                    _ = p.user.username
                    _ = [t.name for t in p.tags]
            finally:
                event.remove(db.engine, "before_cursor_execute", count_sql)

            self.assertEqual(len(posts), 5)
            self.assertEqual(eager_selects, 2)


if __name__ == "__main__":
    unittest.main()
