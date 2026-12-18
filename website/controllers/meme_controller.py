from sqlalchemy import desc, func
from flask import Blueprint, render_template, request, redirect, flash, abort, send_from_directory
from flask_login import current_user
from flask.helpers import url_for
from ..database.meme_model import Meme
from ..database.tag_model import Tag
from ..database import db
from ..models.meme_model import MemeType, convert_to_memetype
from ..forms.meme_upload_form import MemeUploadForm
from ..forms import flash_errors
from ..uploads.meme_uploads import meme_uploads
from .helpers.login_helpers import login_required
from .helpers.id_helpers import parse_int_id
from .helpers.pagination_helpers import meme_before_cursor
from ..extensions import limiter
import uuid
import json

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
        meme_rec = Meme(user_id=current_user.id, url=file_name)

        try:
            tags = upload_form.get_tags()
        except (json.JSONDecodeError, KeyError, TypeError, ValueError):
            flash('Tags were not in a valid format. Please try again.', category="error")
            return render_template('meme/upload.html', upload_form=upload_form)

        for tag in tags:
            dbTag = db.session.query(Tag).filter(func.lower(Tag.name)==tag.lower()).one_or_none()
            if not dbTag:
                dbTag = Tag(name=tag)
            meme_rec.tags.append(dbTag)

        file = upload_form.meme.data
        try:
            meme_uploads.save(file.stream, file_name)
        except ValueError:
            flash('The uploaded meme is not in a supported format. Please upload a proper image.', category="error")
            return render_template('meme/upload.html', upload_form=upload_form)
        except Exception:
            flash('There was an error while uploading your meme. Please try again.', category="error")
            return render_template('meme/upload.html', upload_form=upload_form)
        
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
    return send_from_directory(meme_uploads.destination, meme_rec.url, download_name=f"meme_{meme_rec.id}.jpg")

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
    return render_template('meme/meme.html',meme=memeT)

@meme_blueprint.route('/api/toggleLike', methods=['POST'])
def toggleLike():
    if not current_user.is_authenticated:
        flash('Please log in to start liking memes!', 'error')
        abort(401)
    meme_id = parse_int_id(request.form.get('id'))
    if meme_id is None:
        flash('There was an error while processing your request, please try again.', 'error')
        return render_template('components/messages_snippet.html'), 400
    meme = Meme.query.filter_by(id=meme_id).first()
    if not meme:
        flash('Unable to locate meme, it may have been deleted.', 'error')
        return render_template('components/messages_snippet.html'), 404
    
    if current_user in meme.users_liked:
        meme.users_liked.remove(current_user)
    else:
        meme.users_liked.append(current_user)
    db.session.commit()
    return render_template('components/like_button_snippet.html', meme=MemeType(meme))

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

    split_tags = [tag.strip() for tag in tags.split(',') if tag.strip()]
    if not split_tags:
        flash('Invalid Search!', category='error')
        return redirect(url_for('public.home'))

    last_id_str = request.args.get('last_id')
    last_id = parse_int_id(last_id_str) if last_id_str is not None else None
    if last_id_str is not None and last_id is None:
        abort(400)
    
    combined_memes = search(split_tags, last_id)
    memesT = convert_to_memetype(combined_memes)
    if last_id is None:
        result = {'search': tags, 'memes': memesT}
        return render_template('meme/search.html', res=result)
    return render_template('components/meme_page.html', memes=memesT)

def search(split_tags: list[str], last_id: int | None):
    multi_memes = []
    lowered = [tag.lower() for tag in split_tags]
    db_tags = db.session.query(Tag).filter(func.lower(Tag.name).in_(lowered)).all()
    if len(db_tags) == 0:
        return multi_memes
    
    tag_ids = [db_tag.id for db_tag in db_tags]
    query = db.session.query(Meme).filter(Meme.tags.any(Tag.id.in_(tag_ids))).order_by(desc(Meme.date), desc(Meme.id))
    if last_id is None:
        return query.limit(20).all()

    last_meme = db.session.query(Meme).filter(Meme.id == last_id).first()
    if not last_meme:
        return multi_memes

    return query.filter(meme_before_cursor(last_meme)).limit(20).all()
