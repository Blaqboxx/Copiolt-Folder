"""Multi-channel notification system for crypto trading alerts."""
import smtplib
import winsound
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional
from loguru import logger
from plyer import notification
import requests
from twilio.rest import Client


class NotificationManager:
    """Manages all notification channels: desktop, Discord, email, SMS, and sound."""
    
    def __init__(self, config):
        """Initialize notification manager with configuration.
        
        Args:
            config: Configuration object with notification settings
        """
        self.config = config
        self.twilio_client = None
        self._discord_session = requests.Session()
        
        # Initialize Twilio if SMS is enabled
        if (config.ENABLE_SMS_ALERTS and 
            config.TWILIO_ACCOUNT_SID and 
            config.TWILIO_AUTH_TOKEN):
            try:
                self.twilio_client = Client(
                    config.TWILIO_ACCOUNT_SID,
                    config.TWILIO_AUTH_TOKEN
                )
            except Exception as e:
                logger.error(f"Failed to initialize Twilio client: {e}")
    
    def send_notification(self, title: str, message: str, 
                         priority: str = "normal", sound_type: str = "default"):
        """Send notification through all enabled channels.
        
        Args:
            title: Notification title
            message: Notification message
            priority: Priority level (low, normal, high, critical)
            sound_type: Type of sound alert (default, urgent, success)
        """
        logger.info(f"[{priority.upper()}] {title}: {message}")
        
        # Desktop notification
        if self.config.ENABLE_DESKTOP_NOTIFICATIONS:
            self._send_desktop_notification(title, message)

        # Discord notification (webhook)
        if getattr(self.config, 'ENABLE_DISCORD_NOTIFICATIONS', False):
            self._send_discord_webhook(title, message, priority)
        
        # Sound alert
        if self.config.ENABLE_SOUND_ALERTS:
            self._play_sound_alert(priority, sound_type)
        
        # Email alert (for important notifications)
        if self.config.ENABLE_EMAIL_ALERTS and priority in ['high', 'critical']:
            self._send_email_alert(title, message, priority)
        
        # SMS alert (for critical notifications only)
        if self.config.ENABLE_SMS_ALERTS and priority == 'critical':
            self._send_sms_alert(title, message)

    def _send_discord_webhook(self, title: str, message: str, priority: str):
        """Send a message to Discord via webhook.

        Uses an embed for better readability.
        """
        url = getattr(self.config, 'DISCORD_WEBHOOK_URL', '') or ''
        if not url.strip():
            logger.debug('Discord notifications enabled but DISCORD_WEBHOOK_URL is empty')
            return

        color_map = {
            'low': 0x95A5A6,       # gray
            'normal': 0x3498DB,    # blue
            'high': 0xF1C40F,      # yellow
            'critical': 0xE74C3C,  # red
        }
        color = int(color_map.get(priority, 0x3498DB))

        # Discord limits: embed description max 4096; keep it safe.
        description = (message or '').strip()
        if len(description) > 3900:
            description = description[:3900] + "\n…(truncated)"

        payload = {
            'embeds': [
                {
                    'title': str(title)[:256],
                    'description': description,
                    'color': color,
                }
            ]
        }

        try:
            resp = self._discord_session.post(url, json=payload, timeout=10)
            if resp.status_code >= 400:
                logger.warning(f"Discord webhook failed: HTTP {resp.status_code} - {resp.text[:200]}")
            else:
                logger.debug('Discord webhook sent')
        except Exception as e:
            logger.warning(f"Discord webhook send failed: {e}")
    
    def _send_desktop_notification(self, title: str, message: str):
        """Send desktop notification.
        
        Args:
            title: Notification title
            message: Notification message
        """
        try:
            notification.notify(
                title=title,
                message=message,
                app_name='Crypto Trading Bot',
                timeout=10
            )
            logger.debug("Desktop notification sent")
        except Exception as e:
            logger.error(f"Failed to send desktop notification: {e}")
    
    def _play_sound_alert(self, priority: str, sound_type: str):
        """Play sound alert based on priority and type.
        
        Args:
            priority: Priority level
            sound_type: Type of sound
        """
        try:
            # Map priority to sound frequency and duration
            sound_config = {
                'low': (800, 200),
                'normal': (1000, 400),
                'high': (1500, 600),
                'critical': (2000, 1000)
            }
            
            freq, duration = sound_config.get(priority, (1000, 400))
            
            # Play beep sound on Windows
            winsound.Beep(freq, duration)
            
            # For urgent/critical, play multiple beeps
            if priority == 'critical':
                for _ in range(2):
                    winsound.Beep(freq, 200)
            
            logger.debug(f"Sound alert played: {priority}")
        except Exception as e:
            logger.error(f"Failed to play sound alert: {e}")
    
    def _send_email_alert(self, title: str, message: str, priority: str):
        """Send email alert.
        
        Args:
            title: Email subject
            message: Email body
            priority: Priority level
        """
        try:
            if not self.config.EMAIL_SENDER or not self.config.EMAIL_PASSWORD:
                logger.warning("Email credentials not configured")
                return
            
            # Create message
            msg = MIMEMultipart()
            msg['From'] = self.config.EMAIL_SENDER
            msg['To'] = self.config.EMAIL_RECIPIENT
            msg['Subject'] = f"[{priority.upper()}] {title}"
            
            # Email body with HTML formatting
            html_body = f"""
            <html>
                <head></head>
                <body>
                    <h2 style="color: {'#d32f2f' if priority == 'critical' else '#1976d2'};">
                        {title}
                    </h2>
                    <p>{message}</p>
                    <hr>
                    <p style="color: #666; font-size: 12px;">
                        Sent by Crypto Trading Bot
                    </p>
                </body>
            </html>
            """
            
            msg.attach(MIMEText(html_body, 'html'))
            
            # Send email
            with smtplib.SMTP(self.config.SMTP_SERVER, self.config.SMTP_PORT) as server:
                server.starttls()
                server.login(self.config.EMAIL_SENDER, self.config.EMAIL_PASSWORD)
                server.send_message(msg)
            
            logger.info(f"Email alert sent to {self.config.EMAIL_RECIPIENT}")
        except Exception as e:
            logger.error(f"Failed to send email alert: {e}")
    
    def _send_sms_alert(self, title: str, message: str):
        """Send SMS alert via Twilio.
        
        Args:
            title: SMS title
            message: SMS body
        """
        try:
            if not self.twilio_client:
                logger.warning("Twilio client not initialized")
                return
            
            sms_body = f"{title}\n\n{message}"
            
            self.twilio_client.messages.create(
                body=sms_body,
                from_=self.config.TWILIO_PHONE_FROM,
                to=self.config.TWILIO_PHONE_TO
            )
            
            logger.info(f"SMS alert sent to {self.config.TWILIO_PHONE_TO}")
        except Exception as e:
            logger.error(f"Failed to send SMS alert: {e}")
    
    def notify_buy_opportunity(
        self,
        symbol: str,
        price: float,
        profit_score: float,
        recommendation: str,
        tp_percent: Optional[float] = None,
        sl_percent: Optional[float] = None,
        rsi: Optional[float] = None,
        ema_fast: Optional[float] = None,
        ema_slow: Optional[float] = None,
        volume_above_avg: Optional[bool] = None,
        bullish_trend: Optional[bool] = None,
        max_hold_minutes: Optional[int] = None,
        risk_usd: Optional[float] = None,
        position_size_usd: Optional[float] = None,
        leverage: Optional[float] = None,
    ):
        """Send notification for buy opportunity.
        
        Args:
            symbol: Cryptocurrency symbol
            price: Current price
            profit_score: Profit potential score
            recommendation: Trading recommendation
        """

        title = f"🚀 Buy Opportunity: {symbol}"

        lines = [
            f"Symbol: {symbol}",
            f"Price: ${price:,.2f}",
            f"Profit Score: {profit_score}/100",
            f"Recommendation: {recommendation}",
        ]

        if ema_fast is not None and ema_slow is not None:
            lines.append(f"EMA(fast/slow): {ema_fast} / {ema_slow}")
        if rsi is not None:
            lines.append(f"RSI: {rsi}")
        if bullish_trend is not None:
            lines.append(f"Bull trend (15m/1h): {bool(bullish_trend)}")
        if volume_above_avg is not None:
            lines.append(f"Volume > avg: {bool(volume_above_avg)}")

        if tp_percent is not None:
            lines.append(f"TP: +{float(tp_percent):.2f}%")
        if sl_percent is not None:
            lines.append(f"SL: -{float(sl_percent):.2f}%")
        if max_hold_minutes is not None:
            lines.append(f"Max hold: {int(max_hold_minutes)} min")

        if risk_usd is not None and position_size_usd is not None:
            lines.append(f"Risk: ${float(risk_usd):.2f} | Position (notional): ${float(position_size_usd):.2f}")

        if leverage is not None and position_size_usd is not None and float(leverage) > 0:
            margin = float(position_size_usd) / float(leverage)
            lines.append(f"Leverage: {float(leverage):g}x | Est. margin: ${margin:.2f}")

        message = "\n".join(lines)
        
        priority = "high" if profit_score >= 70 else "normal"
        self.send_notification(title, message, priority, "success")
    
    def notify_sell_signal(self, symbol: str, entry_price: float, 
                          current_price: float, profit_percent: float, 
                          reason: str):
        """Send notification for sell signal.
        
        Args:
            symbol: Cryptocurrency symbol
            entry_price: Original purchase price
            current_price: Current price
            profit_percent: Profit/loss percentage
            reason: Reason for sell signal
        """
        is_profit = profit_percent > 0
        emoji = "💰" if is_profit else "⚠️"
        
        title = f"{emoji} SELL SIGNAL: {symbol}"
        message = (
            f"Symbol: {symbol}\n"
            f"Entry Price: ${entry_price:,.2f}\n"
            f"Current Price: ${current_price:,.2f}\n"
            f"Profit/Loss: {profit_percent:+.2f}%\n"
            f"Reason: {reason}"
        )
        
        priority = "critical" if abs(profit_percent) >= 10 else "high"
        sound_type = "success" if is_profit else "urgent"
        
        self.send_notification(title, message, priority, sound_type)
    
    def notify_price_alert(self, symbol: str, price: float, 
                          change_percent: float, timeframe: str):
        """Send notification for significant price movement.
        
        Args:
            symbol: Cryptocurrency symbol
            price: Current price
            change_percent: Price change percentage
            timeframe: Time period (e.g., "1h", "24h")
        """
        emoji = "📈" if change_percent > 0 else "📉"
        
        title = f"{emoji} Price Alert: {symbol}"
        message = (
            f"Symbol: {symbol}\n"
            f"Current Price: ${price:,.2f}\n"
            f"Change ({timeframe}): {change_percent:+.2f}%"
        )
        
        priority = "high" if abs(change_percent) >= 10 else "normal"
        self.send_notification(title, message, priority)
    
    def notify_error(self, error_message: str):
        """Send notification for errors.
        
        Args:
            error_message: Error description
        """
        title = "❌ Bot Error"
        message = f"An error occurred:\n\n{error_message}"
        self.send_notification(title, message, priority="high", sound_type="urgent")
    
    def notify_bot_started(self):
        """Send notification when bot starts."""
        title = "✅ Crypto Trading Bot Started"
        message = "The bot is now monitoring cryptocurrency markets."
        self.send_notification(title, message, priority="low")
    
    def notify_bot_stopped(self):
        """Send notification when bot stops."""
        title = "🛑 Crypto Trading Bot Stopped"
        message = "The bot has stopped monitoring."
        self.send_notification(title, message, priority="low")
