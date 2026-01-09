# rides/models.py
from django.db import models
from accounts.models import DriverProfile, RiderProfile

class ActiveDriver(models.Model):
    driver = models.OneToOneField(DriverProfile, on_delete=models.CASCADE)
    latitude = models.FloatField()
    longitude = models.FloatField()
    last_update = models.DateTimeField(auto_now=True)

    def str(self):
        return f"{self.driver.user.username} - {self.latitude}, {self.longitude}"

class CarRequest(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('accepted', 'Accepted'),
        ('arrived', 'Driver Arrived for Pickup'),
        ('confirmed', 'Pickup Confirmed by Rider'),
        ('destination_arrived', 'Driver Arrived at Destination'),
        ('completed', 'Ride Completed'),
        ('rejected', 'Rejected'),
    ]
    user = models.ForeignKey(RiderProfile, on_delete=models.CASCADE, null=True, blank=True)
    start_location_latitude = models.FloatField()
    start_location_longitude = models.FloatField()
    end_location_latitude = models.FloatField()
    end_location_longitude = models.FloatField()
    vehicle_type = models.CharField(max_length=50)
    driver_gender = models.CharField(max_length=10, choices=[('Male', 'Male'), ('Female', 'Female')], null=True, blank=True)
    driver_age_group = models.CharField(max_length=10, choices=[('18-40', '18-40'), ('above_40', 'Above 40')], null=True, blank=True)
    request_time = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    assigned_driver = models.ForeignKey(DriverProfile, null=True, blank=True, on_delete=models.SET_NULL)
    attempted_drivers = models.ManyToManyField(DriverProfile, blank=True, related_name='attempted_rides')
    # الحقل الجديد: الحد الأدنى لتقييم السائق المطلوب
    min_driver_rating = models.FloatField(default=0.0)
    fare = models.IntegerField()

    def str(self):
        return f"Request from {self.user} at {self.request_time}"

class RideHistory(models.Model):
    rider = models.ForeignKey(RiderProfile, on_delete=models.CASCADE)
    driver = models.ForeignKey(DriverProfile, null=True, blank=True, on_delete=models.SET_NULL)
    start_location_latitude = models.FloatField()
    start_location_longitude = models.FloatField()
    end_location_latitude = models.FloatField()
    end_location_longitude = models.FloatField()
    vehicle_type = models.CharField(max_length=50)
    request_time = models.DateTimeField()
    completed_time = models.DateTimeField(auto_now_add=True)
    # يمكن تخزين تقييمات الرحلة
    rider_rating = models.FloatField(null=True, blank=True)
    driver_rating = models.FloatField(null=True, blank=True)
    fare = models.IntegerField()

    def str(self):
        return f"RideHistory for {self.rider.user.username} at {self.completed_time}"

class ReportRequest(models.Model):
    REPORT_TYPES = [
        ('driver_rides', 'تقرير رحلات السائقين'),
        ('revenue', 'تقرير الإيرادات'),
        ('performance', 'تقرير الأداء'),
        ('comprehensive', 'تقرير شامل'),
    ]
    
    STATUS_CHOICES = [
        ('pending', 'قيد المعالجة'),
        ('completed', 'مكتمل'),
        ('failed', 'فشل'),
    ]
    
    report_type = models.CharField(max_length=20, choices=REPORT_TYPES, verbose_name='نوع التقرير')
    requested_by = models.ForeignKey('accounts.CustomUser', on_delete=models.CASCADE, verbose_name='طلب بواسطة')
    requested_at = models.DateTimeField(auto_now_add=True, verbose_name='تاريخ الطلب')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name='الحالة')
    file_path = models.CharField(max_length=500, blank=True, null=True, verbose_name='مسار الملف')
    error_message = models.TextField(blank=True, null=True, verbose_name='رسالة الخطأ')
    
    class Meta:
        verbose_name = 'طلب تقرير'
        verbose_name_plural = 'طلبات التقارير'
        ordering = ['-requested_at']
    
    def __str__(self):
        return f"{self.get_report_type_display()} - {self.requested_by.username} - {self.get_status_display()}"