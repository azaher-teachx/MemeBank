from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileRequired, FileAllowed
from wtforms import StringField, SubmitField
from wtforms.validators import DataRequired, ValidationError
import json

from ..uploads.meme_uploads import meme_uploads

# Commas separate multi-tag searches in URLs, so tag values must not contain them.
MAX_TAG_LENGTH = 100


def normalize_tag_value(value: str) -> str:
    """Strip surrounding whitespace and a leading hash used in tag entry UI."""
    return value.strip().lstrip('#')


class MemeUploadForm(FlaskForm):
    meme = FileField('Choose image', validators=[FileRequired(), FileAllowed(meme_uploads.extensions, 'Images only!')])
    tags = StringField('Tags', validators=[DataRequired()])
    submit = SubmitField('Upload')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.meme.render_kw = dict(accept=','.join([f".{ext}" for ext in meme_uploads.extensions]))

    def validate_tags(self, field):
        try:
            tags_data = json.loads(field.data)
        except (TypeError, json.JSONDecodeError) as exc:
            raise ValidationError('Tags were not in a valid format.') from exc
        if not isinstance(tags_data, list) or len(tags_data) == 0:
            raise ValidationError('Please enter at least one tag.')
        for tag_data in tags_data:
            if not isinstance(tag_data, dict) or 'value' not in tag_data:
                raise ValidationError('Tags were not in a valid format.')
            value = tag_data['value']
            if not isinstance(value, str):
                raise ValidationError('Tags were not in a valid format.')
            normalized = normalize_tag_value(value)
            if not normalized or ',' in normalized:
                raise ValidationError('Tags cannot be empty or contain commas.')
            if len(normalized) > MAX_TAG_LENGTH:
                raise ValidationError(f'Tags cannot be longer than {MAX_TAG_LENGTH} characters.')

    def get_tags(self):
        if not self.tags.validate(self):
            raise RuntimeError("Form does not contain valid data. Cannot retrieve tags.")
        tags_data = json.loads(self.tags.data) # type: ignore
        return [normalize_tag_value(tag_data["value"]) for tag_data in tags_data]
