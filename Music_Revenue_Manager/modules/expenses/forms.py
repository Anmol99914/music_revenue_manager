from datetime import date

from django import forms

from modules.releases.models import Release
from .models import Expense


class ExpenseForm(forms.ModelForm):
    class Meta:
        model = Expense
        fields = ["category", "description", "release", "payee", "amount", "expense_date"]
        widgets = {"expense_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}
        labels = {"release": "Release (optional)", "payee": "Paid to (optional)", "amount": "Amount (NPR)"}

    def __init__(self, *args, workspace, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["release"].queryset = Release.objects.filter(workspace=workspace)
        self.fields["release"].empty_label = "Not linked to a release"
        for f in self.fields.values():
            base = "select select-bordered" if isinstance(f.widget, forms.Select) else "input input-bordered"
            f.widget.attrs.setdefault("class", f"{base} w-full")

    def clean_description(self):
        return self.cleaned_data["description"].strip()

    def clean_expense_date(self):
        d = self.cleaned_data["expense_date"]
        if d > date.today():
            raise forms.ValidationError("Expense date can't be in the future.")
        return d