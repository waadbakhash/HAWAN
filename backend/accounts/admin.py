# accounts/admin.py
from django.contrib import admin
from .models import CustomUser, DriverProfile, RiderProfile

# يمكنك تخصيص لوحة الإدارة بإضافة ModelAdmin إذا رغبت، مثلاً:
class CustomUserAdmin(admin.ModelAdmin):
    list_display = ('username', 'email', 'is_staff', 'is_active')
    search_fields = ('username', 'email')

class DriverProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'vehicle_info', 'phone', 'overall_rating', 'ratings_count')
    list_filter = ('gender',)
    search_fields = ('user__username', 'phone')

class RiderProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'phone', 'overall_rating', 'ratings_count')
    search_fields = ('user__username', 'phone')

admin.site.register(CustomUser, CustomUserAdmin)
admin.site.register(DriverProfile, DriverProfileAdmin)
admin.site.register(RiderProfile, RiderProfileAdmin)
