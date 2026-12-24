from sqlalchemy import desc, func, or_
from flask import Blueprint, render_template, request, redirect, flash, abort, send_from_directory
from flask_login import current_user
from flask.helpers import url_for
from flask_fragments import fx
from ..database.meme_model import Meme
from ..database.tag_model import Tag
from ..database import db
from ..models.meme_model import MemeType, convert_to_memetype
from ..forms.meme_upload_form import MemeUploadForm
from ..forms import flash_errors
from ..uploads.meme_uploads import meme_uploads
from .helpers.login_helpers import login_required
from .helpers.id_helpers import parse_int_id, parse_cursor_id, is_oversized_digit_id
from .helpers.pagination_helpers import meme_before_cursor, paginate_query
from .helpers.redirect_helpers import fragment_return_path
from ..extensions import limiter
import uuid
import json
import os
import re

meme_blueprint = Blueprint('meme',__name__)

@meme_blueprint.route('/upload',methods=['GET','POST'])
@login_required
@limiter.limit("20 per minute")
def upload_file():
    '''Uploads the image into its required folder and adds the url 
    for the image to the database and redirects back to homepage.'''
    upload_form: MemeUploadForm = MemeUploadForm()
    if upload_form.validate_on_submit():
        file_uuid = uuid.uuid4().hex
        file_name = f"meme_{file_uuid}.jpg"

        try:
            tags = upload_form.get_tags()
        except (json.JSONDecodeError, KeyError, TypeError, ValueError):
            flash('Tags were not in a valid format. Please try again.', category="error")
            return render_template('meme/upload.html', upload_form=upload_form)

        file = upload_form.meme.data
        try:
            stored_name = meme_uploads.save(file.stream, file_name)
        except ValueError as exc:
            flash(str(exc), category="error")
            return render_template('meme/upload.html', upload_form=upload_form)
        except Exception:
            flash('There was an error while uploading your meme. Please try again.', category="error")
            return render_template('meme/upload.html', upload_form=upload_form)

        meme_rec = Meme(user_id=current_user.id, url=stored_name)
        for tag in tags:
            dbTag = db.session.query(Tag).filter(func.lower(Tag.name)==tag.lower()).one_or_none()
            if not dbTag:
                dbTag = Tag(name=tag)
            meme_rec.tags.append(dbTag)

        db.session.add(meme_rec)
        db.session.commit()
        flash('Meme Successfully Uploaded!', category='success')
        return redirect(url_for('public.home'))
    else:
        flash_errors(upload_form)
    return render_template('meme/upload.html', upload_form=upload_form)

@meme_blueprint.route("/delete", methods=["POST"])
@login_required
def delete_meme():
    id_str = request.form.get("id")
    if id_str is None:
        flash('There was an error while processing your request, please try again.', 'error')
        return redirect(url_for("public.home")) # Should never happen
    meme_id = parse_int_id(id_str)
    if meme_id is None:
        if is_oversized_digit_id(id_str):
            flash('Unable to locate meme, it may have been deleted.', 'error')
        else:
            flash('There was an error while processing your request, please try again.', 'error')
        return redirect(url_for("public.home"))
    meme_rec = db.session.query(Meme).filter(Meme.id == meme_id).one_or_none()
    if not meme_rec:
        flash('Unable to locate meme, it may have been deleted.', 'error')
        return redirect(url_for("public.home"))
    if current_user.id != meme_rec.user_id:
        abort(403)
    
    meme_uploads.delete(meme_rec.url)
    db.session.delete(meme_rec)
    db.session.commit()
    flash("Successfully deleted meme!", category='success')
    return redirect(url_for("public.home"))

@meme_blueprint.route('/meme/image/<path:id>')
def get_meme_image(id):
    meme_id = parse_int_id(id)
    if meme_id is None:
        abort(404)
    meme_rec = db.session.query(Meme).filter(Meme.id == meme_id).one_or_none()
    if not meme_rec:
        abort(404)
    extension = os.path.splitext(meme_rec.url)[1] or '.jpg'
    return send_from_directory(
        meme_uploads.destination,
        meme_rec.url,
        download_name=f"meme_{meme_rec.id}{extension}",
    )

