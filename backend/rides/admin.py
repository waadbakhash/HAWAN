# rides/admin.py
from django.contrib import admin
from django.urls import path
from django.shortcuts import redirect
from django.contrib import messages
from django.http import HttpResponseRedirect
from django.utils.html import format_html
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from .models import ActiveDriver, CarRequest, RideHistory

class ActiveDriverAdmin(admin.ModelAdmin):
    list_display = ('driver', 'latitude', 'longitude', 'last_update')
    search_fields = ('driver__user__username',)

class CarRequestAdmin(admin.ModelAdmin):
    list_display = ('user', 'vehicle_type', 'status', 'request_time', 'min_driver_rating')
    list_filter = ('status',)
    search_fields = ('user__user__username', 'vehicle_type')

class RideHistoryAdmin(admin.ModelAdmin):
    list_display = ('rider', 'driver', 'vehicle_type', 'request_time', 'completed_time')
    list_filter = ('vehicle_type',)
    search_fields = ('rider__user__username', 'driver__user__username')


admin.site.register(ActiveDriver, ActiveDriverAdmin)
admin.site.register(CarRequest, CarRequestAdmin)
admin.site.register(RideHistory, RideHistoryAdmin)
 
