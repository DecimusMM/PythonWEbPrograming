from flask_login import current_user
from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed
from wtforms import StringField, PasswordField, BooleanField, TextAreaField, SubmitField
from wtforms.validators import DataRequired, Email, Length, EqualTo, Regexp, Optional, ValidationError
from app import db
from .models import User


class RegistrationForm(FlaskForm):
    username = StringField(
        "Username",
        validators=[
            DataRequired(message="Username is required."),
            Length(min=4, max=16, message="Username must be between 4 and 16 characters."),
            Regexp(
                r"^[A-Za-z][A-Za-z0-9_.]*$",
                message="Username must have only letters, numbers, dots or underscores.",
            ),
        ],
    )
    email = StringField(
        "Email",
        validators=[
            DataRequired(message="Email is required."),
            Email(message="Invalid email address."),
        ],
    )
    password = PasswordField(
        "Password",
        validators=[
            DataRequired(message="Password is required."),
            Length(min=6, message="Password must be at least 6 characters long."),
        ],
    )
    confirm_password = PasswordField(
        "Confirm Password",
        validators=[
            DataRequired(message="Please confirm your password."),
            EqualTo("password", message="Passwords must match."),
        ],
    )
    submit = SubmitField("Register")

    def validate_username(self, username):
        user = db.session.scalar(db.select(User).where(User.username == username.data.strip()))
        if user:
            raise ValidationError(f"Користувач з таким ім'ям {username.data} вже існує.")

    def validate_email(self, email):
        user = db.session.scalar(db.select(User).where(User.email == email.data.strip()))
        if user:
            raise ValidationError(f"Користувач з таким емейлом {email.data} вже існує.")


class LoginForm(FlaskForm):
    username = StringField(
        "Username or Email",
        validators=[DataRequired(message="Enter username or email.")],
    )
    password = PasswordField(
        "Password",
        validators=[DataRequired(message="Enter password.")],
    )
    remember = BooleanField("Remember Me")
    submit = SubmitField("Login")


class EditProfileForm(FlaskForm):
    username = StringField(
        "Username",
        validators=[
            DataRequired(),
            Length(min=4, max=16),
            Regexp(r"^[A-Za-z][A-Za-z0-9_.]*$"),
        ],
    )
    email = StringField(
        "Email",
        validators=[DataRequired(), Email()],
    )
    bio = TextAreaField(
        "Bio / Про себе",
        validators=[Optional(), Length(max=500)],
        render_kw={"rows": 4},
    )
    avatar = FileField(
        "Avatar (PNG, JPG, JPEG)",
        validators=[FileAllowed(["png", "jpg", "jpeg"], "Allowed formats: PNG, JPG, JPEG.")],
    )
    submit = SubmitField("Save Profile")

    def validate_username(self, username):
        val = username.data.strip()
        if current_user.is_authenticated and val != current_user.username:
            if db.session.scalar(db.select(User).where(User.username == val)):
                raise ValidationError("Це ім'я користувача вже зайняте.")

    def validate_email(self, email):
        val = email.data.strip()
        if current_user.is_authenticated and val != current_user.email:
            if db.session.scalar(db.select(User).where(User.email == val)):
                raise ValidationError("Цей email вже використовується.")
