import logging
import os
from flask import current_app
from app import db
from app.users.models import Notification, User


def _get_mail_logger() -> logging.Logger:
    log_path = os.path.join(
        os.path.dirname(current_app.config.get("CONTACTS_LOG_PATH", "logs/contacts.log")),
        "mail_notifications.log",
    )
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    logger = logging.getLogger("mail_notification_logger")
    logger.setLevel(logging.INFO)
    abs_path = os.path.abspath(log_path)
    if not any(isinstance(h, logging.FileHandler) and h.baseFilename == abs_path for h in logger.handlers):
        handler = logging.FileHandler(abs_path, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s | MAIL_NOTIFICATION | %(message)s"))
        logger.addHandler(handler)
    return logger


def notify_user(recipient: User | None, message: str, link: str = "") -> None:
    """Create an in-app Notification and log a simulated email notification."""
    if recipient is None:
        return
    notif = Notification(user_id=recipient.id, message=message, link=link)
    db.session.add(notif)
    _get_mail_logger().info("To=%s (%s) | %s | Link=%s", recipient.email, recipient.username, message, link)
