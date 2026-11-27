from aiogram import Router, F, types
from aiogram.types import Message,CallbackQuery
from asgiref.sync import sync_to_async,async_to_sync
from django.conf import settings
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from datetime import timedelta
from django.utils import timezone
from django.db.models import Sum, Count
from services.parser import AdminTextParser
from services.invoice_maker import InvoiceMaker
from services.receipt_handler import ReceiptHandler
from bot_app.models import Item, Invoice, Customer
from services.mass_sender import MassSender

router = Router()

# تعریف وضعیت‌ها برای جلوگیری از تداخل
class AdminStates(StatesGroup):
     waiting_for_broadcast=State()

@router.message(Command("broadcast"))
async def cmd_broadcast(message: Message, state: FSMContext):
    if message.from_user.id not in settings.ADMIN_IDS:
        return
    
    await message.answer("📢 لطفا متن پیام برودکست را ارسال کنید (پس از ارسال، تمام مشتریان فعال پیام را دریافت می‌کنند):")
    await state.set_state(AdminStates.waiting_for_broadcast)



@router.message(AdminStates.waiting_for_broadcast)
async def process_broadcast(message: Message, state: FSMContext):
    broadcast_text = message.text
    await message.answer("⏳ در حال ارسال پیام به مشتریان... لطفا صبر کنید.")

    # ۱. دریافت مشتریان فعال (همگام که با sync_to_async ایمن شده)
    @sync_to_async
    def get_active_customers():
        return list(Customer.objects.filter(is_bot_started=True))

    customers = await get_active_customers()

    if not customers:
        await message.answer("❌ هیچ مشتری فعالی یافت نشد.")
        await state.clear()
        return

    # ۲. تابع ارسال به صورت SYNCHRONOUS (چون MassSender همگام است)
    def sync_bot_send_func(chat_id: int, text: str):
        try:
            # تبدیل متد async تلگرام به sync برای استفاده در MassSender
            async_to_sync(message.bot.send_message)(
                chat_id=chat_id, 
                text=text, 
                parse_mode="Markdown"
            )
            return True
        except Exception:
            return False

    # ۳. اجرای MassSender (که همگام است و save() دیتابیس را انجام می‌دهد) در بستر ترد جداگانه
    @sync_to_async
    def run_mass_sender():
        return MassSender.send_broadcast_message(customers, broadcast_text, sync_bot_send_func)

    results = await run_mass_sender()

    # ۴. گزارش نهایی
    report = (
        f"✅ **عملیات ارسال انبوه پایان یافت**\n\n"
        f"📊 **آمار نهایی:**\n"
        f"🔹 کل مشتریان: {results['total']}\n"
        f"🔹 موفق: {results['success']}\n"
        f"🔹 خطا: {results['failed']}\n"
        f"🔹 کاربران بلاک شده: {results['deactivated']}"
    )
    await message.answer(report, parse_mode="Markdown")
    await state.clear()




# --- بخش دوم: هندلر ثبت آیتم (فقط وقتی در وضعیت برودکست نیستیم اجرا می‌شود) ---

@router.message(F.text & ~F.text.startswith("/"))
async def handle_admin_text(message: Message):
    """
    (محدود به ادمین)دریافت متن ادمین، پارس کردن و ساخت اقلام و فاکتور
    """
      # بررسی امنیتی: آیا فرستنده پیام ادمین است؟
    if message.from_user.id not in settings.ADMIN_IDS:
        await message.answer("⛔ شما اجازه دسترسی به این بخش را ندارید.")
        return
    text = message.text
    
    try:
        # ۱. استخراج اطلاعات و ثبت آیتم توسط پارسر
        parse_func = sync_to_async(AdminTextParser.parse)
        success, message_text = await parse_func(text)
        
        # ارسال پیام نتیجه پارسر به ادمین
        await message.answer(message_text)
        
        if not success:
            return

        # ۲. پیدا کردن مشتریِ آخرین آیتم ثبت شده برای صدور خودکار فاکتور (یا می‌توانید این بخش را جدا کنید)
        @sync_to_async
        def get_last_customer_and_create_invoice():
            # پیدا کردن آخرین آیتم READY که همین الان ثبت شد
            last_item = Item.objects.filter(status=Item.ItemStatus.READY).order_by('-created_at').first()
            if not last_item:
                return False, "❌ آیتمی یافت نشد.", None
            
            # حالا متد InvoiceMaker را با شیء Customer صدا می‌زنیم
            return InvoiceMaker.create_invoice_for_customer(customer=last_item.customer)

        invoice_success, invoice_msg, invoice = await get_last_customer_and_create_invoice()
        
        # ارسال نتیجه صدور فاکتور به ادمین
        await message.answer(invoice_msg)

       
         
          # ۳. ارسال پیام به مشتری (با استفاده از sync_to_async برای دسترسی ایمن به روابط دیتابیس)
        if invoice_success and invoice:
            customer = invoice.customer
            
            @sync_to_async
            def get_invoice_details(inv):
                items_count = inv.items.count()
                return items_count

            items_count = await get_invoice_details(invoice)
            
            customer_msg = (
                f"🔔 **فاکتور جدید صادر شد!**\n\n"
                f"📄 شماره فاکتور: `{invoice.invoice_number}`\n"
                f"📦 تعداد اقلام: {items_count} عدد\n"
                f"💰 **مبلغ قابل پرداخت: {invoice.total_amount:,.0f} تومان**\n\n"
                f"لطفاً پس از واریز، تصویر فیش را برای ما ارسال کنید."
            )
            
            try:
                await message.bot.send_message(
                    chat_id=customer.telegram_id, 
                    text=customer_msg, 
                    parse_mode="Markdown"
                )
            except Exception as send_error:
                await message.answer(f"⚠️ فاکتور ساخته شد، اما پیام به مشتری ارسال نشد (احتمالاً بلاک است): {str(send_error)}")
            

        
    except Exception as e:
        await message.answer(f"⚠️ خطای پردازش: {str(e)}")



