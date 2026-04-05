from django.shortcuts import render
from django.views.generic import TemplateView

class HelpView(TemplateView):
    template_name = 'help.html'

class PrivacyView(TemplateView):
    template_name = 'privacy.html'

class TermsView(TemplateView):
    template_name = 'terms.html'

class ContactView(TemplateView):
    template_name = 'contact.html'