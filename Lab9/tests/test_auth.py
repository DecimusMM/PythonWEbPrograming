import unittest
from app import create_app, db, bcrypt
from app.users.models import User


class AuthTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app("testing")
        self.client = self.app.test_client()
        with self.app.app_context():
            db.create_all()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()

    def test_register_and_login_views_load(self):
        """Views Tests: GET /users/register та /users/login повертають 200."""
        reg_resp = self.client.get("/users/register")
        self.assertEqual(reg_resp.status_code, 200)
        self.assertIn(b"Register", reg_resp.data)

        login_resp = self.client.get("/users/login")
        self.assertEqual(login_resp.status_code, 200)
        self.assertIn(b"Login", login_resp.data)

    def test_user_registration_saves_hashed_password(self):
        """Реєстрація зберігає користувача в БД з хешованим паролем Bcrypt."""
        resp = self.client.post(
            "/users/register",
            data={
                "username": "oscar_dev",
                "email": "oscar@gmail.com",
                "password": "password123",
                "confirm_password": "password123",
            },
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Account created for oscar_dev!", resp.data)

        with self.app.app_context():
            user = db.session.scalar(db.select(User).where(User.username == "oscar_dev"))
            self.assertIsNotNone(user)
            self.assertEqual(user.email, "oscar@gmail.com")
            self.assertNotEqual(user.password, "password123")
            self.assertTrue(bcrypt.check_password_hash(user.password, "password123"))

    def test_duplicate_registration_fails(self):
        """Повторна реєстрація з існуючим username/email відхиляється."""
        with self.app.app_context():
            u = User(username="existing", email="existing@example.com")
            u.set_password("secret123")
            db.session.add(u)
            db.session.commit()

        resp = self.client.post(
            "/users/register",
            data={
                "username": "existing",
                "email": "existing@example.com",
                "password": "secret123",
                "confirm_password": "secret123",
            },
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("вже існує".encode("utf-8"), resp.data)

    def test_login_account_users_list_and_logout(self):
        """Вхід, доступ до захищених маршрутів (@login_required) та вихід."""
        with self.app.app_context():
            u = User(username="yulia12", email="yulia12@gmail.com")
            u.set_password("mypassword")
            db.session.add(u)
            db.session.commit()

        # Неавторизований доступ перенаправляє на login
        unauth_acc = self.client.get("/users/account", follow_redirects=False)
        self.assertEqual(unauth_acc.status_code, 302)
        self.assertIn("/users/login", unauth_acc.headers["Location"])

        unauth_list = self.client.get("/users/list", follow_redirects=False)
        self.assertEqual(unauth_list.status_code, 302)

        # Невдалий вхід
        bad_login = self.client.post(
            "/users/login",
            data={"username": "yulia12", "password": "wrongpassword"},
            follow_redirects=True,
        )
        self.assertEqual(bad_login.status_code, 200)
        self.assertIn(b"Invalid username or password", bad_login.data)

        # Успішний вхід
        ok_login = self.client.post(
            "/users/login",
            data={"username": "yulia12", "password": "mypassword", "remember": "y"},
            follow_redirects=True,
        )
        self.assertEqual(ok_login.status_code, 200)
        self.assertIn(b"Welcome, yulia12!", ok_login.data)
        self.assertIn(b"yulia12@gmail.com", ok_login.data)

        # Доступ до списку користувачів
        users_resp = self.client.get("/users/list")
        self.assertEqual(users_resp.status_code, 200)
        self.assertIn(b"Users List (1)", users_resp.data)

        # Авторизований користувач на /users/register перенаправляється на /users/account
        reg_redir = self.client.get("/users/register", follow_redirects=False)
        self.assertEqual(reg_redir.status_code, 302)
        self.assertIn("/users/account", reg_redir.headers["Location"])

        # Вихід
        logout_resp = self.client.get("/users/logout", follow_redirects=True)
        self.assertEqual(logout_resp.status_code, 200)
        self.assertIn(b"You have successfully logged out.", logout_resp.data)

        # Після виходу /users/account знову закритий
        after_logout = self.client.get("/users/account", follow_redirects=False)
        self.assertEqual(after_logout.status_code, 302)


if __name__ == "__main__":
    unittest.main()
