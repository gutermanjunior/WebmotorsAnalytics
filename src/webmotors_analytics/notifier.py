"""Notificações independentes, somente de saída, sem expor credenciais."""

from __future__ import annotations

import json
import logging
import os
import smtplib
import ssl
from datetime import datetime
from email.message import EmailMessage
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from dotenv import load_dotenv

from webmotors_analytics import __version__
from webmotors_analytics.config import AppConfig
from webmotors_analytics.models import Observation

LOGGER = logging.getLogger(__name__)


class Notifier:
    def __init__(self, config: AppConfig) -> None:
        load_dotenv(config.project_dir / ".env", override=False)
        self._token = os.getenv("TELEGRAM_TOKEN", "").strip()
        self._chat = os.getenv("TELEGRAM_CHAT_ID", "").strip()
        self._email = os.getenv("EMAIL_CONTA", "").strip()
        self._password = os.getenv("EMAIL_SENHA", "")
        self._destination = os.getenv("EMAIL_DESTINO", "").strip()
        self.telegram_enabled = config.telegram_enabled and bool(
            self._token and self._chat
        )
        self.email_enabled = config.email_enabled and bool(
            self._email and self._password and self._destination
        )
        self._url = config.url
        self._notify_startup = config.notify_startup
        self._notify_manual_shutdown = config.notify_manual_shutdown
        if config.telegram_enabled and not self.telegram_enabled:
            LOGGER.warning("Telegram desativado: configuração incompleta.")
        if config.email_enabled and not self.email_enabled:
            LOGGER.warning("E-mail desativado: configuração incompleta.")

    def _send_telegram(self, message: str) -> None:
        request = Request(
            f"https://api.telegram.org/bot{self._token}/sendMessage",
            data=urlencode({"chat_id": self._chat, "text": message}).encode(),
            method="POST",
        )
        with urlopen(request, timeout=10) as response:
            if not 200 <= response.status < 300:
                raise RuntimeError("HTTP não confirmado")
            if json.load(response).get("ok") is not True:
                raise RuntimeError("Telegram não confirmou o envio")

    def _send_email(self, subject: str, message: str) -> None:
        mail = EmailMessage()
        mail["Subject"] = subject
        mail["From"] = self._email
        mail["To"] = self._destination
        mail.set_content(message)
        with smtplib.SMTP_SSL(
            "smtp.gmail.com", 465, timeout=15, context=ssl.create_default_context()
        ) as smtp:
            smtp.login(self._email, self._password)
            if smtp.send_message(mail):
                raise RuntimeError("SMTP recusou destinatário")

    def _notify_telegram(self, message: str) -> None:
        if not self.telegram_enabled:
            return
        try:
            self._send_telegram(message)
        except Exception as exc:
            # A exceção textual pode conter o token ou a URL.
            LOGGER.warning("Telegram: envio não confirmado (%s).", type(exc).__name__)
        else:
            LOGGER.info("Telegram: envio aceito pela API.")

    def notify_startup(self, current: Observation, interval_seconds: float) -> None:
        if not self._notify_startup or not self.telegram_enabled:
            return
        self._notify_telegram(
            f"🚘 WebmotorsAnalytics v{__version__}\n"
            "🟢 Monitoramento iniciado\n"
            f"Visualizações atuais: {current.views}\n"
            "Variação da sessão: +0\n"
            f"Intervalo nominal: {interval_seconds:g} s\n"
            f"Data: {current.timestamp:%d/%m/%Y %H:%M:%S %z}"
        )

    def notify_manual_shutdown(
        self,
        first: Observation | None,
        last: Observation | None,
        elapsed_seconds: int,
    ) -> None:
        if not self._notify_manual_shutdown or not self.telegram_enabled:
            return
        hours, remainder = divmod(elapsed_seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        duration = f"{hours}h {minutes:02d}min {seconds:02d}s"
        if first is not None and last is not None:
            details = (
                f"Último contador observado: {last.views}\n"
                f"Variação da sessão: {last.views - first.views:+d}\n"
                f"Tempo de monitoramento: {duration}\n"
            )
        else:
            details = (
                "Nenhuma leitura válida nesta sessão.\n"
                "Contador e variação: indisponíveis\n"
                f"Tempo de inicialização: {duration}\n"
            )
        now = datetime.now().astimezone()
        self._notify_telegram(
            f"🚘 WebmotorsAnalytics v{__version__}\n"
            "🔴 Encerramento manual (Ctrl+C)\n"
            f"{details}"
            f"Data: {now:%d/%m/%Y %H:%M:%S %z}"
        )

    def notify_change(self, previous: Observation, current: Observation) -> None:
        delta = current.views - previous.views
        if delta == 0:
            return
        subject = f"WebmotorsAnalytics — visualizações ({delta:+d})"
        message = (
            f"{subject}\n"
            f"Visualizações: {previous.views} → {current.views} ({delta:+d})\n"
            f"Detectado em: {current.timestamp:%d/%m/%Y %H:%M:%S %z}\n"
            f"{self._url}"
        )
        # Cada serviço é independente. Não registre a exceção textual/URL,
        # pois ela pode conter o token ou os endereços privados.
        self._notify_telegram(message)
        if self.email_enabled:
            try:
                self._send_email(subject, message)
            except Exception as exc:
                LOGGER.warning("E-mail: envio não confirmado (%s).", type(exc).__name__)
            else:
                LOGGER.info("E-mail: envio aceito pelo servidor SMTP.")
