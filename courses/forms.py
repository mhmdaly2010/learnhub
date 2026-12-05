from django import forms
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.core.exceptions import ValidationError

from .i18n import UI

User = get_user_model()


class LoginForm(forms.Form):
    identifier = forms.CharField(max_length=150)
    password = forms.CharField(widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}))
    remember = forms.BooleanField(required=False, initial=True)

    def __init__(self, *args, request=None, lang="ar", **kwargs):
        self.request = request
        self.lang = lang
        self.user = None
        super().__init__(*args, **kwargs)
        t = UI[lang]
        self.fields["identifier"].label = t["auth_identifier_label"]
        self.fields["identifier"].widget.attrs.update({
            "placeholder": t["auth_identifier_ph"],
            "autocomplete": "username",
            "dir": "auto",
        })
        self.fields["password"].label = t["auth_password_label"]
        self.fields["remember"].label = t["auth_remember"]

    def clean(self):
        cleaned = super().clean()
        ident = (cleaned.get("identifier") or "").strip()
        pw = cleaned.get("password")
        if not ident or not pw:
            return cleaned

        t = UI[self.lang]
        user = authenticate(self.request, username=ident, password=pw)
        if user is None:
            candidate = (
                User.objects.filter(email__iexact=ident).first()
                or User.objects.filter(username__iexact=ident).first()
            )
            if candidate is not None:
                if not candidate.is_active and candidate.check_password(pw):
                    raise ValidationError(t["auth_inactive"])
                user = authenticate(self.request, username=candidate.username, password=pw)
        if user is None:
            raise ValidationError(t["auth_bad_creds"])
        if not user.is_active:
            raise ValidationError(t["auth_inactive"])
        self.user = user
        return cleaned


class RegisterForm(forms.Form):
    username = forms.CharField(min_length=3, max_length=30, validators=[UnicodeUsernameValidator()])
    email = forms.EmailField(max_length=254)
    first_name = forms.CharField(max_length=80, required=False)
    password1 = forms.CharField(widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    password2 = forms.CharField(widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))

    def __init__(self, *args, lang="ar", **kwargs):
        self.lang = lang
        super().__init__(*args, **kwargs)
        t = UI[lang]
        self.fields["username"].label = t["auth_username_label"]
        self.fields["username"].widget.attrs.update({"autocomplete": "username", "dir": "ltr"})
        self.fields["email"].label = t["auth_email_label"]
        self.fields["email"].widget.attrs.update({"autocomplete": "email", "dir": "ltr"})
        self.fields["first_name"].label = t["auth_name_label"]
        self.fields["first_name"].widget.attrs.update({"placeholder": t["auth_name_ph"], "dir": "auto"})
        self.fields["password1"].label = t["auth_password_label"]
        self.fields["password2"].label = t["auth_password_confirm_label"]

    def clean_username(self):
        username = (self.cleaned_data.get("username") or "").strip()
        if User.objects.filter(username__iexact=username).exists():
            raise ValidationError(UI[self.lang]["auth_username_taken"])
        return username

    def clean_email(self):
        email = (self.cleaned_data.get("email") or "").strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError(UI[self.lang]["auth_email_taken"])
        return email

    def clean(self):
        cleaned = super().clean()
        p1 = cleaned.get("password1")
        p2 = cleaned.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", UI[self.lang]["auth_pw_mismatch"])
            return cleaned
        if p1:
            dummy = User(
                username=cleaned.get("username") or "",
                email=cleaned.get("email") or "",
                first_name=cleaned.get("first_name") or "",
            )
            try:
                validate_password(p1, user=dummy)
            except ValidationError as exc:
                self.add_error("password1", exc)
        return cleaned

    def save(self):
        return User.objects.create_user(
            username=self.cleaned_data["username"],
            email=self.cleaned_data["email"],
            password=self.cleaned_data["password1"],
            first_name=(self.cleaned_data.get("first_name") or "").strip(),
        )


class ProfileForm(forms.Form):
    first_name = forms.CharField(max_length=80, required=False)
    email = forms.EmailField(max_length=254)

    def __init__(self, *args, user, lang="ar", **kwargs):
        self.user = user
        self.lang = lang
        kwargs.setdefault("initial", {"first_name": user.first_name, "email": user.email})
        super().__init__(*args, **kwargs)
        t = UI[lang]
        self.fields["first_name"].label = t["auth_name_label"]
        self.fields["first_name"].widget.attrs.update({"placeholder": t["auth_name_ph"], "dir": "auto"})
        self.fields["email"].label = t["auth_email_label"]
        self.fields["email"].widget.attrs.update({"dir": "ltr"})

    def clean_email(self):
        email = (self.cleaned_data.get("email") or "").strip().lower()
        if User.objects.filter(email__iexact=email).exclude(pk=self.user.pk).exists():
            raise ValidationError(UI[self.lang]["auth_email_taken"])
        return email

    def save(self):
        self.user.first_name = (self.cleaned_data.get("first_name") or "").strip()
        self.user.email = self.cleaned_data["email"]
        self.user.save(update_fields=["first_name", "email"])
        return self.user
