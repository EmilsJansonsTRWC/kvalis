from django import forms


class SlotForm(forms.Form):
    start_at = forms.DateTimeField(
        label="Sākums", widget=forms.DateTimeInput(attrs={"type": "datetime-local"})
    )
    end_at = forms.DateTimeField(
        label="Beigas", widget=forms.DateTimeInput(attrs={"type": "datetime-local"})
    )