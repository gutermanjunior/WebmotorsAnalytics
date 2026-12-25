import io
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import MagicMock, patch
from urllib.parse import parse_qs

import pytest

from webmotors_analytics.config import load_config
from webmotors_analytics.models import Observation
from webmotors_analytics.notifier import Notifier


@pytest.fixture
def config(tmp_path, monkeypatch):
    # Nenhum teste usa valores reais ou faz solicitações externas.
    for key in (
        "TELEGRAM_TOKEN",
        "TELEGRAM_CHAT_ID",
        "EMAIL_CONTA",
        "EMAIL_SENHA",
        "EMAIL_DESTINO",
    ):
        monkeypatch.delenv(key, raising=False)
    config = load_config(Path(__file__).parents[1] / "config/config.toml")
    (tmp_path / ".env").write_text(
        "TELEGRAM_TOKEN=FAKE_TOKEN\nTELEGRAM_CHAT_ID=123\n"
        "EMAIL_CONTA=test@example.invalid\nEMAIL_SENHA=FAKE_PASSWORD\n"
        "EMAIL_DESTINO=recipient@example.invalid\n"
    )
    return replace(config, project_dir=tmp_path)


def observations():
    now = datetime(2026, 12, 25, 13, 23, tzinfo=UTC)
    return Observation(now, 43), Observation(now, 44)


def test_both_channels_confirmed(config, caplog):
    with (
        patch("webmotors_analytics.notifier.urlopen") as http,
        patch("webmotors_analytics.notifier.smtplib.SMTP_SSL") as smtp,
        caplog.at_level("INFO"),
    ):
        response = MagicMock(wraps=io.BytesIO(b'{"ok": true}'))
        response.status = 200
        http.return_value.__enter__.return_value = response
        server = smtp.return_value.__enter__.return_value
        server.send_message.return_value = {}
        Notifier(config).notify_change(*observations())
        request = http.call_args.args[0]
        assert request.full_url.endswith("/botFAKE_TOKEN/sendMessage")
        data = parse_qs(request.data.decode())
        assert data["chat_id"] == ["123"]
        assert "43 → 44 (+1)" in data["text"][0]
        server.login.assert_called_once_with("test@example.invalid", "FAKE_PASSWORD")
        mail = server.send_message.call_args.args[0]
        assert "43 → 44 (+1)" in mail.get_content()
        assert "envio aceito pela API" in caplog.text
        assert "envio aceito pelo servidor" in caplog.text


def test_failed_telegram_does_not_block_email_or_expose_token(config, caplog):
    with (
        patch(
            "webmotors_analytics.notifier.urlopen", side_effect=OSError("FAKE_TOKEN")
        ) as http,
        patch("webmotors_analytics.notifier.smtplib.SMTP_SSL") as smtp,
    ):
        smtp.return_value.__enter__.return_value.send_message.return_value = {}
        Notifier(config).notify_change(*observations())
        http.assert_called_once()
        smtp.assert_called_once()
        assert "envio não confirmado" in caplog.text
        assert "FAKE_TOKEN" not in caplog.text


def test_disabled_channels_and_unchanged(config):
    with (
        patch("webmotors_analytics.notifier.urlopen") as http,
        patch("webmotors_analytics.notifier.smtplib.SMTP_SSL") as smtp,
    ):
        notifier = Notifier(
            replace(config, telegram_enabled=False, email_enabled=False)
        )
        notifier.notify_change(*observations())
        notifier = Notifier(config)
        previous, _ = observations()
        notifier.notify_change(previous, previous)
        http.assert_not_called()
        smtp.assert_not_called()


def test_missing_config_disables_channels(config, caplog):
    (config.project_dir / ".env").unlink()
    with (
        patch("webmotors_analytics.notifier.urlopen") as http,
        patch("webmotors_analytics.notifier.smtplib.SMTP_SSL") as smtp,
    ):
        Notifier(config).notify_change(*observations())
        http.assert_not_called()
        smtp.assert_not_called()
        assert "configuração incompleta" in caplog.text


def test_api_rejection_and_smtp_refusal_are_not_success(config, caplog):
    with (
        patch("webmotors_analytics.notifier.urlopen") as http,
        patch("webmotors_analytics.notifier.smtplib.SMTP_SSL") as smtp,
        caplog.at_level("INFO"),
    ):
        response = MagicMock(wraps=io.BytesIO(b'{"ok": false}'))
        response.status = 200
        http.return_value.__enter__.return_value = response
        smtp.return_value.__enter__.return_value.send_message.return_value = {
            "private@example.invalid": (550, b"rejected")
        }
        Notifier(config).notify_change(*observations())
        assert caplog.text.count("envio não confirmado") == 2
        assert "envio aceito" not in caplog.text
        assert "private@example.invalid" not in caplog.text


def test_lifecycle_messages_are_telegram_only(config):
    first, last = observations()
    with (
        patch.object(Notifier, "_send_telegram") as telegram,
        patch.object(Notifier, "_send_email") as email,
    ):
        notifier = Notifier(config)
        notifier.notify_startup(first, 60)
        notifier.notify_manual_shutdown(first, last, 3671)
        notifier.notify_manual_shutdown(None, None, 12)
        assert telegram.call_count == 3
        startup, shutdown, cancelled = [c.args[0] for c in telegram.call_args_list]
        assert "v0.2.1" in startup
        assert "Visualizações atuais: 43" in startup
        assert "Intervalo nominal: 60 s" in startup
        assert "Último contador observado: 44" in shutdown
        assert "Variação da sessão: +1" in shutdown
        assert "1h 01min 11s" in shutdown
        assert "indisponíveis" in cancelled
        assert "0h 00min 12s" in cancelled
        email.assert_not_called()


@pytest.mark.parametrize(
    "startup, shutdown, count", [(False, False, 0), (True, False, 1), (False, True, 1)]
)
def test_lifecycle_flags_are_independent(config, startup, shutdown, count):
    first, last = observations()
    config = replace(config, notify_startup=startup, notify_manual_shutdown=shutdown)
    with patch.object(Notifier, "_send_telegram") as telegram:
        notifier = Notifier(config)
        notifier.notify_startup(first, 60)
        notifier.notify_manual_shutdown(first, last, 0)
        assert telegram.call_count == count
        notifier.notify_change(first, first)  # still silent


def test_lifecycle_disabled_telegram_and_send_failure(config, caplog):
    first, last = observations()
    with patch.object(
        Notifier, "_send_telegram", side_effect=OSError("FAKE_TOKEN")
    ) as telegram:
        notifier = Notifier(replace(config, telegram_enabled=False))
        notifier.notify_startup(first, 60)
        notifier.notify_manual_shutdown(first, last, 0)
        telegram.assert_not_called()
        notifier = Notifier(config)
        notifier.notify_startup(first, 60)
        notifier.notify_manual_shutdown(first, last, 0)
        assert telegram.call_count == 2
        assert caplog.text.count("envio não confirmado") == 2
        assert "FAKE_TOKEN" not in caplog.text
