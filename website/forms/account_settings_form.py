from flask_wtf import FlaskForm
from wtforms import StringField, SubmitField, PasswordField
from wtforms.validators import DataRequired, Email, EqualTo, Length, Optional, ValidationError

class AccountSettingsForm(FlaskForm):
    first_name = StringField('First Name', validators=[DataRequired(), Length(max=150)])
    last_name = StringField('Last Name', validators=[DataRequired(), Length(max=150)])
    email = StringField('Email', validators=[DataRequired(), Email(), Length(max=150)])
    current_password = PasswordField(
        'Current Password',
        validators=[Optional()],
        render_kw={"placeholder": "Required when changing email or password"},
    )
    new_password = PasswordField(
        'New Password',
        validators=[Optional(), Length(7, message='Password must be at least 7 characters')],
        render_kw={"placeholder": "Leave blank to keep your current password"},
    )
    confirm_new_password = PasswordField(
        'Confirm New Password',
        validators=[
            Optional(),
            EqualTo('new_password', message='Confirmed password must match new password.'),
        ],
    )
    submit = SubmitField('Save Account')

    def validate_new_password(self, field):
        if field.data and not self.current_password.data:
            raise ValidationError('Current password is required to set a new password.')

    def validate_confirm_new_password(self, field):
        if self.new_password.data and not field.data:
            raise ValidationError('Please confirm your new password.')
