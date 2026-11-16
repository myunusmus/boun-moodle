"""User accounts: students, instructors and admins."""
from __future__ import annotations

from werkzeug.security import check_password_hash, generate_password_hash

from ..extensions import db
from ._base import iso, utcnow

ROLES = ("student", "instructor", "admin")

# Boğaziçi e-mail domains. Used by Person 2 at registration to infer / validate roles.
STUDENT_EMAIL_DOMAIN = "std.bogazici.edu.tr"
STAFF_EMAIL_DOMAIN = "bogazici.edu.tr"


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    full_name = db.Column(db.String(120), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="student")
    student_no = db.Column(db.String(20), unique=True, nullable=True)
    # Salted hash only - never store or log plain passwords.
    password_hash = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    # TODO(Person 2): may switch to bcrypt/argon2; keep these two method names.
    def set_password(self, password: str) -> None:
        # pbkdf2 works everywhere (macOS system Python lacks hashlib.scrypt)
        self.password_hash = generate_password_hash(password, method="pbkdf2:sha256")

    def check_password(self, password: str) -> bool:
        return bool(self.password_hash) and check_password_hash(self.password_hash, password)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "email": self.email,
            "full_name": self.full_name,
            "role": self.role,
            "student_no": self.student_no,
            "created_at": iso(self.created_at),
        }
