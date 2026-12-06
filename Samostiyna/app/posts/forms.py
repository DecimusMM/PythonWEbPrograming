from datetime import datetime as dt
from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed
from wtforms import (
    StringField,
    TextAreaField,
    BooleanField,
    DateTimeLocalField,
    SelectField,
    SelectMultipleField,
    SubmitField,
)
from wtforms.validators import DataRequired, Length, Optional
from app import db
from .models import Tag

CATEGORIES = [
    ("news", "News"),
    ("publication", "Publication"),
    ("tech", "Tech"),
    ("other", "Other"),
]


class PostForm(FlaskForm):
    title = StringField(
        "Title",
        validators=[DataRequired(), Length(min=2, max=150)],
    )
    content = TextAreaField(
        "Content (Markdown supported)",
        render_kw={"rows": 6, "cols": 40, "placeholder": "Підтримується форматування Markdown (**жирний**, *курсив*, `код`, списки)..."},
        validators=[DataRequired()],
    )
    is_active = BooleanField("Active Post", default=True)
    publish_date = DateTimeLocalField(
        "Publish Date",
        format="%Y-%m-%dT%H:%M",
        default=dt.now,
        validators=[Optional()],
    )
    category = SelectField(
        "Category",
        choices=CATEGORIES,
        default="news",
        validators=[Optional()],
    )
    tags = SelectMultipleField(
        "Tags",
        coerce=int,
        validators=[Optional()],
    )
    new_tags = StringField(
        "New Tags (через кому)",
        validators=[Optional(), Length(max=200)],
        render_kw={"placeholder": "flask, python, web"},
    )
    image = FileField(
        "Post Image (PNG, JPG, JPEG)",
        validators=[FileAllowed(["png", "jpg", "jpeg"], "Allowed formats: PNG, JPG, JPEG.")],
    )
    submit = SubmitField("Save Post")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        tags = db.session.scalars(db.select(Tag).order_by(Tag.id)).all()
        self.tags.choices = [(t.id, t.name) for t in tags]


class CommentForm(FlaskForm):
    content = TextAreaField(
        "Коментар",
        validators=[DataRequired(message="Введіть текст коментаря."), Length(min=1, max=1000)],
        render_kw={"rows": 3, "placeholder": "Напишіть ваш коментар..."},
    )
    submit = SubmitField("Додати коментар")
