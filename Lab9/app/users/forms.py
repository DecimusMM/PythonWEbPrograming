from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, BooleanField, SubmitField
from wtforms.validators import DataRequired, Email, Length, EqualTo, Regexp, ValidationError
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
