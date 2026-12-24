from flask_wtf import FlaskForm
from wtforms import TextAreaField, HiddenField, SubmitField
from wtforms.validators import DataRequired, Length, Optional, ValidationError

from ..markdown_render import MAX_COMMENT_LENGTH, normalize_comment_body


class CommentForm(FlaskForm):
    body = TextAreaField(
        'Comment',
        validators=[
            DataRequired(message='Comment cannot be empty.'),
            Length(max=MAX_COMMENT_LENGTH, message=f'Comments cannot be longer than {MAX_COMMENT_LENGTH} characters.'),
        ],
        render_kw={'rows': 3, 'maxlength': MAX_COMMENT_LENGTH, 'placeholder': 'Write a comment…'},
    )
    parent_id = HiddenField(validators=[Optional()])
    submit = SubmitField('Post comment')

    def validate_body(self, field):
        if normalize_comment_body(field.data) is None:
            raise ValidationError('Comment cannot be empty.')


class CommentEditForm(FlaskForm):
    body = TextAreaField(
        'Comment',
        validators=[
            DataRequired(message='Comment cannot be empty.'),
            Length(max=MAX_COMMENT_LENGTH, message=f'Comments cannot be longer than {MAX_COMMENT_LENGTH} characters.'),
        ],
        render_kw={'rows': 3, 'maxlength': MAX_COMMENT_LENGTH},
    )
    submit = SubmitField('Save')

    def validate_body(self, field):
        if normalize_comment_body(field.data) is None:
            raise ValidationError('Comment cannot be empty.')


class CommentPreviewForm(FlaskForm):
    body = TextAreaField(
        'Comment',
        validators=[Optional(), Length(max=MAX_COMMENT_LENGTH)],
    )
