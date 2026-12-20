"""Forms for entering availability (half-hour precision)."""
from django import forms

from .models import RecurringAvailability


class SlotForm(forms.Form):
    start_at = forms.DateTimeField(
        label="Sākums",
        widget=forms.DateTimeInput(attrs={"type": "datetime-local", "step": 1800}),
    )
    end_at = forms.DateTimeField(
        label="Beigas",
        widget=forms.DateTimeInput(attrs={"type": "datetime-local", "step": 1800}),
    )


class RuleForm(forms.Form):
    weekday = forms.TypedChoiceField(
        label="Diena",
        choices=RecurringAvailability.Weekday.choices,
        coerce=int,
    )
    start_time = forms.TimeField(
        label="No", widget=forms.TimeInput(attrs={"type": "time", "step": 1800})
    )
    end_time = forms.TimeField(
        label="Līdz", widget=forms.TimeInput(attrs={"type": "time", "step": 1800})
    )