"""Citizen panel WTForms."""

from datetime import date
from flask_wtf import FlaskForm
from wtforms import DateField, FloatField, PasswordField, SelectField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, EqualTo, Length, NumberRange, Optional, ValidationError

from app.models import COMPLAINT_CATEGORIES, TIME_SLOTS, WASTE_CATEGORIES


class WasteRequestForm(FlaskForm):
    """Form for submitting a waste collection pickup request."""

    waste_category = SelectField(
        "Waste Category",
        choices=[(c, c) for c in WASTE_CATEGORIES],
        validators=[DataRequired()],
    )
    quantity_kg = FloatField(
        "Approximate Quantity (kg)",
        validators=[DataRequired(), NumberRange(min=0.5, max=5000.0)],
    )
    description = TextAreaField(
        "Waste Description",
        validators=[DataRequired(), Length(min=5, max=500)],
    )
    collection_address = TextAreaField(
        "Collection Address",
        validators=[DataRequired(), Length(min=5, max=500)],
    )
    area = StringField(
        "Area / Locality",
        validators=[DataRequired(), Length(min=2, max=100)],
    )
    preferred_date = DateField(
        "Preferred Pickup Date",
        validators=[DataRequired()],
    )
    time_slot = SelectField(
        "Preferred Time Slot",
        choices=[(s, s) for s in TIME_SLOTS],
        validators=[DataRequired()],
    )
    additional_instructions = TextAreaField(
        "Additional Instructions (Optional)",
        validators=[Optional(), Length(max=400)],
    )
    pickup_lat = FloatField(
        "Pickup Latitude",
        validators=[Optional(), NumberRange(min=-90.0, max=90.0)],
    )
    pickup_lng = FloatField(
        "Pickup Longitude",
        validators=[Optional(), NumberRange(min=-180.0, max=180.0)],
    )
    submit = SubmitField("Submit Pickup Request")

    def validate_preferred_date(self, field):
        if field.data and field.data < date.today():
            raise ValidationError("Preferred pickup date cannot be in the past.")

    @property
    def category(self):
        return self.waste_category

    @property
    def address(self):
        return self.collection_address

    @property
    def preferred_slot(self):
        return self.time_slot

    @property
    def instructions(self):
        return self.additional_instructions


class ComplaintForm(FlaskForm):
    """Form for submitting a citizen complaint."""

    category = SelectField(
        "Complaint Category",
        choices=[(c, c) for c in COMPLAINT_CATEGORIES],
        validators=[DataRequired()],
    )
    subject = StringField(
        "Subject",
        validators=[DataRequired(), Length(min=4, max=160)],
    )
    description = TextAreaField(
        "Description",
        validators=[DataRequired(), Length(min=10, max=1000)],
    )
    submit = SubmitField("Submit Complaint")


class ProfileUpdateForm(FlaskForm):
    """Form for updating citizen profile details."""

    full_name = StringField(
        "Full Name",
        validators=[DataRequired(), Length(min=2, max=120)],
    )
    phone = StringField(
        "Phone Number",
        validators=[DataRequired(), Length(min=7, max=25)],
    )
    address = TextAreaField(
        "Residential Address",
        validators=[DataRequired(), Length(min=5, max=500)],
    )
    submit = SubmitField("Save Profile")


class PasswordChangeForm(FlaskForm):
    """Form for changing account password."""

    current_password = PasswordField("Current Password", validators=[DataRequired()])
    new_password = PasswordField(
        "New Password",
        validators=[DataRequired(), Length(min=6, max=128)],
    )
    confirm_password = PasswordField(
        "Confirm New Password",
        validators=[DataRequired(), EqualTo("new_password", message="Passwords must match.")],
    )
    submit = SubmitField("Update Password")

    @property
    def confirm_new_password(self):
        """Alias for confirm_password for template compatibility."""
        return self.confirm_password
