import logging
from django.conf import settings
from django.core.mail import EmailMultiAlternatives

logger = logging.getLogger(__name__)


def send_password_reset_otp_email(user_email: str, user_name: str, otp: str) -> bool:
    """
    Sends a security-hardened password reset email containing the 6-digit OTP.
    Includes plain text and responsive HTML alternatives.
    """
    subject = "Your Password Reset Verification Code - Muniim ERP"
    from_email = getattr(settings, "DEFAULT_FROM_EMAIL", "Muniim ERP <no-reply@muniim.com>")

    text_content = f"""Hello {user_name or 'User'},

We received a request to reset your password for your Muniim ERP account.
Your 6-digit verification code is:

{otp}

This code will expire in 10 minutes.

SECURITY NOTICE:
If you did not request this password reset, please ignore this email or contact your platform administrator immediately. Your account remains completely secure.

Regards,
Muniim ERP Team
"""

    html_content = f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Password Reset Code</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; background-color: #f7fafc; margin: 0; padding: 24px; }}
    .container {{ max-width: 520px; margin: 0 auto; background: #ffffff; border-radius: 8px; border: 1px solid #e2e8f0; padding: 36px; box-shadow: 0 2px 4px rgba(0,0,0,0.04); }}
    .logo {{ text-align: center; margin-bottom: 24px; }}
    .title {{ font-size: 20px; font-weight: 700; color: #1a202c; margin-bottom: 12px; text-align: center; }}
    .message {{ font-size: 15px; color: #4a5568; line-height: 1.6; margin-bottom: 20px; }}
    .otp-box {{ background-color: #edf2f7; border: 2px dashed #cbd5e0; border-radius: 8px; padding: 20px; text-align: center; margin: 24px 0; }}
    .otp-code {{ font-size: 34px; font-weight: 800; letter-spacing: 8px; color: #2b6cb0; font-family: monospace, Courier; margin-left: 8px; }}
    .expiry {{ font-size: 13px; color: #718096; margin-top: 8px; }}
    .warning {{ font-size: 12px; color: #718096; border-top: 1px solid #edf2f7; padding-top: 18px; margin-top: 28px; line-height: 1.5; }}
  </style>
</head>
<body>
  <div class="container">
    <div class="title">Password Reset Request</div>
    <div class="message">
      Hello <strong>{user_name or 'User'}</strong>,<br><br>
      We received a request to reset your Muniim ERP password. Please use the 6-digit verification code below to verify your identity:
    </div>
    <div class="otp-box">
      <div class="otp-code">{otp}</div>
      <div class="expiry">Expires in 10 minutes &bull; Single-use only</div>
    </div>
    <div class="warning">
      <strong>Didn't request this?</strong> If you did not make this request, someone may have entered your email by mistake. You can safely ignore this email; no changes have been made to your password or account.
    </div>
  </div>
</body>
</html>
"""

    try:
        msg = EmailMultiAlternatives(subject, text_content, from_email, [user_email])
        msg.attach_alternative(html_content, "text/html")
        msg.send(fail_silently=False)
        return True
    except Exception as exc:
        logger.exception("Failed to send password reset OTP email to %s: %s", user_email, exc)
        return False
