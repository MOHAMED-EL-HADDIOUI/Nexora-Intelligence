import logging
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import List, Optional

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class EmailService:
    """SMTP email service for reports and notifications."""

    def _get_smtp(self) -> smtplib.SMTP:
        if not settings.SMTP_HOST:
            raise ValueError("SMTP_HOST is not configured")
        smtp = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT or 587)
        smtp.ehlo()
        smtp.starttls()
        if settings.SMTP_USER and settings.SMTP_PASSWORD:
            smtp.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        return smtp

    def send(
        self,
        to: List[str],
        subject: str,
        html_body: str,
        text_body: Optional[str] = None,
    ) -> bool:
        """Send an email. Returns True on success, False on failure."""
        if not settings.SMTP_HOST:
            logger.warning("SMTP not configured — skipping email send")
            return False

        from_addr = settings.EMAIL_FROM or settings.SMTP_USER or "noreply@nexora.app"
        from_name = settings.EMAIL_FROM_NAME or settings.APP_NAME

        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = f"{from_name} <{from_addr}>"
        msg["To"] = ", ".join(to)

        if text_body:
            msg.attach(MIMEText(text_body, "plain"))
        msg.attach(MIMEText(html_body, "html"))

        try:
            with self._get_smtp() as smtp:
                smtp.sendmail(from_addr, to, msg.as_string())
            logger.info(f"Email sent to {to}: {subject}")
            return True
        except Exception as e:
            logger.error(f"Failed to send email to {to}: {e}")
            return False

    def send_report(
        self,
        to: List[str],
        report_name: str,
        narrative: str,
        dashboard_url: Optional[str] = None,
    ) -> bool:
        """Send a scheduled report email with AI narrative."""
        dashboard_link = (
            f'<p><a href="{dashboard_url}" style="color:#6366f1">View Dashboard →</a></p>'
            if dashboard_url
            else ""
        )
        html = f"""
        <html><body style="font-family:sans-serif;max-width:600px;margin:0 auto;padding:20px">
          <h2 style="color:#1e1b4b">{report_name}</h2>
          <div style="background:#f8f7ff;border-left:4px solid #6366f1;padding:16px;border-radius:4px">
            <p style="margin:0;color:#374151">{narrative}</p>
          </div>
          {dashboard_link}
          <p style="color:#9ca3af;font-size:12px;margin-top:32px">
            Sent by Nexora Intelligence
          </p>
        </body></html>
        """
        return self.send(to=to, subject=f"Report: {report_name}", html_body=html)

    def send_anomaly_alert(
        self,
        to: List[str],
        metric_name: str,
        explanation: str,
        value: float,
        expected_range: str,
    ) -> bool:
        """Send an anomaly detection alert email."""
        html = f"""
        <html><body style="font-family:sans-serif;max-width:600px;margin:0 auto;padding:20px">
          <h2 style="color:#dc2626">⚠ Anomaly Detected: {metric_name}</h2>
          <table style="width:100%;border-collapse:collapse;margin:16px 0">
            <tr>
              <td style="padding:8px;background:#fef2f2;font-weight:bold">Observed Value</td>
              <td style="padding:8px;background:#fef2f2">{value:.4g}</td>
            </tr>
            <tr>
              <td style="padding:8px;font-weight:bold">Expected Range</td>
              <td style="padding:8px">{expected_range}</td>
            </tr>
          </table>
          <div style="background:#fffbeb;border-left:4px solid #f59e0b;padding:16px;border-radius:4px">
            <p style="margin:0;color:#374151">{explanation}</p>
          </div>
          <p style="color:#9ca3af;font-size:12px;margin-top:32px">
            Sent by Nexora Intelligence Anomaly Detection
          </p>
        </body></html>
        """
        return self.send(
            to=to, subject=f"⚠ Anomaly Alert: {metric_name}", html_body=html
        )


email_service = EmailService()
