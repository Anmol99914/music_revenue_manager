import re
from django import forms
from .models import Artist

class ArtistForm(forms.ModelForm):
    class Meta:
        model = Artist
        fields = ["name", "bio", "email", "phone"]
        widgets = {"bio": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, workspace, **kwargs):
        super().__init__(*args, **kwargs)
        self.workspace = workspace
        for f in self.fields.values():
            css = "textarea textarea-bordered w-full" if isinstance(f.widget, forms.Textarea) else "input input-bordered w-full"
            f.widget.attrs.setdefault("class", css)

    
    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if len(name) < 2:
            raise forms.ValidationError("Name must be at least 2 characters.")
        qs = Artist.objects.filter(workspace=self.workspace, name__iexact=name)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("An artist with this name already exists in this workspace.")
        return name

    def clean_email(self):
        return self.cleaned_data.get("email", "").strip().lower()

    def clean_phone(self):
        raw = self.cleaned_data.get("phone", "").strip()
        if not raw:
            return ""
        digits = re.sub(r"[\s\-()]", "", raw)
        if digits.startswith("+977"):
            digits = digits[4:]
        elif digits.startswith("977") and len(digits) == 13:
            digits = digits[3:]
        if re.fullmatch(r"9[678]\d{8}", digits):   # mobile, e.g. 98XXXXXXXX
            return digits
        if re.fullmatch(r"0\d{8}", digits):        # landline, e.g. 01XXXXXXX
            return digits
        raise forms.ValidationError(
            "Enter a valid Nepali number: 10-digit mobile (98XXXXXXXX) or landline with area code (01XXXXXXX)."
        )