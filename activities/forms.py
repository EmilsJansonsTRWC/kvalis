from django import forms

from .services import MAX_DURATION, MIN_DURATION, MIN_PARTICIPANTS


class ActivityForm(forms.Form):
    title = forms.CharField(label="Nosaukums", max_length=150)
    description = forms.CharField(
        label="Apraksts", required=False, widget=forms.Textarea(attrs={"rows": 3})
    )
    duration_min = forms.IntegerField(
        label="Ilgums (minūtēs)",
        min_value=MIN_DURATION,
        max_value=MAX_DURATION,
        initial=120,
    )
    min_participants = forms.IntegerField(
        label="Minimālais dalībnieku skaits",
        min_value=MIN_PARTICIPANTS,
        initial=2,
        help_text=(
            "Cik dalībnieku pietiek, lai aktivitāti rīkotu. Plānotājs meklēs laiku, "
            "kad var piedalīties pēc iespējas vairāk ieinteresēto."
        ),
    )
    deadline = forms.DateTimeField(
        label="Jānotiek līdz (nav obligāti)",
        required=False,
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}),
        help_text="Plānotājs meklēs laiku tikai līdz šim brīdim.",
    )