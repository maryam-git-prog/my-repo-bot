import re
from decimal import Decimal, InvalidOperation
from bot_app.models import Customer, Item


class AdminTextParser:
    """کلاسی برای تجزیه و تحلیل متن‌های ارسالی ادمین جهت ثبت آیتم"""

    @staticmethod
    def parse(text: str) -> tuple[bool, str]:
        """
        متن ورودی را تحلیل کرده و در صورت صحت، آیتم را ذخیره می‌کند.
        خروجی: (موفقیت‌آمیز بودن عملیات (True/False), پیام نتیجه یا خطا)
        """
        # جدا کردن بخش‌ها بر اساس علامت |
        parts = [p.strip() for p in text.split('|')]

        if len(parts) != 4:
            return False, "❌ خطا: قالب پیام اشتباه است. قالب صحیح:\n`@customer | #hashtag | توضیح | مبلغ`"

        raw_identifier, hashtag, description, raw_amount = parts

        # ۱. بررسی هشتگ
        if not hashtag.startswith('#') or len(hashtag) < 2:
            return False, f"❌ خطا: هشتگ '{hashtag}' نامعتبر است. هشتگ باید با `#` شروع شود."

        # ۲. بررسی تکراری نبودن هشتگ (اگر قبلاً ثبت شده باشد)
        if Item.objects.filter(hashtag=hashtag).exists():
            return False, f"❌ خطا: هشتگ '{hashtag}' قبلاً در سیستم ثبت شده است!"

        # ۳. بررسی و تبدیل مبلغ
        try:
            amount = Decimal(raw_amount)
            if amount <= 0:
                return False, "❌ خطا: مبلغ باید عددی بزرگ‌تر از صفر باشد."
        except InvalidOperation:
            return False, f"❌ خطا: مبلغ '{raw_amount}' یک عدد معتبر نیست."

        # ۴. پیدا کردن یا ساختاردهی مشتری
        customer = None
        if raw_identifier.startswith('@'):
            username = raw_identifier[1:]  # حذف علامت @
            customer = Customer.objects.filter(username__iexact=username).first()
            if not customer:
                return False, f"❌ خطا: مشتری با یوزرنیم `@{username}` در دیتابیس یافت نشد. ابتدا مشتری را ثبت کنید."
        else:
            # فرض بر این است که شناسه تلگرام (Chat ID) وارد شده است
            try:
                telegram_id = int(raw_identifier)
                customer = Customer.objects.filter(telegram_id=telegram_id).first()
                if not customer:
                    return False, f"❌ خطا: مشتری با شناسه `{telegram_id}` یافت نشد."
            except ValueError:
                return False, f"❌ خطا: شناسایی مشتری `{raw_identifier}` نامعتبر است (باید یوزرنیم با @ یا شناسه عددی باشد)."

        # ۵. ذخیره نهایی آیتم با وضعیت «آماده فاکتور»
        try:
            Item.objects.create(
                customer=customer,
                hashtag=hashtag,
                description=description,
                amount=amount,
                status=Item.ItemStatus.READY
            )
            return True, (
                f"✅ آیتم با موفقیت ثبت شد!\n\n"
                f"👤 مشتری: {customer.full_name}\n"
                f"🔖 هشتگ: {hashtag}\n"
                f"📝 توضیح: {description}\n"
                f"💰 مبلغ: {amount:,.0f} تومان"
            )
        except Exception as e:
            return False, f"❌ خطای سیستمی در ذخیره آیتم: {str(e)}"
