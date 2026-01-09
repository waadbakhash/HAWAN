# local_settings.py
# هذا الملف يحتوي على الإعدادات المحلية التي لا يجب رفعها إلى Git

# إعدادات البريد الإلكتروني
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = 'smtp.gmail.com'
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_HOST_USER = 'alhajhaya567@gmail.com'  # استبدل ببريدك الإلكتروني
EMAIL_HOST_PASSWORD = 'abcd efgh ijkl mnop'  # استبدل بكلمة مرور التطبيق من Google
DEFAULT_FROM_EMAIL = 'alhajhaya567@gmail.com'  # استبدل ببريدك الإلكتروني

# إعدادات إضافية للبريد الإلكتروني
EMAIL_USE_SSL = False
EMAIL_TIMEOUT = 20

# ملاحظات مهمة:
# 1. تأكد من تفعيل التحقق بخطوتين في Gmail
# 2. أنشئ كلمة مرور تطبيق من: https://myaccount.google.com/apppasswords
# 3. استخدم كلمة مرور التطبيق بدلاً من كلمة مرور الحساب العادية
# 4. لا تشارك هذه المعلومات مع أي شخص
# local_settings.py
# إعدادات البريد الإلكتروني للتطوير

# استخدام Console Backend (يعرض الرسائل في Terminal)
EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'

# إعدادات إضافية
EMAIL_HOST_USER = 'test@example.com'
EMAIL_HOST_PASSWORD = 'test'
DEFAULT_FROM_EMAIL = 'test@example.com'