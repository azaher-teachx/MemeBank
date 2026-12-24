from . import db
from .helpers.custom_types import TimeStamp
from sqlalchemy.sql import func


class Comment(db.Model):
    __tablename__ = 'Comments'
    id = db.Column(db.Integer, primary_key=True)
    meme_id = db.Column(
        db.Integer,
        db.ForeignKey('Memes.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    user_id = db.Column(db.Integer, db.ForeignKey('Users.id'), nullable=False)
    parent_id = db.Column(
        db.Integer,
        db.ForeignKey('Comments.id', ondelete='CASCADE'),
        nullable=True,
        index=True,
    )
    # Null when the comment is soft-deleted but kept as a placeholder for replies.
    body = db.Column(db.Text, nullable=True)
    created_at = db.Column(TimeStamp(timezone=True), default=func.now(), nullable=False)
    edited_at = db.Column(TimeStamp(timezone=True), nullable=True)
    deleted_at = db.Column(TimeStamp(timezone=True), nullable=True)

    meme = db.relationship('Meme', back_populates='comments')
    author = db.relationship('User', back_populates='comments')
    parent = db.relationship(
        'Comment',
        remote_side=[id],
        back_populates='replies',
    )
    replies = db.relationship(
        'Comment',
        back_populates='parent',
        cascade='all, delete-orphan',
        order_by='Comment.created_at',
    )

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None
