"""Authentication WTForms with server-side validation."""

from flask_wtf import FlaskForm
from wtforms import BooleanField, PasswordField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Email, EqualTo, Length


class RegistrationForm(FlaskForm):
    """Citizen registration form."""

    full_name = StringField(
        "Full Name",
        validators=[DataRequired(), Length(min=2, max=120)],
    )
    email = StringField(
        "Email Address",
        validators=[DataRequired(), Email(), Length(max=150)],
    )
    phone = StringField(
        "Phone Number",
        validators=[DataRequired(), Length(min=7, max=25)],
    )
    address = TextAreaField(
        "Residential Address",
        validators=[DataRequired(), Length(min=5, max=500)],
    )
    password = PasswordField(
        "Password",
        validators=[DataRequired(), Length(min=6, max=128)],
    )
    confirm_password = PasswordField(
        "Confirm Password",
        validators=[
            DataRequired(),
            EqualTo("password", message="Passwords must match."),
        ],
    )
    submit = SubmitField("Create Citizen Account")


class LoginForm(FlaskForm):
    """Unified login form for Citizens, Admins, and Staff."""

    email = StringField(
        "Email Address",
        validators=[DataRequired(), Email()],
    )
    password = PasswordField(
        "Password",
        validators=[DataRequired()],
    )
    remember_me = BooleanField("Keep me signed in")
    submit = SubmitField("Sign In")
