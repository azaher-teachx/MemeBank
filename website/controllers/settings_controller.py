from sqlalchemy import func
from flask import Blueprint, render_template, redirect, flash, request
from flask_login import current_user
from flask.helpers import url_for
from werkzeug.security import check_password_hash, generate_password_hash
import uuid

from ..database import db
from ..database.user_model import User
from ..forms.profile_settings_form import ProfileSettingsForm
from ..forms.account_settings_form import AccountSettingsForm
from ..forms import flash_errors
from ..uploads.profile_uploads import profile_uploads
from .helpers.login_helpers import login_required

settings_blueprint = Blueprint('settings', __name__, url_prefix='/settings')

@settings_blueprint.route('/profile', methods=['GET', 'POST'])
@login_required
def profile_settings():
    '''Displays and updates the profile settings page'''
    form = ProfileSettingsForm()
    if request.method == 'GET':
        form.description.data = current_user.description or ''
        form.username_colour.data = current_user.username_colour or '#ffffff'

    if form.validate_on_submit():
        user = db.session.get(User, current_user.id)
        user.description = (form.description.data or '').strip() or None
        if form.username_colour.data:
            user.username_colour = form.username_colour.data.lower()

        if form.profile_image.data:
            file_name = f"profile_{uuid.uuid4().hex}.jpg"
            try:
                stored_name = profile_uploads.save(form.profile_image.data.stream, file_name)
            except ValueError as exc:
                flash(str(exc), category='error')
                return render_template("settings/profile_settings.html", form=form)
            except Exception:
                flash('There was an error while uploading your profile image.', category='error')
                return render_template("settings/profile_settings.html", form=form)

            if user.profile_url:
                try:
                    profile_uploads.delete(user.profile_url)
                except ValueError:
                    pass
            user.profile_url = stored_name

        db.session.commit()
        flash('Profile settings saved.', category='success')
        return redirect(url_for('settings.profile_settings'))
    else:
        flash_errors(form)

    return render_template("settings/profile_settings.html", form=form)

@settings_blueprint.route('/account', methods=['GET', 'POST'])
@login_required
def account_settings():
    '''Displays and updates the account settings page'''
    form = AccountSettingsForm()
    if request.method == 'GET':
        form.first_name.data = current_user.first_name
        form.last_name.data = current_user.last_name
        form.email.data = current_user.email

    if form.validate_on_submit():
        user = db.session.get(User, current_user.id)
        new_email = form.email.data.strip()
        email_changed = new_email.lower() != user.email.lower()
        email_taken = db.session.query(User).filter(
            func.lower(User.email) == new_email.lower(),
            User.id != user.id,
        ).first()
        if email_taken:
            flash('Email already belongs to another account.', category='error')
            return render_template("settings/account_settings.html", form=form)

        if email_changed or form.new_password.data:
            if not form.current_password.data or not check_password_hash(
                user.password, form.current_password.data
            ):
                if email_changed and not form.new_password.data:
                    flash('Current password is required to change your email.', category='error')
                else:
                    flash('Current password is incorrect.', category='error')
                return render_template("settings/account_settings.html", form=form)

        if form.new_password.data:
            user.password = generate_password_hash(form.new_password.data)

        user.first_name = form.first_name.data.strip()
        user.last_name = form.last_name.data.strip()
        user.email = new_email
        db.session.commit()
        flash('Account settings saved.', category='success')
        return redirect(url_for('settings.account_settings'))
    else:
        flash_errors(form)

    return render_template("settings/account_settings.html", form=form)
