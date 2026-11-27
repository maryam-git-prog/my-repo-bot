import random
import string
from django.db import transaction
from decimal import Decimal
from bot_app.models import Customer, Item, Invoice


class InvoiceMaker:
    """کلاسی برای مدیریت و صدور فاکتور برای مشتریان"""

    @staticmethod
    def generate_invoice_number() -> str:
        """تولید یک شماره فاکتور یکتا و رندم (یا مبتنی بر الگو)"""
        while True:
            # مثال: INV-48291
            rand_digits = "".join(random.choices(string.digits, k=5))
            invoice_num = f"INV-{rand_digits}"
            if not Invoice.objects.filter(invoice_number=invoice_num).exists():
                return invoice_num

    @classmethod
    @transaction.atomic
    def create_invoice_for_customer(cls, customer: Customer, additional_cost: Decimal = Decimal('0.00')) -> tuple[bool, str, Invoice | None]:
        """
        تمام آیتم‌های آماده (`READY`) یک مشتری را جمع کرده و یک فاکتور صادر می‌کند.
        خروجی: (موفقیت‌آمیز بودن، پیام نتیجه، شیء فاکتور)
        """
        # ۱. پیدا کردن آیتم‌های آماده‌ی مشتری
        ready_items = Item.objects.filter(customer=customer, status=Item.ItemStatus.READY)

        if not ready_items.exists():
            return False, f"⚠️ هیچ آیتم آماده‌ای برای فاکتور کردن برای مشتری `@{customer.username or customer.telegram_id}` یافت نشد.", None

        # ۲. محاسبه مجموع مبالغ آیتم‌ها
        items_total = sum(item.amount for item in ready_items)
        total_amount = items_total + additional_cost

        if total_amount < 0:
            return False, "❌ خطا: مبلغ کل فاکتور نمی‌تواند منفی باشد.", None

        # ۳. ساخت شماره فاکتور یکتا
        invoice_number = cls.generate_invoice_number()

        try:
            # ۴. ایجاد رکورد فاکتور
            invoice = Invoice.objects.create(
                invoice_number=invoice_number,
                customer=customer,
                additional_cost=additional_cost,
                total_amount=total_amount,
                status=Invoice.InvoiceStatus.PENDING
            )

            # ۵. به‌روزرسانی وضعیت آیتم‌ها و اتصال آن‌ها به این فاکتور
            ready_items.update(
                status=Item.ItemStatus.INVOICED,
                invoice=invoice
            )

            success_msg = (
                f"✅ فاکتور با موفقیت صادر شد!\n\n"
                f"📄 شماره فاکتور: `{invoice.invoice_number}`\n"
                f"👤 مشتری: {customer.full_name}\n"
                f"📦 تعداد اقلام: {ready_items.count()}\n"
                f"💰 جمع اقلام: {items_total:,.0f} تومان\n"
                f"➕ هزینه جانبی/ارسال: {additional_cost:,.0f} تومان\n"
                f"💳 **مبلغ قابل پرداخت: {total_amount:,.0f} تومان**"
            )
            return True, success_msg, invoice

        except Exception as e:
            return False, f"❌ خطای سیستمی در صدور فاکتور: {str(e)}", None
