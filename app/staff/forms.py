"""Collection staff panel WTForms."""

from flask_wtf import FlaskForm
from wtforms import SelectField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length, Optional


class StaffStatusForm(FlaskForm):
    """Form for staff to update assigned pickup status and completion notes."""

    status = SelectField(
        "Update Status",
        choices=[
            ("in_progress", "In Progress (On the way / Collecting)"),
            ("completed", "Completed"),
        ],
        validators=[DataRequired()],
    )
    completion_notes = TextAreaField(
        "Collection / Completion Notes",
        validators=[Optional(), Length(max=500)],
    )
    submit = SubmitField("Save Update")

    @property
    def note(self):
        """Alias for completion_notes for template compatibility."""
        return self.completion_notes
