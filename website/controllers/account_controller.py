from sqlalchemy import or_, desc, func
from flask import Blueprint, render_template, request, redirect, flash, abort, send_from_directory
from flask_login import login_user, logout_user
from werkzeug.security import generate_password_hash, check_password_hash
from flask.helpers import url_for
from ..database.user_model import User
from ..database.meme_model import Meme
from ..database import db
from ..models.user_model import UserType
from ..models.meme_model import convert_to_memetype
from ..forms.login_form import LoginForm
from ..forms.register_form import RegisterForm
from ..forms import flash_errors
from ..uploads.profile_uploads import profile_uploads
from .helpers.anonymous_only import anonymous_only
from .helpers.login_helpers import is_login_required, login_required
from .helpers.redirect_helpers import safe_redirect_target
from .helpers.id_helpers import parse_int_id
from .helpers.pagination_helpers import meme_before_cursor
from ..extensions import limiter

account_blueprint = Blueprint('account', __name__)

INVALID_CREDENTIALS_MESSAGE = 'Invalid email/username or password.'

@account_blueprint.route('/register', methods=['GET', 'POST'])
@anonymous_only
@limiter.limit("10 per minute")
def register():
    register_form: RegisterForm = RegisterForm()
    if register_form.validate_on_submit():
        email = register_form.email.data
        email_lowered = email.lower() # type: ignore
        username = register_form.username.data
        username_lowered = username.lower() # type: ignore
        first_name = register_form.first_name.data
        last_name = register_form.last_name.data
        password = register_form.password.data

        email_taken = db.session.query(User).filter(func.lower(User.email) == email_lowered).first()
        username_taken = db.session.query(User).filter(func.lower(User.username) == username_lowered).first()
        if email_taken:
            flash('Email already belongs to an account, login instead.', category='error')
        elif username_taken:
            flash('Username already exists, please choose another one.', category='error')
        else:
            new_user = User(email=email, username=username, first_name=first_name, last_name=last_name, password=generate_password_hash(password)) # type: ignore
            db.session.add(new_user)
            db.session.commit()
            login_user(new_user)
            flash(f'Welcome {first_name}, your account has been created!', category='success')

            next_url = request.args.get('next')
            return redirect(safe_redirect_target(next_url, url_for('public.home')))
    else:
        flash_errors(register_form)
    return render_template("account/register.html", register_form=register_form)

@account_blueprint.route('/login', methods=['GET', 'POST'])
@anonymous_only
@limiter.limit("10 per minute")
def login():
    login_form: LoginForm = LoginForm(formdata=request.form)
    if login_form.validate_on_submit():
        email = login_form.username_or_email.data
        password = login_form.password.data
        remember_me = login_form.remember_me.data
        identifier = email.lower() # type: ignore
        user = User.query.filter(or_(func.lower(User.email)==identifier, func.lower(User.username)==identifier)).first()
        if user and check_password_hash(user.password, password): # type: ignore
            flash(f"Welcome {user.first_name}, you have logged in successfully!", category='success')
            login_user(user, remember=remember_me)
            next_url = request.args.get('next')
            return redirect(safe_redirect_target(next_url, url_for('public.home')))
        else:
            flash(INVALID_CREDENTIALS_MESSAGE, category='error')
    else:
        flash_errors(login_form)
    return render_template("account/login.html", login_form=login_form)

@account_blueprint.route('/logout', methods=['POST'])
@login_required
def logout():
    logout_user()
    flash("Successfully logged out.", 'success')
    next_url = request.args.get('next')
    try:
        redirect_url = next_url if next_url and not is_login_required(next_url) else url_for('public.home')
    except ValueError:
        redirect_url = url_for('public.home')
    else:
        redirect_url = safe_redirect_target(redirect_url, url_for('public.home'))
    return redirect(redirect_url)

@account_blueprint.route('/forget_password')
@anonymous_only
def forget_password():
    return render_template('account/forget_password.html')

@account_blueprint.route('/profile/<path:username>')
def profile(username):
    user = db.session.query(User).filter(func.lower(User.username)==username.lower()).first()
    if not user:
        abort(404)
    last_id = parse_int_id(request.args.get('last_id'))
    if request.args.get('last_id') and last_id is None:
        abort(400)
    if last_id is None:
        memes = db.session.query(Meme).filter(Meme.user_id==user.id).order_by(desc(Meme.date), desc(Meme.id)).limit(20).all()
        userT = UserType(user, memes)
        return render_template('account/profile.html',user=userT)
    # Page is requesting more memes
    last_meme = db.session.query(Meme).filter(Meme.id == last_id).first()
    if not last_meme:
        abort(404)
    memes = db.session.query(Meme).order_by(desc(Meme.date), desc(Meme.id)).filter(
        Meme.user_id==user.id,
        meme_before_cursor(last_meme),
    ).limit(20).all()
    memesT = convert_to_memetype(memes)
    return render_template('components/meme_page.html', memes=memesT)

@account_blueprint.route('/profile/image/<path:id>')
def get_profile_image(id):
    user_id = parse_int_id(id)
    if user_id is None:
        abort(404)
    user = db.session.query(User).filter(User.id == user_id).first()
    if not user:
        abort(404)
    if not user.profile_url:
        return send_from_directory('assets', 'default_profile.jpg')
    else:
        return send_from_directory(profile_uploads.destination, user.profile_url)
