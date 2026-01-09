# email_settings.py
# ملف إعدادات البريد الإلكتروني المحسن

import os
from pathlib import Path

# الحصول على المسار الأساسي للمشروع
BASE_DIR = Path(__file__).resolve().parent.parent

# إعدادات البريد الإلكتروني
EMAIL_CONFIG = {
    'development': {
        'EMAIL_BACKEND': 'django.core.mail.backends.smtp.EmailBackend',
        'EMAIL_HOST': 'smtp.gmail.com',
        'EMAIL_PORT': 587,
        'EMAIL_USE_TLS': True,
        'EMAIL_USE_SSL': False,
        'EMAIL_HOST_USER': 'alhajhaya567@gmail.com',
        'EMAIL_HOST_PASSWORD': 'abcd efgh ijkl mnop',
        'DEFAULT_FROM_EMAIL': 'alhajhaya567@gmail.com',
        'EMAIL_TIMEOUT': 20,
    },
    
    'production': {
        'EMAIL_BACKEND': 'django.core.mail.backends.smtp.EmailBackend',
        'EMAIL_HOST': os.environ.get('EMAIL_HOST', 'smtp.gmail.com'),
        'EMAIL_PORT': int(os.environ.get('EMAIL_PORT', 587)),
        'EMAIL_USE_TLS': os.environ.get('EMAIL_USE_TLS', 'True').lower() == 'true',
        'EMAIL_USE_SSL': os.environ.get('EMAIL_USE_SSL', 'False').lower() == 'true',
        'EMAIL_HOST_USER': os.environ.get('EMAIL_HOST_USER'),
        'EMAIL_HOST_PASSWORD': os.environ.get('EMAIL_HOST_PASSWORD'),
        'DEFAULT_FROM_EMAIL': os.environ.get('DEFAULT_FROM_EMAIL'),
        'EMAIL_TIMEOUT': int(os.environ.get('EMAIL_TIMEOUT', 20)),
    },
    
    'console': {
        'EMAIL_BACKEND': 'django.core.mail.backends.console.EmailBackend',
    },
    
    'file': {
        'EMAIL_BACKEND': 'django.core.mail.backends.filebased.EmailBackend',
        'EMAIL_FILE_PATH': BASE_DIR / 'emails',
    }
}

def get_email_settings(environment='development'):
    """
    الحصول على إعدادات البريد الإلكتروني حسب البيئة
    
    Args:
        environment (str): البيئة المطلوبة ('development', 'production', 'console', 'file')
    
    Returns:
        dict: إعدادات البريد الإلكتروني
    """
    
    if environment not in EMAIL_CONFIG:
        print(f"⚠️  البيئة '{environment}' غير معروفة، استخدام 'development'")
        environment = 'development'
    
    settings = EMAIL_CONFIG[environment].copy()
    
    # التحقق من صحة الإعدادات
    if environment == 'production':
        required_vars = ['EMAIL_HOST_USER', 'EMAIL_HOST_PASSWORD']
        missing_vars = [var for var in required_vars if not settings.get(var)]
        
        if missing_vars:
            print(f"⚠️  متغيرات بيئة مفقودة: {missing_vars}")
            print("🔄 العودة إلى إعدادات التطوير")
            return EMAIL_CONFIG['development']
    
    return settings

def validate_email_settings(settings):
    """
    التحقق من صحة إعدادات البريد الإلكتروني
    
    Args:
        settings (dict): الإعدادات للتحقق منها
    
    Returns:
        bool: True إذا كانت الإعدادات صحيحة
    """
    
    required_fields = ['EMAIL_HOST', 'EMAIL_PORT', 'EMAIL_HOST_USER', 'EMAIL_HOST_PASSWORD']
    
    for field in required_fields:
        if not settings.get(field):
            print(f"❌ حقل مطلوب مفقود: {field}")
            return False
    
    # التحقق من صحة المنفذ
    try:
        port = int(settings['EMAIL_PORT'])
        if port < 1 or port > 65535:
            print(f"❌ منفذ غير صحيح: {port}")
            return False
    except ValueError:
        print(f"❌ منفذ غير صحيح: {settings['EMAIL_PORT']}")
        return False
    
    # التحقق من صحة البريد الإلكتروني
    email = settings['EMAIL_HOST_USER']
    if '@' not in email or '.' not in email:
        print(f"❌ بريد إلكتروني غير صحيح: {email}")
        return False
    
    print("✅ جميع الإعدادات صحيحة")
    return True

def print_email_settings(settings):
    """
    طباعة إعدادات البريد الإلكتروني
    
    Args:
        settings (dict): الإعدادات للطباعة
    """
    
    print("📧 إعدادات البريد الإلكتروني:")
    print("=" * 40)
    
    for key, value in settings.items():
        if 'PASSWORD' in key:
            # إخفاء كلمة المرور
            display_value = '*' * 8 if value else 'غير محدد'
        else:
            display_value = value
        
        print(f"{key}: {display_value}")
    
    print("=" * 40)

# مثال على الاستخدام
if __name__ == "__main__":
    print("🧪 اختبار إعدادات البريد الإلكتروني")
    print()
    
    # اختبار إعدادات التطوير
    dev_settings = get_email_settings('development')
    print("🔧 إعدادات التطوير:")
    print_email_settings(dev_settings)
    validate_email_settings(dev_settings)
    
    print()
    
    # اختبار إعدادات الإنتاج
    prod_settings = get_email_settings('production')
    print("🚀 إعدادات الإنتاج:")
    print_email_settings(prod_settings)
    validate_email_settings(prod_settings)
    
    print()
    
    # اختبار إعدادات Console (للتطوير)
    console_settings = get_email_settings('console')
    print("💻 إعدادات Console:")
    print_email_settings(console_settings)







