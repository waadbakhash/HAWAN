# rides/views.py
import math
import requests
from django.utils import timezone
from django.db import models
from rest_framework import generics, permissions, status
from rest_framework.views import APIView
from rest_framework.response import Response
from .models import ActiveDriver, CarRequest, RideHistory
from .serializers import ActiveDriverSerializer, CarRequestSerializer, RideHistorySerializer
from accounts.models import DriverProfile, RiderProfile
from django.shortcuts import render
from django.http import JsonResponse, HttpResponse
from django.contrib.auth.decorators import user_passes_test
from django.contrib.admin.views.decorators import staff_member_required
from django.views.decorators.csrf import csrf_exempt
from django.db.models import Count, Avg, Sum, Q
from datetime import datetime, timedelta
import json
import csv
import os
from .models import RideHistory, CarRequest, ReportRequest

"""
طبقة توحيد: نحول أي مدخلات عربية/إنجليزية إلى رموز داخلية موحّدة بالإنجليزية
القيم الداخلية (canonical):
- gender: 'male' | 'female'
- age_group: '18_40' | 'above_40'
- vehicle_type: 'vip' | 'comfort' | 'economy' | 'bike' | 'taxi' | 'unspecified'
"""

def normalize_gender(value):
    if not value:
        return None
    mapping = {
        # male
        'male': 'male', 'Male': 'male', 'M': 'male', 'm': 'male', 'ذكر': 'male',
        # female
        'female': 'female', 'Female': 'female', 'F': 'female', 'f': 'female', 'أنثى': 'female'
    }
    return mapping.get(str(value).strip(), None)

def normalize_age_group(value):
    if not value:
        return None
    mapping = {
        '18-40': '18_40', '18 — 40': '18_40', '18 إلى 40': '18_40', '18 الى 40': '18_40', '18_40': '18_40',
        'above_40': 'above_40', 'فوق 40': 'above_40', 'أكثر من 40': 'above_40'
    }
    return mapping.get(str(value).strip(), None)

def normalize_vehicle_type(value):
    if not value:
        return None
    v = str(value).strip()
    mapping = {
        # سيارات
        'سيارات VIP': 'vip', 'VIP': 'vip', 'vip': 'vip',
        'سيارات مريحة': 'comfort', 'Comfort': 'comfort', 'comfort': 'comfort',
        'سيارات اقتصادية': 'economy', 'Economy': 'economy', 'economy': 'economy',
        # دراجة
        'دراجة': 'bike', 'دراجات': 'bike', 'Bike': 'bike', 'bike': 'bike',
        # تاكسي
        'تاكسي': 'taxi', 'Taxi': 'taxi', 'taxi': 'taxi',
        # غير محدد
        'غير محدد': 'unspecified', 'Unspecified': 'unspecified', 'unspecified': 'unspecified'
    }
    return mapping.get(v, None)
from accounts.models import DriverProfile, RiderProfile

def is_superuser(user):
    return user.is_superuser

 

# دالة حساب وقت الرحلة باستخدام OSRM API (بالثواني)
def calculate_travel_time(lat1, lon1, lat2, lon2):
    url = f"http://router.project-osrm.org/route/v1/driving/{lon1},{lat1};{lon2},{lat2}?overview=false"
    try:
        response = requests.get(url, timeout=10)  # إضافة timeout
        data = response.json()
        if data.get("code") == "Ok" and data.get("routes"):
            duration = data["routes"][0]["duration"]
            return duration
    except Exception as e:
        print("Error in OSRM API:", e)
    return None

# دالة حساب المسافة باستخدام صيغة هافرساين
def calculate_distance_haversine(lat1, lon1, lat2, lon2):
    """حساب المسافة بين نقطتين باستخدام صيغة هافرساين"""
    try:
        # تحويل الإحداثيات إلى راديان
        lat1_rad = math.radians(lat1)
        lon1_rad = math.radians(lon1)
        lat2_rad = math.radians(lat2)
        lon2_rad = math.radians(lon2)
        
        # صيغة هافرساين
        dlat = lat2_rad - lat1_rad
        dlon = lon2_rad - lon1_rad
        a = math.sin(dlat/2)**2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlon/2)**2
        c = 2 * math.asin(math.sqrt(a))
        
        # نصف قطر الأرض بالكيلومترات
        r = 6371
        distance = c * r
        
        return distance
    except Exception as e:
        print(f"خطأ في حساب المسافة: {str(e)}")
        return None

# دالة إعادة تعيين الطلبات المعلقة
def reassign_pending_rides():
    """دالة لإعادة تعيين جميع الطلبات المعلقة التي ليس لها سائق"""
    unassigned_pending_rides = CarRequest.objects.filter(status="pending", assigned_driver=None)
    
    for ride in unassigned_pending_rides:
        try:
            nearest_driver = assign_nearest_driver(ride)
            if nearest_driver:
                ride.assigned_driver = nearest_driver
                ride.save()
        except Exception as e:
            print(f"خطأ في إعادة تعيين الطلب {ride.id}: {str(e)}")

