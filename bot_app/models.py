from django.db import models


class Customer(models.Model):
    """مدل مشتریان انلاین‌شاپ (شناسایی‌شده با شناسه تلگرام)"""
    telegram_id = models.BigIntegerField(primary_key=True, verbose_name="شناسه تلگرام (Chat ID)")
    telegram_username=models.CharField(max_length=255,blank=True,null=True)
    username = models.CharField(max_length=150, blank=True, null=True, verbose_name="نام کاربری تلگرام")
    full_name = models.CharField(max_length=255, verbose_name="نام کامل مشتری")
    phone_number = models.CharField(max_length=20, blank=True, null=True, verbose_name="شماره تماس")
    address = models.TextField(blank=True, null=True, verbose_name="آدرس پستی")
    postal_code = models.CharField(max_length=20, blank=True, null=True, verbose_name="کدپستی")
    is_bot_started = models.BooleanField(default=False, verbose_name="آیا ربات را استارت کرده؟")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="تاریخ ثبت")

    def __str__(self):
        return f"{self.full_name} (@{self.username or 'No Username'})"

    class Meta:
        verbose_name = "مشتری"
        verbose_name_plural = "مشتریان"


class Invoice(models.Model):
    """مدل فاکتورهای صادر شده برای مشتریان"""
    class InvoiceStatus(models.TextChoices):
        PENDING = 'PENDING', 'در انتظار پرداخت'
        PAID = 'PAID', 'پرداخت شده'
        CANCELED = 'CANCELED', 'لغو شده'

    invoice_number = models.CharField(max_length=50, unique=True, verbose_name="شماره فاکتور")
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name='invoices', verbose_name="مشتری")
    additional_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="هزینه جانبی (مثل ارسال)")
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name="مبلغ کل فاکتور")
    status = models.CharField(
        max_length=20, 
        choices=InvoiceStatus.choices, 
        default=InvoiceStatus.PENDING, 
        verbose_name="وضعیت فاکتور"
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="تاریخ صدور")

    def __str__(self):
        return f"فاکتور شماره {self.invoice_number} - {self.customer.full_name}"

    class Meta:
        verbose_name = "فاکتور"
        verbose_name_plural = "فاکتورها"


class Item(models.Model):
    """مدل آیتم‌ها یا اقلام ثبت شده توسط ادمین"""
    class ItemStatus(models.TextChoices):
        READY = 'READY', 'آماده فاکتور'
        INVOICED = 'INVOICED', 'فاکتور شده'
        PAID = 'PAID', 'پرداخت شده'
        CANCELED = 'CANCELED', 'لغو شده'

    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name='items', verbose_name="مشتری")
    hashtag = models.CharField(max_length=100, verbose_name="هشتگ یا شناسه آیتم")
    description = models.TextField(verbose_name="توضیحات آیتم")
    amount = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="مبلغ")
    status = models.CharField(
        max_length=20, 
        choices=ItemStatus.choices, 
        default=ItemStatus.READY, 
        verbose_name="وضعیت آیتم"
    )
    invoice = models.ForeignKey(
        Invoice, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='items', 
        verbose_name="فاکتور مربوطه"
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="تاریخ ثبت")

    def __str__(self):
        return f"{self.hashtag} - {self.amount} ({self.get_status_display()})"

    class Meta:
        verbose_name = "آیتم"
        verbose_name_plural = "آیتم‌ها"


class PaymentReceipt(models.Model):
    """مدل فیش‌های پرداخت ارسالی مشتریان"""
    class ReceiptStatus(models.TextChoices):
        PENDING = 'PENDING', 'در انتظار بررسی'
        APPROVED = 'APPROVED', 'تأیید شده'
        REJECTED = 'REJECTED', 'رد شده'

    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='receipts', verbose_name="فاکتور")
    receipt_image = models.ImageField(upload_to='receipts/', verbose_name="تصویر فیش")
    status = models.CharField(
        max_length=20, 
        choices=ReceiptStatus.choices, 
        default=ReceiptStatus.PENDING, 
        verbose_name="وضعیت فیش"
    )
    rejection_reason = models.TextField(blank=True, null=True, verbose_name="دلیل رد فیش")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="تاریخ ارسال")

    def __str__(self):
        return f"فیش فاکتور {self.invoice.invoice_number} - {self.get_status_display()}"

    class Meta:
        verbose_name = "فیش پرداخت"
        verbose_name_plural = "فیش‌های پرداخت"
