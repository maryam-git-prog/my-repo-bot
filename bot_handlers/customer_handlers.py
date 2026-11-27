from aiogram import Router, F
from aiogram.types import Message,InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import CommandStart
from django.utils import timezone
from services.receipt_handler import ReceiptHandler
from bot_app.models import Customer,Invoice,Item
from asgiref.sync import sync_to_async


router = Router()

@router.message(CommandStart())
async def cmd_start(message: Message):
    """
    هندلر دستور /start برای ثبت‌نام خودکار یا خوش‌آمدگویی به مشتری
    """
    user = message.from_user
    telegram_id = user.id
    username = user.username
    full_name = f"{user.first_name} {user.last_name or ''}".strip()

    # تابع سنکرون برای ذخیره یا آپدیت مشتری در دیتابیس جنگو
    def get_or_create_customer():
        customer, created = Customer.objects.get_or_create(
            telegram_id=telegram_id,
            defaults={
                'username': username,
                'full_name': full_name,
                'is_bot_started': True
            }
        )
        # اگر مشتری قبلاً بود ولی یوزرنیم یا نامش عوض شده بود، آپدیت کن
        if not created:
            updated = False
            if customer.username != username:
                customer.username = username
                updated = True
            if customer.full_name != full_name:
                customer.full_name = full_name
                updated = True
            if not customer.is_bot_started:
                customer.is_bot_started = True
                updated = True
            if updated:
                customer.save()
        return customer

    # اجرای امن تابع در بستر جنگو (ORM)
    db_func = sync_to_async(get_or_create_customer, thread_sensitive=True)
    customer = await db_func()

    await message.answer(
        f"سلام {customer.full_name} عزیز! 👋\n"
        "به ربات فاکتور و پرداخت خوش آمدید.\n"
        "می‌توانید تصویر فیش واریزی خود را ارسال کنید."
    )

@router.message(F.photo)
async def handle_payment_receipt(message: Message):
    """
    دریافت عکس فیش واریزی از سمت مشتری و ارسال به سرویس مربوطه
    """
    customer_telegram_id = message.from_user.id
    
    try:
        # ۱. دریافت بزرگترین سایز عکس ارسال شده
        photo = message.photo[-1]
        file_id = photo.file_id
    
         
        # ۲. پیدا کردن مشتری و فاکتور در انتظار او (به صورت سنکرون در دیتابیس)
        def get_customer_active_invoice():
            try:
                customer = Customer.objects.get(telegram_id=customer_telegram_id)
                # پیدا کردن اولین فاکتور در وضعیت PENDING (در انتظار پرداخت)
                invoice = Invoice.objects.filter(
                    customer=customer, 
                    status=Invoice.InvoiceStatus.PENDING
                ).order_by('-created_at').first()
                return customer, invoice
            except Customer.DoesNotExist:
                return None, None

        db_func = sync_to_async(get_customer_active_invoice, thread_sensitive=True)
        customer, invoice = await db_func()

        if not customer or not invoice:
             await message.reply("⚠️ هیچ فاکتور در انتظار پرداختی پیدا نشد.")
             return

        
        # 3. صدا زدن ReceiptHandler با فاکتور پیدا شده
        process_func = sync_to_async(
            ReceiptHandler.process_receipt,
            thread_sensitive=True
        )

        success, message_text, receipt = await process_func(
            invoice=invoice,
            receipt_image_file_id=file_id
        )


        if success:
            # ۳. *** بخش طلایی: ارسال به مدیر (چون اینجا async هستیم، به راحتی انجام می‌شود) ***
            from django.conf import settings
            admin_ids = getattr(settings, 'ADMIN_IDS', [])


            # ساخت دکمه‌های تایید و رد
            # ما receipt.id را در callback_data ذخیره می‌کنیم تا بدانیم کدام فیش است
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [
                    InlineKeyboardButton(text="✅ تایید", callback_data=f"receipt_approve_{receipt.id}"),
                    InlineKeyboardButton(text="❌ رد", callback_data=f"receipt_reject_{receipt.id}")
                ]
            ])


            
            admin_text = (
                f"🔔 **درخواست بررسی فیش جدید**\n\n"
                f"👤 مشتری: @{customer.username}\n"
                f"🧾 شماره فاکتور: #{invoice.id}\n"
                f"💰 مبلغ: {invoice.total_amount:,} تومان"
            )
            
            for admin_id in admin_ids:
                try:
                    # ابتدا متن را می‌فرستیم
                    await message.bot.send_message(chat_id=admin_id, text=admin_text, parse_mode="Markdown")
                    # سپس عکس را همراه با دکمه ها می‌فرستیم
                    await message.bot.send_photo(
                        chat_id=admin_id,
                         photo=file_id, 
                         caption="🖼 فیش ارسالی مشتری",
                         reply_markup=keyboard
                         )
                except Exception as e:
                    print(f"Could not notify admin {admin_id}: {e}")

            await message.reply(message_text)
        else:
            await message.reply(message_text)           # ۴. پاسخ به کاربر بر اساس نتیجه
            


            
    except Exception as e:
        print(f"Error processing receipt: {e}")
        await message.reply(f"❌ خطا در پردازش فیش واریزی: {str(e)}")



























'''
from aiogram import Router, F
from aiogram.types import Message
from services.receipt_handler import ReceiptHandler
from asgiref.sync import sync_to_async

router = Router()

@router.message(F.photo)
async def handle_payment_receipt(message: Message):
    """
    دریافت عکس فیش واریزی از سمت مشتری و ارسال به سرویس مربوطه
    """
    customer_telegram_id = message.from_user.id
    
    try:
        # ۱. دریافت بزرگترین سایز عکس ارسال شده
        photo = message.photo[-1]
        file_id = photo.file_id
        
        # ۲. پردازش و ذخیره فیش واریزی از طریق سرویس
        process_func=sync_to_async(
            ReceiptHandler.process_receipt,
            thread_sensitive=True

        )
        receipt = await process_func(
            telegram_id=customer_telegram_id,
            file_id=file_id,
            bot=message.bot
        )
        
        if receipt:
            await message.reply(
                "✅ فیش واریزی شما با موفقیت دریافت شد و پس از بررسی ادمین تایید خواهد شد.\n"
                f"شماره پیگیری / فاکتور: {receipt.invoice.invoice_number}"
            )
        else:
            await message.reply("⚠️ فاکتور بازی برای شما یافت نشد یا در ثبت فیش خطایی رخ داد.")
            
    except Exception as e:
        print (f"Error processing receipt:{e}")
        await message.reply(f"❌ خطا در پردازش فیش واریزی: {str(e)}")

@router.message(F.text & ~F.text.startswith("/"))
async def handle_customer_text(message: Message):
    """
    مدیریت پیام‌های متنی مشتریان (در صورت نیاز به راهنمایی یا پاسخ‌های متفرقه)
    """
    await message.answer("لطفاً تصویر فیش واریزی خود را ارسال کنید یا منتظر اطلاعیه‌ها باشید.")
'''