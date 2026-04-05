from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.core.mail import send_mail
from django.conf import settings
from ..forms import ContactForm

class ContactAPIView(APIView):
    """
    Handle contact form submissions.
    Expects POST with {email, subject, message, priority}
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        form = ContactForm(request.data)
        if not form.is_valid():
            return Response({'error': 'Invalid data', 'details': form.errors}, status=400)

        data = form.cleaned_data
        email = data['email']
        subject = data['subject']
        message = data['message']
        priority = data.get('priority', 'normal')

        full_subject = f"[{priority.upper()}] {subject}"

        try:
            send_mail(
                full_subject,
                f"From: {email}\n\n{message}",
                settings.DEFAULT_FROM_EMAIL,
                [settings.SUPPORT_EMAIL],
                fail_silently=False,
            )
            return Response({'success': True, 'message': 'Message sent successfully'})
        except Exception as e:
            return Response({'error': str(e)}, status=500)