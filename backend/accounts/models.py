from django.db import models

# Create your models here.
# accounts/models.py
from django.contrib.auth.models import AbstractUser
from django.db import models
import uuid
from django.utils import timezone
from datetime import timedelta

class CustomUser(AbstractUser):
    def str(self):
        return self.username

class PasswordResetToken(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    token = models.CharField(max_length=100, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_used = models.BooleanField(default=False)
    
    def __str__(self):
        return f"Reset token for {self.user.username}"
    
    def is_expired(self):
        # التوكن صالح لمدة ساعة واحدة
        return timezone.now() > self.created_at + timedelta(hours=1)
    
    def generate_token(self):
        return str(uuid.uuid4())

class DriverProfile(models.Model):
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE)
    date_of_birth = models.DateField()
    gender = models.CharField(max_length=10, choices=[('ذكر', 'ذكر'), ('أنثى', 'أنثى')])
    vehicle_info = models.CharField(max_length=255)
    phone = models.CharField(max_length=15)  # زيادة الطول ليتناسب مع أرقام الهواتف السورية
    vehicle_number = models.CharField(max_length=20, blank=True, null=True)  # إضافة رقم السيارة
    drivers_license = models.FileField(upload_to='licenses/', blank=True, null=True)
    profile_picture = models.FileField(upload_to='profile_pictures/', blank=True, null=True)
    overall_rating = models.FloatField(default=5.0)
    ratings_count = models.PositiveIntegerField(default=0)

    def __str__(self):
        return self.user.username

class RiderProfile(models.Model):
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE)
    phone = models.CharField(max_length=15)  # زيادة الطول ليتناسب مع أرقام الهواتف السورية
    state = models.CharField(max_length=50, default='سليم')  # إضافة حقل الحالة الصحية
    gender = models.CharField(max_length=10, choices=[('ذكر', 'ذكر'), ('أنثى', 'أنثى'), ('غير محدد', 'غير محدد')], default='غير محدد')
    overall_rating = models.FloatField(default=5.0)
    ratings_count = models.PositiveIntegerField(default=0)

    def str(self):
        return self.user.username


class SavedLocation(models.Model):
    rider = models.ForeignKey(
        RiderProfile, 
        on_delete=models.CASCADE, 
        related_name='saved_locations'
    )
    name = models.CharField(max_length=50, help_text="مثال: البيت، العمل، ...")
    latitude = models.FloatField()
    longitude = models.FloatField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name}: ({self.latitude}, {self.longitude})"