@router.callback_query(F.data.startswith("receipt_"))
async def handle_receipt_review(callback: CallbackQuery):
    """
    هندلر مدیریت کلیک ادمین روی دکمه‌های تایید یا رد فیش
    """
    data = callback.data.split("_")
    action = data[1]  # approve یا reject
    receipt_id = int(data[2])

    # استفاده از متد review_receipt که در سرویس نوشتی
    process_func = sync_to_async(ReceiptHandler.review_receipt, thread_sensitive=True)
    
    # اگر عمل رد (reject) بود، فعلاً یک دلیل پیش‌فرض می‌گذاریم (می‌توانی بعداً با دستور ادمین پیشرفته‌ترش کنی)
    reason = "فیش نامعتبر است یا مبلغ/محتوا با فاکتور همخوانی ندارد."
    
    success, message_text = await process_func(receipt_id=receipt_id, action=action, rejection_reason=reason)

    if success:
        # اطلاع‌رسانی به ادمین که عملیات انجام شد
        await callback.answer(message_text, show_alert=True)
        await callback.message.edit_caption(caption=f"✅ {message_text}", parse_mode="Markdown")
        
        # (اختیاری) پیدا کردن مشتری و اطلاع به او
        # برای سادگی در اینجا فقط پیام به ادمین داده می‌شود، اما می‌توانی مشتری را هم پیدا کنی و پیام بدهی
    else:
        await callback.answer(message_text, show_alert=True)





@router.message(Command("orders"))
async def cmd_admin_orders(message: Message):
    """
    (محدود به ادمین) نمایش گزارش یک ماه گذشته و لیست آخرین فاکتورها
    """
    if message.from_user.id not in settings.ADMIN_IDS:
        await message.answer("⛔ شما اجازه دسترسی به این بخش را ندارید.")
        return

    @sync_to_async
    def get_orders_report():
        now = timezone.now()
        one_month_ago = now - timedelta(days=30)

        # 1. آمار کلی یک ماه گذشته
        monthly_qs = Invoice.objects.filter(created_at__gte=one_month_ago)
        
        total_count = monthly_qs.count()
        paid_count = monthly_qs.filter(status=Invoice.InvoiceStatus.PAID).count()
        pending_count = monthly_qs.filter(status=Invoice.InvoiceStatus.PENDING).count()
        
        # مجموع مبالغ فاکتورهای پرداخت شده در یک ماه گذشته
        total_paid_amount = monthly_qs.filter(
            status=Invoice.InvoiceStatus.PAID
        ).aggregate(sum_amount=Sum('total_amount'))['sum_amount'] or 0

        # 2. لیست ۱۰ فاکتور آخر
        recent_invoices = Invoice.objects.select_related('customer').order_by('-created_at')[:10]
        invoices_data = []
        for inv in recent_invoices:
            invoices_data.append({
                'invoice_number': inv.invoice_number,
                'customer_name': inv.customer.full_name,
                'username': inv.customer.username or 'ندارد',
                'amount': inv.total_amount,
                'status': inv.get_status_display(),
                'date': inv.created_at.strftime('%Y-%m-%d %H:%M')
            })

        return {
            'total_count': total_count,
            'paid_count': paid_count,
            'pending_count': pending_count,
            'total_paid_amount': total_paid_amount,
            'invoices_data': invoices_data
        }

    report = await get_orders_report()

    if report['total_count'] == 0 and not report['invoices_data']:
        await message.answer("📭 هیچ فاکتوری تاکنون ثبت نشده است.")
        return

    # ساخت متن گزارش یک ماه گذشته
    text = (
        f"📊 **گزارش عملکرد ۳۰ روز گذشته:**\n"
        f"📦 کل فاکتورهای صادر شده: `{report['total_count']}` عدد\n"
        f"✅ پرداخت شده: `{report['paid_count']}` عدد\n"
        f"⏳ در انتظار پرداخت: `{report['pending_count']}` عدد\n"
        f"💰 مجموع دریافتی (فاکتورهای پرداخت شده): `{report['total_paid_amount']:,.0f}` تومان\n\n"
        f"-----------------------------------\n"
        f"📋 **۱۰ فاکتور آخر سیستم:**\n\n"
    )

    for inv in report['invoices_data']:
        text += (
            f"📄 فاکتور: `{inv['invoice_number']}`\n"
            f"👤 مشتری: {inv['customer_name']} (@{inv['username']})\n"
            f"💰 مبلغ: {inv['amount']:,.0f} تومان\n"
            f"📌 وضعیت: {inv['status']}\n"
            f"🕒 تاریخ: {inv['date']}\n"
            f"-----------------------------------\n"
        )

    await message.answer(text, parse_mode="Markdown")
















