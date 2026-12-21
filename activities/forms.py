"""Forms for creating and editing activities."""
from django import forms
from .services import DURATION_STEP, MAX_DURATION, MAX_WAIT_DAYS, MIN_DURATION, MIN_PARTICIPANTS

from .services import DURATION_STEP, MAX_DURATION, MIN_DURATION, MIN_PARTICIPANTS


def duration_label(minutes: int) -> str:
    """Human readable duration, e.g. 90 -> '1 h 30 min'."""
    hours, rest = divmod(minutes, 60)
    if hours and rest:
        return f"{hours} h {rest} min"
    return f"{hours} h" if hours else f"{rest} min"


DURATION_CHOICES = [
    (minutes, duration_label(minutes))
    for minutes in range(MIN_DURATION, MAX_DURATION + 1, DURATION_STEP)
]


class ActivityForm(forms.Form):
    title = forms.CharField(label="Nosaukums", max_length=150)
    description = forms.CharField(
        label="Apraksts", required=False, widget=forms.Textarea(attrs={"rows": 3})
    )
    duration_min = forms.TypedChoiceField(
        label="Ilgums",
        choices=DURATION_CHOICES,
        coerce=int,
        initial=120,
    )
    min_participants = forms.IntegerField(
        label="Minimālais dalībnieku skaits (nav obligāts)",
        required=False,
        min_value=MIN_PARTICIPANTS,
        help_text=(
            "Ja atstāsi tukšu, plānotājs meklēs laiku, kad var piedalīties visi "
            "ieinteresētie. Ja norādīsi skaitu, pietiks ar tik daudziem dalībniekiem."
        ),
    )
    deadline = forms.DateTimeField(
        label="Jānotiek līdz (nav obligāti)",
        required=False,
        widget=forms.DateTimeInput(
            format="%Y-%m-%dT%H:%M", attrs={"type": "datetime-local", "step": 1800}
        ),
        help_text="Plānotājs meklēs laiku tikai līdz šim brīdim.",
    )
    max_wait_days = forms.IntegerField(
        label="Gaidīt papildu dalībniekus līdz (dienas, nav obligāti)",
        required=False,
        min_value=0,
        max_value=MAX_WAIT_DAYS,
        help_text=(
            "Plānotājs ņems pirmo laiku, kad pietiek dalībnieku, un gaidīs vairāk "
            "cilvēku ne ilgāk par šo dienu skaitu. 0 nozīmē: bez gaidīšanas."
        ),
    )
    window_start = forms.TimeField(
        label="Dienas laiks no (nav obligāti)",
        required=False,
        widget=forms.TimeInput(format="%H:%M", attrs={"type": "time", "step": 1800}),
    )
    window_end = forms.TimeField(
        label="Dienas laiks līdz (nav obligāti)",
        required=False,
        widget=forms.TimeInput(format="%H:%M", attrs={"type": "time", "step": 1800}),
        help_text=(
            "Piemēram, 14:00 līdz 17:00: aktivitāte notiks tikai šajā dienas laikā. "
            "Ja beigas ir agrāk par sākumu, laiks šķērso pusnakti (22:00 līdz 02:00)."
        ),
    )

    def clean(self):
        data = super().clean()
        start, end = data.get("window_start"), data.get("window_end")
        if (start is None) != (end is None):
            raise forms.ValidationError(
                "Norādi gan dienas laika sākumu, gan beigas (vai atstāj abus tukšus)."
            )
        return data