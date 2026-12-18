from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed
from wtforms import StringField, TextAreaField, SubmitField
from wtforms.validators import Optional, Length, Regexp

from ..uploads.profile_uploads import profile_uploads

COLOUR_PATTERN = r'^#[0-9A-Fa-f]{6}$'

class ProfileSettingsForm(FlaskForm):
    description = TextAreaField(
        'Description',
        validators=[Optional(), Length(max=1000)],
        render_kw={"placeholder": "Tell others about yourself", "rows": 4},
    )
    username_colour = StringField(
        'Username Colour',
        validators=[
            Optional(),
            Regexp(COLOUR_PATTERN, message='Colour must be a hex value like #ffffff.'),
        ],
        render_kw={"type": "color"},
    )
    profile_image = FileField(
        'Profile Image',
        validators=[Optional(), FileAllowed(profile_uploads.extensions, 'Images only!')],
    )
    submit = SubmitField('Save Profile')
