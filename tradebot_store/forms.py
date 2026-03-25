from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from .models import ContactInquiry


class RegisterForm(UserCreationForm):
    email = forms.EmailField(required=True)

    class Meta:
        model = User
        fields = ('username', 'email', 'password1', 'password2')


class ContactForm(forms.ModelForm):
    class Meta:
        model = ContactInquiry
        fields = ['name', 'email', 'subject', 'message']
        widgets = {
            'message': forms.Textarea(attrs={'rows': 5}),
        }


class MpesaCheckoutForm(forms.Form):
    phone_number = forms.CharField(max_length=20, help_text='Use a Safaricom number in format 2547XXXXXXXX or 07XXXXXXXX.')

    def clean_phone_number(self):
        phone = self.cleaned_data['phone_number'].strip().replace('+', '')
        if phone.startswith('07'):
            phone = '254' + phone[1:]
        elif phone.startswith('7'):
            phone = '254' + phone
        if not phone.startswith('2547') or len(phone) != 12:
            raise forms.ValidationError('Enter a valid Safaricom number in format 2547XXXXXXXX.')
        return phone
