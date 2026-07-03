import os
from celery import Celery

# ست کردن settings قبل از ساخت app
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'MyFirstProject.settings')

app = Celery('MyFirstProject')

# گرفتن تنظیمات از Django settings.py
app.config_from_object('django.conf:settings', namespace='CELERY')

# پیدا کردن task ها در همه اپ‌ها
app.autodiscover_tasks()

# تنظیم beat schedule
app.conf.beat_schedule = {
    'auto-cancel-orders-every-5-minutes': {
        'task': 'orders.tasks.auto_cancel_pending_orders',
        'schedule': 300.0,  # هر 5 دقیقه
    },
}

app.conf.timezone = 'UTC'