from django.contrib import admin
from .models import Customer, Item, Invoice, PaymentReceipt


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ('telegram_id', 'full_name', 'username', 'phone_number', 'is_bot_started', 'created_at')
    search_fields = ('telegram_id', 'full_name', 'username', 'phone_number')
    list_filter = ('is_bot_started', 'created_at')
    readonly_fields = ('created_at',)
    ordering = ('-created_at',)


class ItemInline(admin.TabularInline):
    """نمایش لیست آیتم‌های مرتبط داخل صفحه فاکتور"""
    model = Item
    extra = 0
    readonly_fields = ('customer', 'hashtag', 'description', 'amount', 'created_at')
    can_delete = False


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ('invoice_number', 'customer', 'total_amount', 'status', 'created_at')
    search_fields = ('invoice_number', 'customer__full_name', 'customer__telegram_id')
    list_filter = ('status', 'created_at')
    readonly_fields = ('created_at', 'total_amount')
    inlines = [ItemInline]
    ordering = ('-created_at',)


@admin.register(Item)
class ItemAdmin(admin.ModelAdmin):
    list_display = ('hashtag', 'customer', 'amount', 'status', 'invoice', 'created_at')
    search_fields = ('hashtag', 'description', 'customer__full_name', 'customer__telegram_id')
    list_filter = ('status', 'created_at')
    autocomplete_fields = ('customer', 'invoice')
    ordering = ('-created_at',)


@admin.register(PaymentReceipt)
class PaymentReceiptAdmin(admin.ModelAdmin):
    list_display = ('invoice', 'status', 'created_at')
    search_fields = ('invoice__invoice_number', 'invoice__customer__full_name')
    list_filter = ('status', 'created_at')
    readonly_fields = ('created_at',)
    ordering = ('-created_at',)