@meme_blueprint.route('/meme/<path:id>')
def view_meme(id):
    '''Gets the meme by its id then displays the meme page and 
    passes the meme data to the page'''
    meme_id = parse_int_id(id)
    if meme_id is None:
        abort(404)
    meme = Meme.query.filter_by(id=meme_id).first()
    if not meme:
        abort(404)
    memeT = MemeType(meme)
    from ..database.comment_model import Comment
    from ..models.comment_model import build_comment_tree
    from ..forms.comment_form import CommentForm
    comments = (
        db.session.query(Comment)
        .filter(Comment.meme_id == meme.id)
        .order_by(Comment.created_at.asc())
        .all()
    )
    comment_tree = build_comment_tree(comments, meme.user_id)
    return render_template(
        'meme/meme.html',
        meme=memeT,
        comments=comment_tree,
        comment_form=CommentForm(),
    )

@meme_blueprint.route('/api/toggleLike', methods=['POST'])
def toggleLike():
    if not current_user.is_authenticated:
        flash('Please log in to start liking memes!', 'error')
        return fx.redirect(
            url_for('account.login', next=fragment_return_path()),
            status=401,
        )
    id_str = request.form.get('id')
    meme_id = parse_int_id(id_str)
    if meme_id is None:
        if is_oversized_digit_id(id_str):
            flash('Unable to locate meme, it may have been deleted.', 'error')
            return fx.error(404)
        flash('There was an error while processing your request, please try again.', 'error')
        return fx.error(400)
    meme = Meme.query.filter_by(id=meme_id).first()
    if not meme:
        flash('Unable to locate meme, it may have been deleted.', 'error')
        return fx.error(404)

    if current_user in meme.users_liked:
        meme.users_liked.remove(current_user)
    else:
        meme.users_liked.append(current_user)
    db.session.commit()

    if not fx.is_fragment:
        return redirect(fragment_return_path())
    return fx.response(
        fx.render_partial('components/like_button_snippet.html', meme=MemeType(meme)),
    )

@meme_blueprint.route('/search', methods=['GET'])
def search_endpoint():
    '''Gets the string that the user would like to search with then 
    splits it into individual tags and searches the database for each tag.
    It combines all of the memes into a single list and sorts it from newest
    to oldest and passes the first 20 memes to the search page.'''
    tags = request.args.get('search')
    if tags is None:
        flash('Invalid Search!', category='error')
        return redirect(url_for('public.home'))

    split_tags = normalize_search_terms(tags)
    if not split_tags:
        flash('Invalid Search!', category='error')
        return redirect(url_for('public.home'))

    last_id = fx.cursor('last_id', parse=parse_cursor_id)
    combined_memes, next_id = search(split_tags, last_id)
    memesT = convert_to_memetype(combined_memes)
    result = {'search': tags, 'memes': memesT}
    return fx.render(
        'meme/search.html',
        block='meme_page',
        res=result,
        next_id=next_id,
    )


def normalize_search_terms(raw_query: str) -> list[str]:
    """Split on commas/spaces, strip a leading #, and drop blanks."""
    terms = []
    for part in re.split(r'[,\s]+', raw_query):
        cleaned = part.strip().lstrip('#')
        if cleaned:
            terms.append(cleaned)
    return terms


def _escape_like(term: str) -> str:
    return term.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')


def search(split_tags: list[str], last_id: int | None) -> tuple[list, int | None]:
    like_filters = [
        func.lower(Tag.name).like(f'%{_escape_like(tag.lower())}%', escape='\\')
        for tag in split_tags
    ]
    db_tags = db.session.query(Tag).filter(or_(*like_filters)).all()
    if len(db_tags) == 0:
        return [], None

    tag_ids = [db_tag.id for db_tag in db_tags]
    query = db.session.query(Meme).filter(Meme.tags.any(Tag.id.in_(tag_ids))).order_by(
        desc(Meme.date), desc(Meme.id)
    )
    if last_id is not None:
        last_meme = db.session.query(Meme).filter(Meme.id == last_id).first()
        if not last_meme:
            return [], None
        query = query.filter(meme_before_cursor(last_meme))
    return paginate_query(query)
