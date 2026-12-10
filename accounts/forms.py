from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm

User = get_user_model()


class RegisterForm(UserCreationForm):
    """Reģistrācijas forma ar obligātu e-pastu (FR-01)."""

    email = forms.EmailField(label="E-pasts")

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email")


class ProfileForm(forms.ModelForm):
    """Lietotāja profila rediģēšana (FR-03)."""

    email = forms.EmailField(label="E-pasts")

    class Meta:
        model = User
        fields = ("username", "email")