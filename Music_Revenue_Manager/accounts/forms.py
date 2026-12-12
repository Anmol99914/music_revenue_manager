from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

User = get_user_model()

# One shared look for every auth input; the styles live in input.css
INPUT_CLASS = "auth-input"


class CustomLoginForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for name, field in self.fields.items():
            field.widget.attrs.update({
                "class": INPUT_CLASS,
                "placeholder": f"Enter your {str(field.label).lower()}",
            })


class RegistrationForm(UserCreationForm):

    email = forms.EmailField(
        required=True,
        label="Email Address",
        widget=forms.EmailInput(attrs={
            "placeholder": "Enter your email address",
        }),
    )

    class Meta:
        model = User
        fields = ("username", "email", "password1", "password2")

        labels = {
            "username": "Username",
            "password1": "Password",
            "password2": "Confirm Password",
        }

        widgets = {
            "username": forms.TextInput(attrs={
                "placeholder": "Choose a username",
                "maxlength": 150,
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["password1"].widget.attrs["placeholder"] = "Create a strong password"
        self.fields["password2"].widget.attrs["placeholder"] = "Enter your password again"

        # Same styling on every field
        for field in self.fields.values():
            field.widget.attrs["class"] = INPUT_CLASS