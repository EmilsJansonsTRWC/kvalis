from django import forms


class GroupForm(forms.Form):
    name = forms.CharField(label="Grupas nosaukums", max_length=100)


class JoinForm(forms.Form):
    code = forms.CharField(label="Uzaicinājuma kods", max_length=20)