from flask import current_app
from flask_wtf import FlaskForm, RecaptchaField, Recaptcha
from wtforms import StringField, SubmitField, PasswordField
from wtforms.validators import DataRequired, Email, EqualTo, Length, Regexp

USERNAME_PATTERN = r'^[A-Za-z0-9_]{3,32}$'
USERNAME_MESSAGE = 'Username must be 3-32 characters and contain only letters, numbers, and underscores.'

class RegisterForm(FlaskForm):
    first_name = StringField('First Name', [DataRequired(), Length(max=150)], render_kw={"placeholder": "Enter your first name"})
    last_name = StringField('Last Name', [DataRequired(), Length(max=150)], render_kw={"placeholder": "Enter your last name"})
    username = StringField(
        'Username',
        validators=[
            DataRequired(),
            Length(min=3, max=32),
            Regexp(USERNAME_PATTERN, message=USERNAME_MESSAGE),
        ],
        render_kw={"placeholder": "Enter a username"},
    )
    email = StringField('Email', validators=[DataRequired(), Email(), Length(max=150)], render_kw={"placeholder": "Enter your email address"})
    password = PasswordField('Password', validators=[DataRequired(), Length(7, message='Password must be at least 7 characters')], render_kw={"placeholder": "Enter a password"})
    confirm_password = PasswordField('Confirm Password', validators=[DataRequired(),
        EqualTo('password', message='Confirmed password must match password.')], render_kw={"placeholder": "Enter password again"})
    captcha = RecaptchaField("Recaptcha", validators=[Recaptcha(message="The recaptcha field must be completed.")])
    submit = SubmitField('Register')

    def validate(self, extra_validators=None):
        # Skip reCAPTCHA when keys are not configured.
        captcha_validators = self.captcha.validators
        keys_configured = bool(
            current_app.config.get('RECAPTCHA_PUBLIC_KEY')
            and current_app.config.get('RECAPTCHA_PRIVATE_KEY')
        )
        if not keys_configured:
            self.captcha.validators = []
        try:
            return super().validate(extra_validators=extra_validators)
        finally:
            self.captcha.validators = captcha_validators