# دالة تعيين أقرب سائق بحيث يتم استبعاد السائقين إذا كان تقييمهم أقل من الحد الذي أدخله الراكب
def assign_nearest_driver(car_request):
    """
    دالة تعيين السائق الأقرب مع فلترة صارمة باستخدام دوال Python الجاهزة
    """
    # الحصول على قائمة السائقين المحاولين
    attempted_ids = set(car_request.attempted_drivers.all().values_list('id', flat=True))
    
    # ===== فلترة صارمة باستخدام دوال Python الجاهزة =====
    
    # 1. الحصول على جميع السائقين النشطين
    all_active_drivers = list(ActiveDriver.objects.all())
    
    if not all_active_drivers:
        return None
    
    # 2. فلترة حسب الجنس - فلترة صارمة باستخدام filter
    if car_request.driver_gender:
        requested_gender = normalize_gender(car_request.driver_gender)
        
        candidates = list(filter(
            lambda driver: normalize_gender(driver.driver.gender) == requested_gender,
            all_active_drivers
        ))
        
        if not candidates:
            return None
    else:
        candidates = all_active_drivers
    
    # 3. فلترة حسب العمر - فلترة صارمة باستخدام filter
    if car_request.driver_age_group:
        age_group_norm = normalize_age_group(car_request.driver_age_group)
        if age_group_norm == '18-40':
            candidates = list(filter(
                lambda driver: 18 <= calculate_driver_age(driver.driver) <= 40,
                candidates
            ))
        elif age_group_norm == 'above_40':
            candidates = list(filter(
                lambda driver: calculate_driver_age(driver.driver) > 40,
                candidates
            ))
        
        if not candidates:
            return None
    
    # 4. فلترة حسب نوع المركبة - فلترة صارمة باستخدام filter
    vehicle_norm = normalize_vehicle_type(car_request.vehicle_type)
    if vehicle_norm and vehicle_norm != 'unspecified':
        candidates = list(filter(
            lambda driver: normalize_vehicle_type(driver.driver.vehicle_info) == vehicle_norm,
            candidates
        ))
        
        if not candidates:
            return None
    
    # 5. فلترة حسب التقييم - فلترة صارمة باستخدام filter
    if car_request.min_driver_rating > 0:
        candidates = list(filter(
            lambda driver: driver.driver.overall_rating >= car_request.min_driver_rating,
            candidates
        ))
        
        if not candidates:
            return None
    
    # 6. استبعاد السائقين المحاولين باستخدام filter
    candidates = list(filter(
        lambda driver: driver.driver.id not in attempted_ids,
        candidates
    ))
    
    if not candidates:
        return None
    
    # 7. حساب مقاييس القرب: ETA عبر OSRM ثم المسافة (fallback)
    MAX_DISTANCE_KM = 50
    ranked_candidates = []  # (active_driver, eta_seconds or None, distance_km or inf)

    for driver in candidates:
        # حساب المسافة كمرشح أولي والاستبعاد خارج النطاق
        distance = calculate_distance_haversine(
            car_request.start_location_latitude,
            car_request.start_location_longitude,
            driver.latitude,
            driver.longitude
        )

        if distance is None or distance > MAX_DISTANCE_KM:
            continue

        # محاولة حساب زمن القيادة عبر OSRM
        eta_seconds = calculate_travel_time(
            car_request.start_location_latitude,
            car_request.start_location_longitude,
            driver.latitude,
            driver.longitude
        )

        ranked_candidates.append((driver, eta_seconds, distance))

    if not ranked_candidates:
        return None

    # 8. ترتيب مركب: ETA ثم المسافة ثم التقييم وعدد التقييمات (كاسرات تعادل)
    def sort_key(item):
        active_driver, eta, dist = item
        driver_profile = active_driver.driver
        # استخدم قيمة كبيرة إذا لم يتوفر ETA لضمان قدوم من لديه ETA أولاً
        eta_for_sort = eta if eta is not None else float('inf')
        # التقييم أعلى أولاً، لذلك نستخدم سالب التقييم
        return (eta_for_sort, dist, -driver_profile.overall_rating, -driver_profile.ratings_count)

    ranked_candidates.sort(key=sort_key)

    # اختيار المرشح الأفضل
    best_candidate, best_eta, best_distance = ranked_candidates[0]
    nearest_driver = best_candidate.driver
    
    # تأكيد نهائي من التوافق
    if is_driver_compatible_with_request(nearest_driver, car_request):
        # تحقق إضافي من التوافق
        if nearest_driver.gender == 'أنثى' and car_request.driver_gender in ['Male', 'ذكر']:
            return None
        
        if nearest_driver.gender == 'ذكر' and car_request.driver_gender in ['Female', 'أنثى']:
            return None
        
        return nearest_driver
    else:
        return None

def assign_nearest_driver_fallback(car_request, filtered_candidates):
    """حل بديل لتعيين السائق عند فشل حساب الوقت"""
    
    if not filtered_candidates:
        return None
    
    # اختيار أقرب سائق حسب المسافة
    nearest_candidate, distance = filtered_candidates[0]
    nearest_driver = nearest_candidate.driver
    
    return nearest_driver

def calculate_driver_age(driver_profile):
    """حساب عمر السائق"""
    from datetime import date
    today = date.today()
    age = today.year - driver_profile.date_of_birth.year - ((today.month, today.day) < (driver_profile.date_of_birth.month, driver_profile.date_of_birth.day))
    return age

def is_driver_compatible_with_request(driver_profile, car_request):
    """
    فحص توافق السائق مع الطلب
    يتحقق من الجنس والعمر ونوع المركبة والتقييم
    """
    
    # 1. فحص الجنس
    if car_request.driver_gender:
        requested_gender = normalize_gender(car_request.driver_gender)
        
        if driver_profile.gender != requested_gender:
            return False
    
    # 2. فحص العمر
    if car_request.driver_age_group:
        driver_age = calculate_driver_age(driver_profile)
        age_group_norm = normalize_age_group(car_request.driver_age_group)
        if age_group_norm == '18-40':
            if not (18 <= driver_age <= 40):
                return False
        elif age_group_norm == 'above_40':
            if driver_age <= 40:
                return False
    
    # 3. فحص نوع المركبة
    vehicle_norm = normalize_vehicle_type(car_request.vehicle_type)
    if vehicle_norm and vehicle_norm != 'unspecified':
        if normalize_vehicle_type(driver_profile.vehicle_info) != vehicle_norm:
            return False
    
    # 4. فحص التقييم
    if car_request.min_driver_rating > 0:
        if driver_profile.overall_rating < car_request.min_driver_rating:
            return False
    
    return True

def get_compatible_drivers(car_request):
    """
    الحصول على قائمة السائقين المتوافقين مع الطلب
    """
    
    # الحصول على جميع السائقين النشطين
    active_drivers = ActiveDriver.objects.all()
    
    compatible_drivers = []
    
    for active_driver in active_drivers:
        driver_profile = active_driver.driver
        
        if is_driver_compatible_with_request(driver_profile, car_request):
            # حساب المسافة
            distance = calculate_distance_haversine(
                car_request.start_location_latitude,
                car_request.start_location_longitude,
                active_driver.latitude,
                active_driver.longitude
            )
            
            if distance is not None and distance <= 50:  # الحد الأقصى 50 كم
                compatible_drivers.append((active_driver, distance))
    
    # ترتيب السائقين حسب المسافة
    compatible_drivers.sort(key=lambda x: x[1])
    
    return compatible_drivers

def check_driver_availability_by_gender(requested_gender):
    """فحص توفر السائقين حسب الجنس المطلوب"""
    
    # البحث عن السائقين النشطين من الجنس المطلوب
    available_drivers = ActiveDriver.objects.filter(driver__gender=requested_gender)
    
    return available_drivers

def get_driver_gender_display(gender):
    """تحويل عرض الجنس من الإنجليزية إلى العربية"""
    gender_mapping = {
        'Male': 'ذكر',
        'Female': 'أنثى',
        'ذكر': 'ذكر',
        'أنثى': 'أنثى'
    }
    return gender_mapping.get(gender, gender)



class AddActiveDriverView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        try:
            driver_profile = request.user.driverprofile
        except DriverProfile.DoesNotExist:
            return Response({"error": "Driver profile not found."},
                            status=status.HTTP_404_NOT_FOUND)
        
        # التحقق من وجود السائق في القائمة النشطة
        try:
            existing_active = ActiveDriver.objects.get(driver=driver_profile)
            # إذا كان موجود، قم بتحديث موقعه فقط
            serializer = ActiveDriverSerializer(existing_active, data=request.data, partial=True)
            if serializer.is_valid():
                serializer.save()
                return Response(serializer.data, status=status.HTTP_200_OK)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        except ActiveDriver.DoesNotExist:
            # إذا لم يكن موجود، أضفه جديد
            serializer = ActiveDriverSerializer(data=request.data)
            if serializer.is_valid():
                serializer.save(driver=driver_profile)
                
                # محاولة إعادة تعيين الطلبات المعلقة
                reassign_pending_rides()
                
                return Response(serializer.data, status=status.HTTP_201_CREATED)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)



