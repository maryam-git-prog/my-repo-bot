import logging
from typing import List
from bot_app.models import Customer

logger = logging.getLogger(__name__)


class MassSender:
    """کلاسی برای مدیریت ارسال پیام‌های انبوه به مشتریان و مدیریت خطاهای ربات"""

    @staticmethod
    def send_broadcast_message(customers: List[Customer], message_text: str, bot_send_func) -> dict:
        """
        ارسال یک پیام متنی به لیست مشتریان.
        :param customers: لیست شیءهای مشتریان
        :param message_text: متن پیام برای ارسال
        :param bot_send_func: یک تابع یا کالبک (Callback) برای ارسال واقعی پیام از طریق کتابخانه تلگرام (مثلا bot.send_message)
        :return: دیکشنری شامل آمار موفقیت و خطاها
        """
        success_count = 0
        failed_count = 0
        deactivated_users_count = 0

        for customer in customers:
            if not customer.telegram_id:
                continue

            try:
                # فراخوانی تابع ارسال پیام تلگرامی که توسط توسعه‌دهنده پاس داده می‌شود
                # مثال: bot_send_func(chat_id=customer.telegram_id, text=message_text)
                success = bot_send_func(chat_id=customer.telegram_id, text=message_text)

                if success:
                    success_count += 1
                else:
                    failed_count += 1

            except Exception as e:
                error_message = str(e).lower()
                failed_count += 1
                logger.warning(f"Failed to send message to {customer.telegram_id}: {e}")

                # بررسی خطاهایی که نشان می‌دهد کاربر ربات را بلاک کرده یا چت را بسته است
                if "forbidden" in error_message or "block" in error_message or "chat not found" in error_message:
                    customer.is_bot_started = False
                    customer.save(update_fields=['is_bot_started'])
                    deactivated_users_count += 1

        return {
            "total": len(customers),
            "success": success_count,
            "failed": failed_count,
            "deactivated": deactivated_users_count
        }
