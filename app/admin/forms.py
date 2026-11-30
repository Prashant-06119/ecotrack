"""Admin panel WTForms."""

from flask_wtf import FlaskForm
from wtforms import (
    EmailField,
    PasswordField,
    SelectField,
    StringField,
    SubmitField,
    TextAreaField,
)
from wtforms.validators import DataRequired, Email, EqualTo, Length, Optional

from app.models import COMPLAINT_STATUSES, REQUEST_STATUSES


class AssignStaffForm(FlaskForm):
    """Form for assigning a staff member to a waste request."""

    staff_id = SelectField("Assign to Staff", coerce=int, validators=[DataRequired()])
    admin_notes = TextAreaField("Admin Notes (internal)", validators=[Optional(), Length(max=500)])
    submit = SubmitField("Assign Staff")


class UpdateRequestStatusForm(FlaskForm):
    """Form for admin to update request status directly."""

    status = SelectField(
        "Update Status",
        choices=[(s, s.replace("_", " ").title()) for s in REQUEST_STATUSES],
        validators=[DataRequired()],
    )
    admin_notes = TextAreaField("Admin Notes", validators=[Optional(), Length(max=500)])
    submit = SubmitField("Update Status")


class ComplaintResponseForm(FlaskForm):
    """Form for admin to respond to a citizen complaint."""

    status = SelectField(
        "Update Status",
        choices=[(s, s.replace("_", " ").title()) for s in COMPLAINT_STATUSES],
        validators=[DataRequired()],
    )
    admin_response = TextAreaField(
        "Response / Notes",
        validators=[DataRequired(), Length(min=4, max=1000)],
    )
    submit = SubmitField("Submit Response")


class CreateStaffForm(FlaskForm):
    """Form for admin to create a collection staff account."""

    full_name = StringField("Full Name", validators=[DataRequired(), Length(min=2, max=120)])
    email = EmailField("Email Address", validators=[DataRequired(), Email(), Length(max=150)])
    phone = StringField("Phone Number", validators=[DataRequired(), Length(min=7, max=25)])
    address = TextAreaField("Address", validators=[DataRequired(), Length(min=5, max=500)])
    password = PasswordField("Initial Password", validators=[DataRequired(), Length(min=6, max=128)])
    confirm_password = PasswordField(
        "Confirm Password",
        validators=[DataRequired(), EqualTo("password", message="Passwords must match.")],
    )
    submit = SubmitField("Create Staff Account")
