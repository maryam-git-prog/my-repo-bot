import os
import sys
import asyncio
import logging
from aiogram import Bot, Dispatcher

# ۱. تنظیمات محیطی برای اتصال aiogram به پروژه جنگو
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(project_root)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")

import django
django.setup()

from django.conf import settings
from bot_handlers.admin_handlers import router as admin_router
from bot_handlers.customer_handlers import router as customer_router

# تنظیمات لاگ‌گیری
logging.basicConfig(level=logging.INFO)

async def main():
    # ۲. راه‌اندازی ربات با توکن تعریف شده در settings.py
    bot = Bot(token=settings.TELEGRAM_BOT_TOKEN)
    dp = Dispatcher()

    # ۳. ثبت رورترها (هندلرها)
    dp.include_router(admin_router)
    dp.include_router(customer_router)

    # حذف وب‌هوک قبلی پیش از شروع پولینگ
    await bot.delete_webhook(drop_pending_updates=True)

    print("🤖 ربات تلگرام با موفقیت روشن شد و آماده دریافت پیام است...")
    
    # ۴. شروع پولینگ (Polling) ربات
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        print("🛑 ربات متوقف شد.")
