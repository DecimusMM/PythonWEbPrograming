import unittest
from app import create_app, db
from app.users.models import User, Notification
from app.posts.models import Post, Comment


class SocialNetworkTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app("testing")
        self.client = self.app.test_client()
        with self.app.app_context():
            db.create_all()
            u1 = User(username="alice", email="alice@ex.com", role="user")
            u1.set_password("pass123")
            u2 = User(username="bob", email="bob@ex.com", role="user")
            u2.set_password("pass123")
            adm = User(username="admin_user", email="adm@ex.com", role="admin")
            adm.set_password("pass123")
            db.session.add_all([u1, u2, adm])
            db.session.commit()
            self.u1_id, self.u2_id, self.adm_id = u1.id, u2.id, adm.id

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()

    def _login(self, username: str):
        self.client.post("/users/login", data={"username": username, "password": "pass123"})

    def test_follow_and_personalized_feed(self):
        """Підписка на автора та персоналізована стрічка /post/feed."""
        with self.app.app_context():
            p_bob = Post(title="Bob Secret Post", content="Hello from Bob", user_id=self.u2_id)
            db.session.add(p_bob)
            db.session.commit()

        self._login("alice")
        resp = self.client.post(f"/users/follow/{self.u2_id}", follow_redirects=True)
        self.assertEqual(resp.status_code, 200)

        feed_resp = self.client.get("/post/feed")
        self.assertEqual(feed_resp.status_code, 200)
        self.assertIn(b"Bob Secret Post", feed_resp.data)

    def test_comments_likes_bookmarks_and_api(self):
        """Коментарі, лайки, закладки, сповіщення та REST API."""
        with self.app.app_context():
            p = Post(title="API Post", content="**Bold** markdown", user_id=self.u2_id)
            db.session.add(p)
            db.session.commit()
            post_id = p.id

        self._login("alice")
        # Add comment
        c_resp = self.client.post(f"/post/{post_id}/comment", data={"content": "Nice post!"}, follow_redirects=True)
        self.assertEqual(c_resp.status_code, 200)
        self.assertIn(b"Nice post!", c_resp.data)
        self.assertIn(b"<strong>Bold</strong>", c_resp.data)

        # Toggle like via REST API
        like_resp = self.client.post(f"/api/posts/{post_id}/like")
        self.assertEqual(like_resp.status_code, 200)
        self.assertEqual(like_resp.get_json()["liked"], True)
        self.assertEqual(like_resp.get_json()["likes_count"], 1)

        # Toggle bookmark via REST API
        bm_resp = self.client.post(f"/api/posts/{post_id}/bookmark")
        self.assertEqual(bm_resp.status_code, 200)
        self.assertEqual(bm_resp.get_json()["bookmarked"], True)

        # Stats & paginated API
        stats_resp = self.client.get("/api/stats")
        self.assertEqual(stats_resp.status_code, 200)
        self.assertEqual(stats_resp.get_json()["likes_count"], 1)

        api_posts_resp = self.client.get("/api/posts")
        self.assertEqual(api_posts_resp.status_code, 200)
        self.assertEqual(api_posts_resp.get_json()["total"], 1)

        # Bob should have notifications
        with self.app.app_context():
            notifs = db.session.scalars(db.select(Notification).where(Notification.user_id == self.u2_id)).all()
            self.assertGreaterEqual(len(notifs), 2)

    def test_rbac_403_and_admin_dashboard(self):
        """Розмежування прав доступу (403) та адмін-панель."""
        with self.app.app_context():
            p = Post(title="Bob Post", content="Body", user_id=self.u2_id)
            db.session.add(p)
            db.session.commit()
            post_id = p.id

        self._login("alice")
        self.assertEqual(self.client.get(f"/post/{post_id}/update").status_code, 403)
        self.assertEqual(self.client.post(f"/post/{post_id}/delete").status_code, 403)
        self.assertEqual(self.client.get("/admin/").status_code, 403)

        self.client.get("/users/logout")
        self._login("admin_user")
        adm_resp = self.client.get("/admin/")
        self.assertEqual(adm_resp.status_code, 200)
        self.assertIn(b"Admin Dashboard", adm_resp.data)


if __name__ == "__main__":
    unittest.main()
