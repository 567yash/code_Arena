import smtplib
from email.message import EmailMessage
import os

def send_otp_email(to_email, otp):
    mail_server = os.getenv("MAIL_SERVER")
    mail_port = int(os.getenv("MAIL_PORT", 587))
    mail_username = os.getenv("MAIL_USERNAME")
    mail_password = os.getenv("MAIL_PASSWORD")
    mail_sender = os.getenv("MAIL_DEFAULT_SENDER") or mail_username
    if not all([mail_server, mail_username, mail_password, mail_sender]):
        raise RuntimeError("SMTP email settings are incomplete.")

    msg = EmailMessage()
    msg['Subject'] = "Verify your CodeArena Account"
    msg['From'] = mail_sender
    msg['To'] = to_email

    html_content = f"""
    <html>
      <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
        <div style="max-width: 600px; margin: 0 auto; border: 1px solid #ddd; padding: 20px; border-radius: 8px;">
          <h2 style="color: #4a90e2;">Welcome to CodeArena!</h2>
          <p>Please use the following OTP to complete your registration:</p>
          <div style="font-size: 24px; font-weight: bold; text-align: center; margin: 20px 0; padding: 10px; background: #f4f4f4; border-radius: 4px;">
            {otp}
          </div>
          <p>This code expires in 5 minutes. Do not share this code with anyone.</p>
          <p>If you did not request this, please ignore this email.</p>
        </div>
      </body>
    </html>
    """
    msg.set_content(f"Your OTP is {otp}. It expires in 5 minutes.")
    msg.add_alternative(html_content, subtype='html')

    with smtplib.SMTP(mail_server, mail_port, timeout=15) as server:
        server.starttls()
        server.login(mail_username, mail_password)
        server.send_message(msg)
