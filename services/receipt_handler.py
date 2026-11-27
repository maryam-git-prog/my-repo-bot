from django.db import transaction
from bot_app.models import Invoice, PaymentReceipt, Item


class ReceiptHandler:
    """کلاسی برای مدیریت ارسال، ثبت و تایید/رد فیش‌های واریزی"""

    @staticmethod
    def process_receipt(invoice: Invoice, receipt_image_file_id: str) -> tuple[bool, str, PaymentReceipt | None]:
        """
        ثبت فیش پرداختی جدید توسط مشتری برای یک فاکتور خاص.
        """
        # بررسی اینکه فاکتور در وضعیت مناسبی باشد
        if invoice.status != Invoice.InvoiceStatus.PENDING:
            return False, "❌ این فاکتور در وضعیت انتظار برای پرداخت نیست.", None

        # بررسی اینکه آیا قبلاً فیش در حال انتظاری برای این فاکتور ثبت شده یا خیر
        if PaymentReceipt.objects.filter(invoice=invoice, status=PaymentReceipt.ReceiptStatus.PENDING).exists():
            return False, "⏳ شما قبلاً یک فیش برای این فاکتور ارسال کرده‌اید و در حال بررسی است.", None

        try:
            receipt = PaymentReceipt.objects.create(
                invoice=invoice,
                receipt_image=receipt_image_file_id,
                status=PaymentReceipt.ReceiptStatus.PENDING
            )
            return True, "✅ فیش واریزی شما با موفقیت ثبت شد و به زودی توسط مدیریت بررسی خواهد شد.", receipt
        except Exception as e:
            return False, f"❌ خطا در ثبت فیش: {str(e)}", None

    @classmethod
    @transaction.atomic
    def review_receipt(cls, receipt_id: int, action: str, rejection_reason: str = "") -> tuple[bool, str]:
        """
        بررسی فیش توسط ادمین (تایید یا رد).
        action: 'approve' یا 'reject'
        """
        try:
            receipt = PaymentReceipt.objects.select_related('invoice__customer').get(id=receipt_id)
        except PaymentReceipt.DoesNotExist:
            return False, "❌ فیش مورد نظر یافت نشد."

        if receipt.status != PaymentReceipt.ReceiptStatus.PENDING:
            return False, "⚠️ این فیش قبلاً بررسی شده است."

        invoice = receipt.invoice

        if action == 'approve':
            # ۱. تایید فیش
            receipt.status = PaymentReceipt.ReceiptStatus.APPROVED
            receipt.save()

            # ۲. به‌روزرسانی وضعیت فاکتور به پرداخت‌شده
            invoice.status = Invoice.InvoiceStatus.PAID
            invoice.save()

            # ۳. به‌روزرسانی وضعیت تمام اقلام این فاکتور به PAID
            Item.objects.filter(invoice=invoice).update(status=Item.ItemStatus.PAID)

            return True, f"✅ فیش و فاکتور شماره `{invoice.invoice_number}` با موفقیت تایید و پرداخت شد."

        elif action == 'reject':
            # ۱. رد فیش
            receipt.status = PaymentReceipt.ReceiptStatus.REJECTED
            receipt.rejection_reason = rejection_reason
            receipt.save()

            # فاکتور در وضعیت PENDING باقی می‌ماند تا مشتری دوباره فیش بفرستد
            return True, f"❌ فیش مربوط به فاکتور `{invoice.invoice_number}` رد شد. دلیل: {rejection_reason}"

        return False, "❌ عملیات نامعتبر است."
