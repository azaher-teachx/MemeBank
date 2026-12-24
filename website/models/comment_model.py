from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, UTC

import humanize
from flask_login import current_user

from ..database.comment_model import Comment
from ..markdown_render import render_comment_markdown

# Visual nesting stops deepening after this many levels (0-based depth).
MAX_VISUAL_DEPTH = 4


@dataclass
class CommentType:
    id: int
    meme_id: int
    user_id: int
    username: str
    username_colour: str
    body: str | None
    body_html: object
    is_deleted: bool
    created_at: str
    relative_date: str
    edited: bool
    depth: int
    visual_depth: int
    can_edit: bool
    can_delete: bool
    replies: list['CommentType'] = field(default_factory=list)

    def __init__(
        self,
        comment: Comment,
        *,
        depth: int,
        meme_owner_id: int,
        replies: list['CommentType'] | None = None,
    ):
        self.id = comment.id
        self.meme_id = comment.meme_id
        self.user_id = comment.user_id
        self.username = comment.author.username
        self.username_colour = comment.author.username_colour
        self.is_deleted = comment.is_deleted
        self.body = None if comment.is_deleted else comment.body
        self.body_html = (
            render_comment_markdown('')
            if comment.is_deleted
            else render_comment_markdown(comment.body or '')
        )
        self.created_at = comment.created_at.isoformat()
        self.relative_date = humanize.naturaltime(
            datetime.now(UTC) - comment.created_at
        )
        self.edited = comment.edited_at is not None and not comment.is_deleted
        self.depth = depth
        self.visual_depth = min(depth, MAX_VISUAL_DEPTH)
        is_author = (
            current_user.is_authenticated and current_user.id == comment.user_id
        )
        is_meme_owner = (
            current_user.is_authenticated and current_user.id == meme_owner_id
        )
        self.can_edit = bool(is_author and not comment.is_deleted)
        self.can_delete = bool(
            (is_author or is_meme_owner) and not comment.is_deleted
        )
        self.replies = replies or []


def build_comment_tree(comments: list[Comment], meme_owner_id: int) -> list[CommentType]:
    by_parent: dict[int | None, list[Comment]] = defaultdict(list)
    for comment in comments:
        by_parent[comment.parent_id].append(comment)

    def walk(parent_id: int | None, depth: int) -> list[CommentType]:
        nodes: list[CommentType] = []
        for comment in by_parent.get(parent_id, []):
            nodes.append(
                CommentType(
                    comment,
                    depth=depth,
                    meme_owner_id=meme_owner_id,
                    replies=walk(comment.id, depth + 1),
                )
            )
        return nodes

    return walk(None, 0)