class RemoveActiveDriverView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        try:
            driver_profile = request.user.driverprofile
        except DriverProfile.DoesNotExist:
            return Response({"error": "Driver profile not found."},
                            status=status.HTTP_404_NOT_FOUND)
        try:
            active_driver = ActiveDriver.objects.get(driver=driver_profile)
        except ActiveDriver.DoesNotExist:
            return Response({"error": "Active driver entry not found."},
                            status=status.HTTP_404_NOT_FOUND)
        active_driver.delete()
        return Response({"message": "Active driver removed successfully."}, 
                        status=status.HTTP_200_OK)







# طلب رحلة من قبل الراكب مع تحديد الحد الأدنى للتقييم
class RequestCarView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def post(self, request):
        serializer = CarRequestSerializer(data=request.data)
        if serializer.is_valid():
            try:
                rider_profile = RiderProfile.objects.get(user=request.user)
            except RiderProfile.DoesNotExist:
                return Response({"error": "No RiderProfile found for this user."}, status=status.HTTP_404_NOT_FOUND)
            # تحقق صارم: إذا كان الراكب ذكر لا يمكنه طلب سائقة أنثى
            try:
                requested_gender = request.data.get('driver_gender')
                if requested_gender in ['Female', 'أنثى'] and rider_profile.gender == 'ذكر':
                    return Response({
                        "error": "غير مسموح لراكب ذكر بطلب سائقة أنثى"
                    }, status=status.HTTP_400_BAD_REQUEST)
            except Exception as e:
                print("خطأ في التحقق من شرط الجنس:", e)
            
            car_request = serializer.save(user=rider_profile)
            
            # التحقق من توفر السائقين قبل إنشاء الطلب
            available_drivers_info = self._check_driver_availability(car_request)
            
            if not available_drivers_info['has_available_drivers']:
                # حذف الطلب إذا لم توجد سائقين متاحين
                car_request.delete()
                
                # إرجاع رسالة مفصلة للراكب
                error_message = self._generate_no_drivers_message(available_drivers_info)
                return Response({
                    "error": "لا يوجد سائق نشط متوافق مع متطلباتك",
                    "details": error_message,
                    "suggestion": "يرجى تعديل متطلباتك والمحاولة مرة أخرى"
                }, status=status.HTTP_404_NOT_FOUND)
            
            # محاولة تعيين أقرب سائق نشط
            try:
                nearest_driver = assign_nearest_driver(car_request)
                if nearest_driver:
                    # تحقق نهائي إضافي من التوافق قبل التعيين
                    if not self._verify_driver_compatibility(nearest_driver, car_request):
                        car_request.delete()
                        return Response({
                            "error": "حدث خطأ في النظام - تم العثور على سائق غير متوافق",
                            "suggestion": "يرجى المحاولة مرة أخرى"
                        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
                    
                    car_request.assigned_driver = nearest_driver
                    car_request.save()
                    
                    # إرسال إشعار فوري للسائق المعين
                    self._notify_driver_new_ride(car_request, nearest_driver)
                    
                    return Response({
                        "message": "تم تعيين سائق بنجاح!",
                        "ride_id": car_request.id,
                        "driver_name": nearest_driver.user.username,
                        "driver_rating": nearest_driver.overall_rating,
                        "driver_gender": nearest_driver.gender,
                        "driver_vehicle": nearest_driver.vehicle_info
                    }, status=status.HTTP_200_OK)
                else:
                    # في حالة عدم العثور على سائق (قد يكون حدث خطأ)
                    car_request.delete()
                    return Response({
                        "error": "حدث خطأ في تعيين السائق",
                        "suggestion": "يرجى المحاولة مرة أخرى"
                    }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
                    
            except Exception as e:
                print(f"خطأ في تعيين السائق: {str(e)}")
                car_request.delete()
                return Response({
                    "error": "حدث خطأ في النظام",
                    "suggestion": "يرجى المحاولة مرة أخرى"
                }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
            
            return Response({"message": "Request stored successfully.", "ride_id": car_request.id}, status=status.HTTP_200_OK)
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    def _check_driver_availability(self, car_request):
        """
        التحقق من توفر السائقين المتوافقين مع متطلبات الراكب
        """
        
        # الحصول على جميع السائقين النشطين
        all_active_drivers = ActiveDriver.objects.all()
        
        if all_active_drivers.count() == 0:
            return {
                'has_available_drivers': False,
                'total_active_drivers': 0,
                'gender_issue': None,
                'vehicle_issue': None,
                'rating_issue': None,
                'age_issue': None,
                'message': 'لا يوجد سائقين نشطين حالياً'
            }
        
        # فحص حسب الجنس
        gender_compatible = all_active_drivers
        if car_request.driver_gender:
            gender_mapping = {
                'Male': 'ذكر',
                'Female': 'أنثى',
                'ذكر': 'ذكر',
                'أنثى': 'أنثى'
            }
            requested_gender = gender_mapping.get(car_request.driver_gender, car_request.driver_gender)
            gender_compatible = all_active_drivers.filter(driver__gender=requested_gender)
        
        # فحص حسب نوع السيارة
        vehicle_compatible = gender_compatible
        if car_request.vehicle_type and car_request.vehicle_type != 'غير محدد':
            vehicle_compatible = gender_compatible.filter(driver__vehicle_info=car_request.vehicle_type)
        
        # فحص حسب التقييم
        rating_compatible = vehicle_compatible
        if car_request.min_driver_rating > 0:
            rating_compatible = vehicle_compatible.filter(driver__overall_rating__gte=car_request.min_driver_rating)
        
        # فحص حسب العمر
        age_compatible = rating_compatible
        if car_request.driver_age_group:
            if car_request.driver_age_group == '18-40':
                age_compatible = rating_compatible.filter(
                    driver__date_of_birth__lte=timezone.now().date() - timedelta(days=18*365),
                    driver__date_of_birth__gte=timezone.now().date() - timedelta(days=40*365)
                )
            elif car_request.driver_age_group == 'above_40':
                age_compatible = rating_compatible.filter(
                    driver__date_of_birth__lt=timezone.now().date() - timedelta(days=40*365)
                )
        
        # تحديد المشكلة إذا لم توجد سائقين متوافقين
        issues = []
        if age_compatible.count() == 0:
            if rating_compatible.count() == 0:
                if vehicle_compatible.count() == 0:
                    if gender_compatible.count() == 0:
                        issues.append(f"لا يوجد سائقين نشطين من الجنس المطلوب")
                    else:
                        issues.append(f"لا يوجد سائقين من الجنس المطلوب لديهم نوع السيارة المطلوبة")
                else:
                    issues.append(f"لا يوجد سائقين من الجنس المطلوب ونوع السيارة المطلوبة لديهم التقييم المطلوب")
            else:
                issues.append(f"لا يوجد سائقين من الجنس المطلوب ونوع السيارة المطلوبة والتقييم المطلوب في الفئة العمرية المطلوبة")
        
        return {
            'has_available_drivers': age_compatible.count() > 0,
            'total_active_drivers': all_active_drivers.count(),
            'gender_compatible': gender_compatible.count(),
            'vehicle_compatible': vehicle_compatible.count(),
            'rating_compatible': rating_compatible.count(),
            'age_compatible': age_compatible.count(),
            'issues': issues,
            'message': ' و '.join(issues) if issues else 'تم العثور على سائقين متوافقين'
        }
    
    def _generate_no_drivers_message(self, availability_info):
        """
        إنشاء رسالة مفصلة لعدم توفر السائقين
        """
        message_parts = []
        
        if availability_info['total_active_drivers'] == 0:
            return "لا يوجد سائقين نشطين حالياً"
        
        if availability_info['gender_compatible'] == 0:
            message_parts.append("الجنس المطلوب")
        
        if availability_info['vehicle_compatible'] == 0:
            message_parts.append("نوع السيارة المطلوبة")
        
        if availability_info['rating_compatible'] == 0:
            message_parts.append("التقييم المطلوب")
        
        if availability_info['age_compatible'] == 0:
            message_parts.append("الفئة العمرية المطلوبة")
        
        if message_parts:
            return f"لا يوجد سائقين نشطين يتوافقون مع: {', '.join(message_parts)}"
        
        return "لا يوجد سائقين متوافقين مع متطلباتك"
    
    def _verify_driver_compatibility(self, driver, car_request):
        """
        تحقق نهائي إضافي من توافق السائق مع الطلب
        """
        
        # 1. فحص الجنس
        if car_request.driver_gender:
            gender_mapping = {
                'Male': 'ذكر',
                'Female': 'أنثى',
                'ذكر': 'ذكر',
                'أنثى': 'أنثى'
            }
            requested_gender = gender_mapping.get(car_request.driver_gender, car_request.driver_gender)
            
            if driver.gender != requested_gender:
                return False
        
        # 2. فحص العمر
        if car_request.driver_age_group:
            driver_age = self._calculate_driver_age(driver)
            
            if car_request.driver_age_group == '18-40':
                if not (18 <= driver_age <= 40):
                    return False
            elif car_request.driver_age_group == 'above_40':
                if driver_age <= 40:
                    return False
        
        # 3. فحص نوع السيارة
        if car_request.vehicle_type and car_request.vehicle_type != 'غير محدد':
            if driver.vehicle_info != car_request.vehicle_type:
                return False
        
        # 4. فحص التقييم
        if car_request.min_driver_rating > 0:
            if driver.overall_rating < car_request.min_driver_rating:
                return False
        
        return True
    
    def _calculate_driver_age(self, driver_profile):
        """حساب عمر السائق"""
        from datetime import date
        today = date.today()
        age = today.year - driver_profile.date_of_birth.year - ((today.month, today.day) < (driver_profile.date_of_birth.month, driver_profile.date_of_birth.day))
        return age
    
    def _notify_driver_new_ride(self, car_request, driver):
        """إرسال إشعار فوري للسائق المعين"""
        try:
            # هنا يمكن إضافة WebSocket أو Push Notification
            # حالياً سنستخدم الـ polling المحسن
            
            # تحديث قاعدة البيانات لإشارة وجود طلب جديد
            from django.core.cache import cache
            cache_key = f"new_ride_notification_{driver.id}"
            cache.set(cache_key, car_request.id, timeout=300)  # 5 دقائق
            
        except Exception as e:
            print(f"خطأ في إرسال الإشعار للسائق: {str(e)}")
    
    def _notify_all_active_drivers(self, car_request):
        """إرسال إشعار لجميع السائقين النشطين"""
        try:
            from rides.models import ActiveDriver
            active_drivers = ActiveDriver.objects.all()
            
            for active_driver in active_drivers:
                # تحديث قاعدة البيانات لإشارة وجود طلب جديد
                from django.core.cache import cache
                cache_key = f"new_ride_notification_{active_driver.driver.id}"
                cache.set(cache_key, car_request.id, timeout=300)  # 5 دقائق
            
        except Exception as e:
            print(f"خطأ في إرسال الإشعار للسائقين: {str(e)}")

# استعلام حالة الرحلة (لدى الراكب والسائق)
class RideStatusView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def get(self, request, ride_id):
        # البحث أولاً في CarRequest (الرحلات النشطة)
        car_request = None
        ride_history = None
        
        try:
            car_request = CarRequest.objects.get(id=ride_id)
            
            # التحقق من أن المستخدم هو صاحب الطلب أو السائق المعين
            is_rider = car_request.user and car_request.user.user == request.user
            is_driver = car_request.assigned_driver and car_request.assigned_driver.user == request.user
            
            if not is_rider and not is_driver:
                return Response({"error": "Access denied. This ride request does not belong to you."}, status=status.HTTP_403_FORBIDDEN)
                
        except CarRequest.DoesNotExist:
            # البحث في RideHistory (الرحلات المكتملة)
            try:
                ride_history = RideHistory.objects.get(id=ride_id)
                
                # التحقق من أن المستخدم هو صاحب الرحلة أو السائق
                is_rider = ride_history.rider and ride_history.rider.user == request.user
                is_driver = ride_history.driver and ride_history.driver.user == request.user
                
                if not is_rider and not is_driver:
                    return Response({"error": "Access denied. This ride does not belong to you."}, status=status.HTTP_403_FORBIDDEN)
                    
            except RideHistory.DoesNotExist:
                return Response({"error": "Ride request not found."}, status=status.HTTP_404_NOT_FOUND)
        
        # تحديد البيانات بناءً على نوع الرحلة
        if car_request:
            # رحلة نشطة
            data = {
                "status": car_request.status, 
                "fare": car_request.fare,
                "assigned_driver": None,
                "distance": None,  # إضافة حقل المسافة
                "estimated_time": None  # إضافة حقل الوقت المتوقع
            }
            
            if car_request.assigned_driver:
                # حساب المسافة والوقت المتوقع
                try:
                    # البحث عن السائق النشط
                    active_driver = ActiveDriver.objects.get(driver=car_request.assigned_driver)
                    
                    # حساب المسافة
                    distance = calculate_distance_haversine(
                        car_request.start_location_latitude,
                        car_request.start_location_longitude,
                        active_driver.latitude,
                        active_driver.longitude
                    )
                    
                    # حساب الوقت المتوقع
                    estimated_time = calculate_travel_time(
                        car_request.start_location_latitude,
                        car_request.start_location_longitude,
                        active_driver.latitude,
                        active_driver.longitude
                    )
                    
                    if distance is not None:
                        data["distance"] = round(distance, 2)
                    
                    if estimated_time is not None:
                        data["estimated_time"] = round(estimated_time / 60, 1)  # تحويل إلى دقائق
                        
                except ActiveDriver.DoesNotExist:
                    pass
                except Exception as e:
                    print(f"خطأ في حساب المسافة/الوقت: {str(e)}")
                
                data["assigned_driver"] = {
                    "username": car_request.assigned_driver.user.username,
                    "phone": car_request.assigned_driver.phone,
                    "profile_picture": request.build_absolute_uri(car_request.assigned_driver.profile_picture.url)
                                    if car_request.assigned_driver.profile_picture else None,
                    "overall_rating": car_request.assigned_driver.overall_rating,
                }
        else:
            # رحلة مكتملة
            data = {
                "status": "completed",  # الرحلات المكتملة لها حالة completed
                "fare": ride_history.fare,
                "assigned_driver": None,
                "distance": None,
                "estimated_time": None
            }
            
            if ride_history.driver:
                data["assigned_driver"] = {
                    "username": ride_history.driver.user.username,
                    "phone": ride_history.driver.phone,
                    "profile_picture": request.build_absolute_uri(ride_history.driver.profile_picture.url)
                                    if ride_history.driver.profile_picture else None,
                    "overall_rating": ride_history.driver.overall_rating,
                }
            
        return Response(data, status=status.HTTP_200_OK)

# استعلام الطلبات المخصصة للسائق (الحالة: pending)

class DriverPendingRideView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def get(self, request):
        try:
            driver_profile = request.user.driverprofile
        except DriverProfile.DoesNotExist:
            return Response({"error": "Driver profile not found."}, status=status.HTTP_404_NOT_FOUND)
        
        # التحقق من أن السائق نشط
        try:
            active_driver = ActiveDriver.objects.get(driver=driver_profile)
        except ActiveDriver.DoesNotExist:
            return Response({"error": "Driver is not active. Please activate first."}, status=status.HTTP_400_BAD_REQUEST)
        
        # فحص الإشعارات الفورية
        self._check_new_ride_notifications(driver_profile)
        
        # تشخيص مفصل للطلبات المعلقة
        diagnose_pending_rides()
        
        # محاولة إعادة تعيين الطلبات المعلقة التي ليس لها سائق
        reassign_pending_rides()
        
        # البحث عن الطلبات المتاحة لهذا السائق
        
        # 1. الطلبات المعينة لهذا السائق
        assigned_rides = CarRequest.objects.filter(
            status="pending",
            assigned_driver=driver_profile
        )
        
        # 2. الطلبات غير المعينة التي لم يحاولها هذا السائق
        unassigned_rides = CarRequest.objects.filter(
            status="pending",
            assigned_driver=None
        ).exclude(attempted_drivers=driver_profile)
        
        # دمج الطلبات المتاحة
        available_rides = []
        
        # إضافة الطلبات المعينة
        for ride in assigned_rides:
            # فحص توافق السائق مع الطلب
            if is_driver_compatible_with_request(driver_profile, ride):
                available_rides.append(ride)
        
        # إضافة الطلبات غير المعينة
        for ride in unassigned_rides:
            # فحص توافق السائق مع الطلب
            if is_driver_compatible_with_request(driver_profile, ride):
                available_rides.append(ride)
        
        # تحويل القائمة إلى QuerySet للـ serializer
        if available_rides:
            ride_ids = [ride.id for ride in available_rides]
            available_rides_queryset = CarRequest.objects.filter(id__in=ride_ids)
            serializer = CarRequestSerializer(available_rides_queryset, many=True)
            
            # إضافة معلومات المسافة والوقت لكل طلب
            rides_data = serializer.data
            for i, ride_data in enumerate(rides_data):
                try:
                    # حساب المسافة
                    distance = calculate_distance_haversine(
                        ride.start_location_latitude,
                        ride.start_location_longitude,
                        active_driver.latitude,
                        active_driver.longitude
                    )
                    
                    # حساب الوقت المتوقع
                    estimated_time = calculate_travel_time(
                        ride.start_location_latitude,
                        ride.start_location_longitude,
                        active_driver.latitude,
                        active_driver.longitude
                    )
                    
                    if distance is not None:
                        rides_data[i]["distance"] = round(distance, 2)
                    
                    if estimated_time is not None:
                        rides_data[i]["estimated_time"] = round(estimated_time / 60, 1)  # تحويل إلى دقائق
                        
                except Exception as e:
                    rides_data[i]["distance"] = None
                    rides_data[i]["estimated_time"] = None
            
            return Response(rides_data, status=status.HTTP_200_OK)
        else:
            return Response([], status=status.HTTP_200_OK)
    
    def _check_new_ride_notifications(self, driver_profile):
        """فحص الإشعارات الفورية للطلبات الجديدة"""
        try:
            from django.core.cache import cache
            cache_key = f"new_ride_notification_{driver_profile.id}"
            new_ride_id = cache.get(cache_key)
            
            if new_ride_id:
                # حذف الإشعار بعد قراءته
                cache.delete(cache_key)
                
                # محاولة تعيين الطلب لهذا السائق إذا كان متاحاً
                try:
                    car_request = CarRequest.objects.get(id=new_ride_id, status="pending")
                    if car_request.assigned_driver is None:
                        car_request.assigned_driver = driver_profile
                        car_request.save()
                except CarRequest.DoesNotExist:
                    pass
        except Exception as e:
            print(f"خطأ في فحص الإشعارات: {str(e)}")

# قبول الرحلة من قبل السائق
class AcceptRideView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def post(self, request, ride_id):
        try:
            driver_profile = request.user.driverprofile
        except DriverProfile.DoesNotExist:
            return Response({"error": "Driver profile not found."}, status=status.HTTP_404_NOT_FOUND)
        
        try:
            # البحث عن الطلب المتاح (pending)
            car_request = CarRequest.objects.get(id=ride_id)
            
            # التحقق من أن الطلب في حالة pending
            if car_request.status != "pending":
                return Response({"error": "Ride request is not in pending status."}, status=status.HTTP_400_BAD_REQUEST)
            
            # التحقق من أن السائق يمكنه قبول هذا الطلب
            can_accept = False
            
            # إذا كان الطلب معين لهذا السائق
            if car_request.assigned_driver == driver_profile:
                can_accept = True
            # إذا كان الطلب غير معين ولم يحاوله هذا السائق
            elif car_request.assigned_driver is None and not car_request.attempted_drivers.filter(id=driver_profile.id).exists():
                can_accept = True
            
            if not can_accept:
                return Response({"error": "Ride request not available for this driver."}, status=status.HTTP_404_NOT_FOUND)
            
            # التحقق من التوافق الشامل للسائق مع الطلب
            if not is_driver_compatible_with_request(driver_profile, car_request):
                return Response({"error": "Driver does not meet the requirements for this ride request."}, status=status.HTTP_400_BAD_REQUEST)
            
            # قبول الطلب
            car_request.assigned_driver = driver_profile
            car_request.status = "accepted"
            car_request.save()
            
            return Response({
                "message": "Ride accepted successfully.",
                "ride_id": car_request.id,
                "status": car_request.status
            }, status=status.HTTP_200_OK)
            
        except CarRequest.DoesNotExist:
            return Response({"error": "Ride request not found."}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            print(f"خطأ في قبول الطلب: {str(e)}")
            return Response({"error": "An error occurred while accepting the ride."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

# رفض الرحلة من قبل السائق وإعادة تعيين سائق آخر
class RejectRideView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def post(self, request, ride_id):
        try:
            driver_profile = request.user.driverprofile
        except DriverProfile.DoesNotExist:
            return Response({"error": "Driver profile not found."}, status=status.HTTP_404_NOT_FOUND)
        
        try:
            # البحث عن الطلب المتاح (pending)
            car_request = CarRequest.objects.get(id=ride_id)
            
            # التحقق من أن الطلب في حالة pending
            if car_request.status != "pending":
                return Response({"error": "Ride request is not in pending status."}, status=status.HTTP_400_BAD_REQUEST)
            
            # التحقق من أن السائق يمكنه رفض هذا الطلب
            can_reject = False
            
            # إذا كان الطلب معين لهذا السائق
            if car_request.assigned_driver == driver_profile:
                can_reject = True
            # إذا كان الطلب غير معين ولم يحاوله هذا السائق
            elif car_request.assigned_driver is None and not car_request.attempted_drivers.filter(id=driver_profile.id).exists():
                can_reject = True
            
            if not can_reject:
                return Response({"error": "Ride request not available for this driver."}, status=status.HTTP_404_NOT_FOUND)
            
            # إضافة السائق لقائمة المحاولات
            car_request.attempted_drivers.add(driver_profile)
            
            # إذا كان الطلب معين لهذا السائق، قم بإزالة التعيين
            if car_request.assigned_driver == driver_profile:
                car_request.assigned_driver = None
            
            # محاولة تعيين سائق جديد
            new_driver = assign_nearest_driver(car_request)
            if new_driver:
                car_request.assigned_driver = new_driver
                car_request.save()
                return Response({
                    "message": "Ride rejected. New driver assigned.",
                    "new_driver": new_driver.user.username
                }, status=status.HTTP_200_OK)
            else:
                car_request.save()
                return Response({
                    "message": "Ride rejected. No new driver available."
                }, status=status.HTTP_200_OK)
                
        except CarRequest.DoesNotExist:
            return Response({"error": "Ride request not found."}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            print(f"خطأ في رفض الطلب: {str(e)}")
            return Response({"error": "An error occurred while rejecting the ride."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

# تأكيد وصول السائق لموقع الالتقاط (من جهة السائق)
class DriverArrivalConfirmationView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def post(self, request, ride_id):
        try:
            driver_profile = request.user.driverprofile
        except DriverProfile.DoesNotExist:
            return Response({"error": "Driver profile not found."}, status=status.HTTP_404_NOT_FOUND)
        try:
            car_request = CarRequest.objects.get(id=ride_id, assigned_driver=driver_profile)
        except CarRequest.DoesNotExist:
            return Response({"error": "Ride request not found for this driver."}, status=status.HTTP_404_NOT_FOUND)
        if car_request.status != "accepted":
            return Response({"error": "Cannot confirm arrival in the current state."}, status=status.HTTP_400_BAD_REQUEST)
        car_request.status = "arrived"
        car_request.save()
        return Response({"message": "Driver arrival confirmed."}, status=status.HTTP_200_OK)

# تأكيد وصول السائق لموقع الالتقاط (من جهة الراكب)
class PassengerArrivalConfirmationView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def post(self, request, ride_id):
        try:
            rider_profile = request.user.riderprofile
        except:
            return Response({"error": "Rider profile not found."}, status=status.HTTP_404_NOT_FOUND)
        try:
            car_request = CarRequest.objects.get(id=ride_id, user=rider_profile)
        except:
            return Response({"error": "Ride request not found for this rider."}, status=status.HTTP_404_NOT_FOUND)
        if car_request.status != "arrived":
            return Response({"error": "Driver has not yet marked arrival or already confirmed."}, status=status.HTTP_400_BAD_REQUEST)
        car_request.status = "confirmed"
        car_request.save()
        return Response({"message": "Passenger confirmed driver's arrival and the trip has started."}, status=status.HTTP_200_OK)

# تأكيد وصول السائق إلى الوجهة (من جهة السائق)
class DriverDestinationArrivalConfirmationView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def post(self, request, ride_id):
        try:
            driver_profile = request.user.driverprofile
        except DriverProfile.DoesNotExist:
            return Response({"error": "Driver profile not found."}, status=status.HTTP_404_NOT_FOUND)
        try:
            car_request = CarRequest.objects.get(id=ride_id, assigned_driver=driver_profile)
        except CarRequest.DoesNotExist:
            return Response({"error": "Ride request not found for this driver."}, status=status.HTTP_404_NOT_FOUND)
        if car_request.status != "confirmed":
            return Response({"error": "Ride is not in a state to mark destination arrival."}, status=status.HTTP_400_BAD_REQUEST)
        
        # تغيير الحالة إلى "driver_at_destination" بدلاً من "destination_arrived"
        car_request.status = "driver_at_destination"
        car_request.save()
        
        return Response({
            "message": "Driver confirmed arrival at destination. Waiting for passenger confirmation.",
            "status": "driver_at_destination"
        }, status=status.HTTP_200_OK)

# تأكيد انتهاء الرحلة وأرشفتها (من جهة الراكب)
class PassengerRideCompletionConfirmationView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def post(self, request, ride_id):
        try:
            rider_profile = request.user.riderprofile
        except:
            return Response({"error": "Rider profile not found."}, status=status.HTTP_404_NOT_FOUND)
        try:
            car_request = CarRequest.objects.get(id=ride_id, user=rider_profile)
        except:
            return Response({"error": "Ride request not found for this rider."}, status=status.HTTP_404_NOT_FOUND)
        if car_request.status != "destination_arrived":
            return Response({"error": "Ride is not in a state to complete."}, status=status.HTTP_400_BAD_REQUEST)
        car_request.status = "completed"
        car_request.save()
        # أرشفة الرحلة إلى RideHistory
        RideHistory.objects.create(
            rider=car_request.user,
            driver=car_request.assigned_driver,
            start_location_latitude=car_request.start_location_latitude,
            start_location_longitude=car_request.start_location_longitude,
            end_location_latitude=car_request.end_location_latitude,
            end_location_longitude=car_request.end_location_longitude,
            vehicle_type=car_request.vehicle_type,
            request_time=car_request.request_time,
            fare=car_request.fare,  # تخزين أجرة الرحلة في الأرشيف
        )
        return Response({"message": "Passenger confirmed ride completion and ride archived."}, status=status.HTTP_200_OK)

# تقييم السائق من قبل الراكب
class RiderRateDriverView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, ride_id):
        # التحقق من وجود ملف الراكب
        try:
            rider_profile = request.user.riderprofile
        except RiderProfile.DoesNotExist:
            return Response({"error": "Rider profile not found."}, status=status.HTTP_404_NOT_FOUND)
        
        # الحصول على طلب الرحلة المُعين للراكب
        try:
            car_request = CarRequest.objects.get(id=ride_id, user=rider_profile)
        except CarRequest.DoesNotExist:
            return Response({"error": "Ride request not found for this rider."}, status=status.HTTP_404_NOT_FOUND)
        
        # التأكد من انتهاء الرحلة
        if car_request.status not in ["destination_arrived", "completed"]:
            return Response({"error": "Ride must be completed before rating."}, status=status.HTTP_400_BAD_REQUEST)
        
        # الحصول على قيمة التقييم من بيانات الطلب
        try:
            rating = float(request.data.get("rating"))
        except (TypeError, ValueError):
            return Response({"error": "Rating value is required and must be a number."}, status=status.HTTP_400_BAD_REQUEST)
        if rating < 1 or rating > 5:
            return Response({"error": "Rating must be between 1 and 5."}, status=status.HTTP_400_BAD_REQUEST)
        
        # تحديث تقييم السائق في ملف تعريفه
        driver_profile = car_request.assigned_driver
        new_count = driver_profile.ratings_count + 1
        new_overall = (driver_profile.overall_rating * driver_profile.ratings_count + rating) / new_count
        driver_profile.ratings_count = new_count
        driver_profile.overall_rating = new_overall
        driver_profile.save()
        
        # تحديث سجل الأرشيف (RideHistory) بتقييم الراكب للسائق
        try:
            ride_history = RideHistory.objects.get(
                rider=car_request.user,
                driver=driver_profile,
                request_time=car_request.request_time  # تأكد من كون هذا المفتاح فريد للسجل
            )
            ride_history.rider_rating = rating
            ride_history.save()
        except RideHistory.DoesNotExist:
            # يمكنك تسجيل رسالة خطأ أو تجاهل التحديث إذا لم يوجد سجل
            pass

        return Response({"message": "Driver rated successfully.", "new_overall_rating": new_overall}, status=status.HTTP_200_OK)

# تقييم الراكب من قبل السائق
class DriverRateRiderView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, ride_id):
        # التأكد من وجود ملف السائق
        try:
            driver_profile = request.user.driverprofile
        except DriverProfile.DoesNotExist:
            return Response({"error": "Driver profile not found."}, status=status.HTTP_404_NOT_FOUND)
        
        # الحصول على طلب الرحلة المخصص للسائق
        try:
            car_request = CarRequest.objects.get(id=ride_id, assigned_driver=driver_profile)
        except CarRequest.DoesNotExist:
            return Response({"error": "Ride request not found for this driver."}, status=status.HTTP_404_NOT_FOUND)
        
        # التأكد من انتهاء الرحلة
        if car_request.status not in ["destination_arrived", "completed"]:
            return Response({"error": "Ride must be completed before rating."}, status=status.HTTP_400_BAD_REQUEST)
        
        # قراءة قيمة التقييم المُرسلة
        try:
            rating = float(request.data.get("rating"))
        except (TypeError, ValueError):
            return Response({"error": "Rating value is required and must be a number."}, status=status.HTTP_400_BAD_REQUEST)
        if rating < 1 or rating > 5:
            return Response({"error": "Rating must be between 1 and 5."}, status=status.HTTP_400_BAD_REQUEST)
        
        # تحديث تقييم الراكب في ملف تعريفه
        rider_profile = car_request.user
        new_count = rider_profile.ratings_count + 1
        new_overall = (rider_profile.overall_rating * rider_profile.ratings_count + rating) / new_count
        rider_profile.ratings_count = new_count
        rider_profile.overall_rating = new_overall
        rider_profile.save()
        
        # تحديث سجل الأرشيف (RideHistory) بتقييم السائق للراكب
        try:
            ride_history = RideHistory.objects.get(
                rider=rider_profile,
                driver=driver_profile,
                request_time=car_request.request_time   # تأكد من استخدام مفتاح مميز للسجل
            )
            ride_history.driver_rating = rating
            ride_history.save()
        except RideHistory.DoesNotExist:
            # يمكنك تسجيل رسالة خطأ أو تجاهل التحديث إذا لم يوجد سجل
            pass
        
        return Response({"message": "Rider rated successfully.", "new_overall_rating": new_overall}, status=status.HTTP_200_OK)

        # استرجاع أرشيف الرحلات للراكب
class RiderRideHistoryView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def get(self, request):
        try:
            rider_profile = request.user.riderprofile
        except:
            return Response({"error": "Rider profile not found."}, status=status.HTTP_404_NOT_FOUND)
        history = RideHistory.objects.filter(rider=rider_profile).order_by('-completed_time')
        serializer = RideHistorySerializer(history, many=True, context={'request': request})
        return Response(serializer.data, status=status.HTTP_200_OK)

# استرجاع أرشيف الرحلات للسائق
class DriverRideHistoryView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def get(self, request):
        try:
            driver_profile = request.user.driverprofile
        except:
            return Response({"error": "Driver profile not found."}, status=status.HTTP_404_NOT_FOUND)
        history = RideHistory.objects.filter(driver=driver_profile).order_by('-completed_time')
        serializer = RideHistorySerializer(history, many=True, context={'request': request})
        return Response(serializer.data, status=status.HTTP_200_OK)

# إعادة تعيين الطلبات المعلقة (للمشرفين أو للاختبار)
class ReassignPendingRidesView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    
    def post(self, request):
        try:
            # التحقق من أن المستخدم هو مشرف أو سائق
            if hasattr(request.user, 'driverprofile'):
                reassign_pending_rides()
                return Response({
                    "message": "تم إعادة تعيين الطلبات المعلقة بنجاح",
                    "status": "success"
                }, status=status.HTTP_200_OK)
            else:
                return Response({
                    "error": "غير مصرح لك بإجراء هذه العملية"
                }, status=status.HTTP_403_FORBIDDEN)
        except Exception as e:
            print(f"خطأ في إعادة تعيين الطلبات المعلقة: {str(e)}")
            return Response({
                "error": "حدث خطأ أثناء إعادة تعيين الطلبات المعلقة"
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

# جلب تفاصيل رحلة محددة للسائق
class DriverRideDetailsView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def get(self, request, ride_id):
        try:
            driver_profile = request.user.driverprofile
        except DriverProfile.DoesNotExist:
            return Response({"error": "Driver profile not found."}, status=status.HTTP_404_NOT_FOUND)
        
        # البحث أولاً في CarRequest (الرحلات النشطة)
        car_request = None
        ride_history = None
        
        try:
            car_request = CarRequest.objects.get(id=ride_id, assigned_driver=driver_profile)
        except CarRequest.DoesNotExist:
            # البحث في RideHistory (الرحلات المكتملة)
            try:
                ride_history = RideHistory.objects.get(id=ride_id, driver=driver_profile)
            except RideHistory.DoesNotExist:
                return Response({"error": "Ride request not found."}, status=status.HTTP_404_NOT_FOUND)
        
        # تحديد البيانات بناءً على نوع الرحلة
        if car_request:
            # رحلة نشطة
            data = {
                "id": car_request.id,
                "status": car_request.status,
                "start_location_latitude": car_request.start_location_latitude,
                "start_location_longitude": car_request.start_location_longitude,
                "end_location_latitude": car_request.end_location_latitude,
                "end_location_longitude": car_request.end_location_longitude,
                "vehicle_type": car_request.vehicle_type,
                "request_time": car_request.request_time,
                "fare": car_request.fare,
                "rider": {
                    "username": car_request.user.user.username,
                    "phone": car_request.user.phone,
                    "profile_picture": request.build_absolute_uri(car_request.user.profile_picture.url) if car_request.user.profile_picture else None,
                } if car_request.user else None
            }
        else:
            # رحلة مكتملة
            data = {
                "id": ride_history.id,
                "status": "completed",  # الرحلات المكتملة لها حالة completed
                "start_location_latitude": ride_history.start_location_latitude,
                "start_location_longitude": ride_history.start_location_longitude,
                "end_location_latitude": ride_history.end_location_latitude,
                "end_location_longitude": ride_history.end_location_longitude,
                "vehicle_type": ride_history.vehicle_type,
                "request_time": ride_history.request_time,
                "fare": ride_history.fare,
                "rider": {
                    "username": ride_history.rider.user.username,
                    "phone": ride_history.rider.phone,
                    "profile_picture": request.build_absolute_uri(ride_history.rider.profile_picture.url) if ride_history.rider.profile_picture else None,
                } if ride_history.rider else None
            }
        
        return Response(data, status=status.HTTP_200_OK)

# إضافة endpoint جديد للتشخيص
class SystemDiagnosticsView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    
    def get(self, request):
        """تشخيص حالة النظام"""
        
        diagnostics = {
            "timestamp": timezone.now().isoformat(),
            "active_drivers": 0,
            "pending_rides": 0,
            "unassigned_rides": 0,
            "driver_details": [],
            "ride_details": []
        }
        
        try:
            # فحص السائقين النشطين
            active_drivers = ActiveDriver.objects.all()
            diagnostics["active_drivers"] = active_drivers.count()
            
            for driver in active_drivers:
                driver_info = {
                    "username": driver.driver.user.username,
                    "rating": driver.driver.overall_rating,
                    "location": f"{driver.latitude}, {driver.longitude}",
                    "last_update": driver.last_update.isoformat()
                }
                diagnostics["driver_details"].append(driver_info)
            
            # فحص الطلبات المعلقة
            pending_rides = CarRequest.objects.filter(status="pending")
            diagnostics["pending_rides"] = pending_rides.count()
            
            # فحص الطلبات غير المعينة
            unassigned_rides = CarRequest.objects.filter(status="pending", assigned_driver=None)
            diagnostics["unassigned_rides"] = unassigned_rides.count()
            
            for ride in pending_rides:
                ride_info = {
                    "id": ride.id,
                    "assigned_driver": ride.assigned_driver.user.username if ride.assigned_driver else None,
                    "min_rating": ride.min_driver_rating,
                    "attempted_drivers_count": ride.attempted_drivers.count(),
                    "request_time": ride.request_time.isoformat()
                }
                diagnostics["ride_details"].append(ride_info)
            
            return Response(diagnostics, status=status.HTTP_200_OK)
            
        except Exception as e:
            print(f"خطأ في التشخيص: {str(e)}")
            return Response({
                "error": "خطأ في التشخيص",
                "details": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

# دالة تشخيص محسنة للطلبات المعلقة
def diagnose_pending_rides():
    """تشخيص مفصل للطلبات المعلقة"""
    
    pending_rides = CarRequest.objects.filter(status="pending")
    active_drivers = ActiveDriver.objects.all()
    
    return {
        "pending_rides": pending_rides.count(),
        "active_drivers": active_drivers.count(),
        "unassigned_rides": pending_rides.filter(assigned_driver=None).count()
    }


# إضافة views جديدة للوظائف المطلوبة

class PassengerConfirmInCarView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    
    def post(self, request, ride_id):
        try:
            car_request = CarRequest.objects.get(id=ride_id)
            
            # التحقق من أن المستخدم هو الراكب
            if not hasattr(request.user, 'riderprofile'):
                return Response({'error': 'يجب أن تكون راكباً لتأكيد دخول السيارة'}, status=status.HTTP_403_FORBIDDEN)
            
            if car_request.user != request.user.riderprofile:
                return Response({'error': 'لا يمكنك تأكيد رحلة لشخص آخر'}, status=status.HTTP_403_FORBIDDEN)
            
            # التحقق من أن الحالة صحيحة - السماح من حالة accepted أيضاً
            if car_request.status not in ['accepted', 'arrived']:
                return Response({'error': 'لا يمكن تأكيد دخول السيارة في هذه المرحلة'}, status=status.HTTP_400_BAD_REQUEST)
            
            # تحديث الحالة إلى confirmed (الراكب في السيارة)
            car_request.status = 'confirmed'
            car_request.save()
            
            # رسالة واضحة للراكب والسائق
            success_message = "الراكب في السيارة، يرجى من السائق القيادة بأمان، وعلى الراكب وضع أحزمة الأمان"
            
            return Response({
                'message': 'تم تأكيد دخول الراكب للسيارة بنجاح',
                'notification_message': success_message,
                'status': 'confirmed'
            }, status=status.HTTP_200_OK)
            
        except CarRequest.DoesNotExist:
            return Response({'error': 'الرحلة غير موجودة'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': f'حدث خطأ: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class PassengerConfirmDestinationView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    
    def post(self, request, ride_id):
        try:
            car_request = CarRequest.objects.get(id=ride_id)
            
            # التحقق من أن المستخدم هو الراكب
            if not hasattr(request.user, 'riderprofile'):
                return Response({'error': 'يجب أن تكون راكباً لتأكيد الوصول للوجهة'}, status=status.HTTP_403_FORBIDDEN)
            
            if car_request.user != request.user.riderprofile:
                return Response({'error': 'لا يمكنك تأكيد رحلة لشخص آخر'}, status=status.HTTP_403_FORBIDDEN)
            
            # التحقق من أن الحالة صحيحة - السماح من حالة driver_at_destination أيضاً
            if car_request.status not in ['confirmed', 'driver_at_destination']:
                return Response({'error': 'لا يمكن تأكيد الوصول للوجهة في هذه المرحلة'}, status=status.HTTP_400_BAD_REQUEST)
            
            # تحديث الحالة إلى destination_arrived
            car_request.status = 'destination_arrived'
            car_request.save()
            
            # أرشفة الرحلة في RideHistory
            RideHistory.objects.create(
                rider=car_request.user,
                driver=car_request.assigned_driver,
                start_location_latitude=car_request.start_location_latitude,
                start_location_longitude=car_request.start_location_longitude,
                end_location_latitude=car_request.end_location_latitude,
                end_location_longitude=car_request.end_location_longitude,
                vehicle_type=car_request.vehicle_type,
                request_time=car_request.request_time,
                fare=car_request.fare,
            )
            
            return Response({
                'message': 'تم تأكيد الوصول للوجهة بنجاح والرحلة محفوظة في الأرشيف',
                'status': 'destination_arrived',
                'show_rating_modal': True
            }, status=status.HTTP_200_OK)
            
        except CarRequest.DoesNotExist:
            return Response({'error': 'الرحلة غير موجودة'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': f'حدث خطأ: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)