from django import forms
from .models import WorkspaceMembership


class WorkspaceForm(forms.Form):
    name = forms.CharField(
        max_length=120,
        label="Workspace name",
        widget=forms.TextInput(attrs={
            "class": "auth-input",
            "placeholder": "e.g. Anmol Records",
        }),
    )

class InviteForm(forms.Form):
    email = forms.EmailField(
        label="Email address",
        widget=forms.EmailInput(attrs={
            "class": "auth-input",
            "placeholder": "person@example.com",
        }),
    )
    role = forms.ChoiceField(
        label="Role",
        widget=forms.Select(attrs={"class": "auth-input"}),
    )

    def __init__(self, *args, allowed_roles, **kwargs):
        super().__init__(*args, **kwargs)
        labels = dict(WorkspaceMembership.Role.choices)
        self.fields["role"].choices = [
            (r, labels[r]) for r in WorkspaceMembership.Role.values if r in allowed_roles
        ]

ROLE_DESCRIPTIONS = {
    "owner": "Full control of the workspace.",
    "admin": "Manages members and invitations, plus everything a Manager can do.",
    "manager": "Adds and edits artists, releases, contributors and agreements.",
    "accountant": "Views all data and records revenue, expenses and payments.",
}