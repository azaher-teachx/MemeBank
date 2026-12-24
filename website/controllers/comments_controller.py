from datetime import datetime, UTC

from flask import Blueprint, render_template, request, redirect, flash, abort
from flask.helpers import url_for
from flask_login import current_user
from flask_fragments import fx

from ..database import db
from ..database.meme_model import Meme
from ..database.comment_model import Comment
from ..forms.comment_form import CommentForm, CommentEditForm, CommentPreviewForm
from ..forms import flash_errors
from ..markdown_render import render_comment_markdown, normalize_comment_body
from ..models.comment_model import build_comment_tree
from .helpers.login_helpers import login_required
from .helpers.id_helpers import parse_int_id, is_oversized_digit_id
from .helpers.redirect_helpers import fragment_return_path
from ..extensions import limiter

comments_blueprint = Blueprint('comments', __name__)


def _load_meme(meme_id: int | None) -> Meme | None:
    if meme_id is None:
        return None
    return db.session.query(Meme).filter(Meme.id == meme_id).one_or_none()


def _load_comment(comment_id: int | None) -> Comment | None:
    if comment_id is None:
        return None
    return db.session.query(Comment).filter(Comment.id == comment_id).one_or_none()


def _comment_section_response(meme: Meme):
    comments = (
        db.session.query(Comment)
        .filter(Comment.meme_id == meme.id)
        .order_by(Comment.created_at.asc())
        .all()
    )
    tree = build_comment_tree(comments, meme.user_id)
    form = CommentForm()
    html = render_template(
        'components/comment_section.html',
        meme_id=meme.id,
        meme_owner_id=meme.user_id,
        comments=tree,
        comment_form=form,
    )
    if fx.is_fragment:
        return fx.response(html)
    return redirect(url_for('meme.view_meme', id=meme.id))


def _fragment_or_redirect_error(status: int, meme_id: int | None = None):
    if fx.is_fragment:
        return fx.error(status)
    if meme_id is not None:
        return redirect(url_for('meme.view_meme', id=meme_id))
    return redirect(fragment_return_path())


def _prune_deleted_ancestors(comment: Comment | None) -> None:
    """Remove soft-deleted parents that no longer have any replies."""
    while comment is not None and comment.is_deleted:
        parent = comment.parent
        remaining = (
            db.session.query(Comment.id)
            .filter(Comment.parent_id == comment.id)
            .first()
        )
        if remaining:
            break
        db.session.delete(comment)
        comment = parent


@comments_blueprint.route('/meme/<path:meme_id>/comments', methods=['POST'])
@login_required
@limiter.limit("20 per minute")
def create_comment(meme_id):
    parsed_meme_id = parse_int_id(meme_id)
    meme = _load_meme(parsed_meme_id)
    if meme is None:
        flash('Unable to locate meme, it may have been deleted.', 'error')
        return _fragment_or_redirect_error(404)

    form = CommentForm()
    if not form.validate_on_submit():
        flash_errors(form)
        return _fragment_or_redirect_error(400, meme.id)

    body = normalize_comment_body(form.body.data)
    if body is None:
        flash('Comment cannot be empty.', 'error')
        return _fragment_or_redirect_error(400, meme.id)

    parent = None
    parent_raw = form.parent_id.data
    if parent_raw not in (None, ''):
        parent_id = parse_int_id(str(parent_raw))
        if parent_id is None:
            if is_oversized_digit_id(str(parent_raw)):
                flash('Unable to locate comment.', 'error')
                return _fragment_or_redirect_error(404, meme.id)
            flash('Invalid reply target.', 'error')
            return _fragment_or_redirect_error(400, meme.id)
        parent = _load_comment(parent_id)
        if parent is None or parent.meme_id != meme.id:
            flash('Unable to locate comment.', 'error')
            return _fragment_or_redirect_error(404, meme.id)
        if parent.is_deleted:
            flash('Cannot reply to a deleted comment.', 'error')
            return _fragment_or_redirect_error(400, meme.id)

    comment = Comment(
        meme_id=meme.id,
        user_id=current_user.id,
        parent_id=parent.id if parent else None,
        body=body,
    )
    db.session.add(comment)
    db.session.commit()
    return _comment_section_response(meme)


@comments_blueprint.route('/comment/<path:comment_id>/edit', methods=['POST'])
@login_required
@limiter.limit("20 per minute")
def edit_comment(comment_id):
    parsed_id = parse_int_id(comment_id)
    comment = _load_comment(parsed_id)
    if comment is None or comment.is_deleted:
        flash('Unable to locate comment.', 'error')
        return _fragment_or_redirect_error(404)

    if current_user.id != comment.user_id:
        abort(403)

    form = CommentEditForm()
    if not form.validate_on_submit():
        flash_errors(form)
        return _fragment_or_redirect_error(400, comment.meme_id)

    body = normalize_comment_body(form.body.data)
    if body is None:
        flash('Comment cannot be empty.', 'error')
        return _fragment_or_redirect_error(400, comment.meme_id)

    comment.body = body
    comment.edited_at = datetime.now(UTC)
    db.session.commit()
    meme = comment.meme
    return _comment_section_response(meme)


@comments_blueprint.route('/comment/<path:comment_id>/delete', methods=['POST'])
@login_required
def delete_comment(comment_id):
    parsed_id = parse_int_id(comment_id)
    comment = _load_comment(parsed_id)
    if comment is None or comment.is_deleted:
        flash('Unable to locate comment.', 'error')
        return _fragment_or_redirect_error(404)

    meme = comment.meme
    is_author = current_user.id == comment.user_id
    is_meme_owner = current_user.id == meme.user_id
    if not (is_author or is_meme_owner):
        abort(403)

    parent = comment.parent
    has_replies = (
        db.session.query(Comment.id)
        .filter(Comment.parent_id == comment.id)
        .first()
        is not None
    )
    if has_replies:
        comment.body = None
        comment.deleted_at = datetime.now(UTC)
        comment.edited_at = None
    else:
        db.session.delete(comment)
        _prune_deleted_ancestors(parent)

    db.session.commit()
    return _comment_section_response(meme)


@comments_blueprint.route('/comments/preview', methods=['POST'])
@login_required
@limiter.limit("30 per minute")
def preview_comment():
    form = CommentPreviewForm()
    if not form.validate_on_submit():
        flash_errors(form)
        return _fragment_or_redirect_error(400)

    body = form.body.data or ''
    html = render_comment_markdown(body)
    rendered = render_template('components/comment_preview.html', body_html=html)
    if fx.is_fragment:
        return fx.response(rendered)
    return rendered
