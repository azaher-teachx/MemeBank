from sqlalchemy import desc
from flask import Blueprint, abort, render_template
from flask_fragments import fx
from ..database import db
from ..database.meme_model import Meme
from ..models.meme_model import convert_to_memetype
from .helpers.id_helpers import parse_cursor_id
from .helpers.pagination_helpers import meme_before_cursor, paginate_query

public_blueprint = Blueprint('public', __name__)

@public_blueprint.route('/')
def home():
    '''Displays and passes all memes to the home page.'''
    last_id = fx.cursor('last_id', parse=parse_cursor_id)
    query = db.session.query(Meme).order_by(desc(Meme.date), desc(Meme.id))
    if last_id is not None:
        last_meme = db.session.query(Meme).filter(Meme.id == last_id).first()
        if not last_meme:
            abort(404)
        query = query.filter(meme_before_cursor(last_meme))
    memes, next_id = paginate_query(query)
    memesT = convert_to_memetype(memes)
    return fx.render(
        'public/home.html',
        block='meme_page',
        memes=memesT,
        next_id=next_id,
    )

@public_blueprint.route('/about')
def about():
    '''Displays the credits page'''
    return render_template('public/about.html')
