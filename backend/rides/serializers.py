# rides/serializers.py
from rest_framework import serializers
from .models import *

# class ActiveDriverSerializer(serializers.ModelSerializer):
#     class Meta:
#         model = ActiveDriver
#         fields = '__all__'
#         read_only_fields = ['driver']



class ActiveDriverSerializer(serializers.ModelSerializer):
    username = serializers.SerializerMethodField()
    
    class Meta:
        model = ActiveDriver
        fields = ['longitude','latitude','username']
    
    def get_username(self, obj):
        # نفترض أن نموذج ActiveDriver مرتبط بنموذج DriverProfile عبر الحقل driver،
        # ونموذج DriverProfile يحتوي على علاقة مع نموذج User، حيث يوجد حقل username.
        return obj.driver.user.username



# class CarRequestSerializer(serializers.ModelSerializer):
#     # إضافة حقل يُظهر تقييم الراكب في الطلب ليستفيد منه السائق
#     rider_rating = serializers.SerializerMethodField()

#     class Meta:
#         model = CarRequest
#         fields = '__all__'  # يشمل الحقول الأصلية وحقل rider_rating

#     def get_rider_rating(self, obj):
#         if obj.user:
#             return obj.user.overall_rating
#         return None



class CarRequestSerializer(serializers.ModelSerializer):
    rider_rating = serializers.SerializerMethodField()
    rider_phone = serializers.SerializerMethodField()

    class Meta:
        model = CarRequest
        fields = [
            'id',
            "rider_rating",
            "start_location_latitude",
            "start_location_longitude",
            "end_location_latitude",
            "end_location_longitude",
            "request_time",
            "status",
            "fare",
            "rider_phone"
        ]

    def get_rider_rating(self, obj):
        # إذا كان يوجد تقييم للراكب، يُعاد تقييمي العام، وإلا يعود 0.0
        rating = obj.user.overall_rating if obj.user and obj.user.overall_rating is not None else 0.0
        print(f"تقييم الراكب للطلب {obj.id}: {rating}")
        return rating

    def get_rider_phone(self, obj):
        # التأكد من وجود رقم الهاتف في ملف الراكب
        phone = obj.user.phone if obj.user and hasattr(obj.user, "phone") else ""
        print(f"رقم هاتف الراكب للطلب {obj.id}: {phone}")
        return phone


# class RideHistorySerializer(serializers.ModelSerializer):
#     class Meta:
#         model = RideHistory
#         fields = '__all__'
        
        
#      
# Serializer يُظهر اسم السائق ورقم هاتفه وصورته بدون معرفات
class DriverInfoSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source='user.username', read_only=True)
    profile_picture = serializers.SerializerMethodField()
    
    class Meta:
        model = DriverProfile
        fields = ('name', 'phone', 'profile_picture')
    
    def get_profile_picture(self, obj):
        if obj.profile_picture:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.profile_picture.url)
            return obj.profile_picture.url
        return None

# Serializer لأرشيف الرحلات يعيد الحقول المطلوبة
class RideHistorySerializer(serializers.ModelSerializer):
    driver = DriverInfoSerializer(read_only=True)

    class Meta:
        model = RideHistory
        fields = (
            'id',
            'driver',
            'start_location_latitude',
            'start_location_longitude',
            'end_location_latitude',
            'end_location_longitude',
            'request_time',      # وقت بدء الطلب
            'completed_time',    # وقت اكتمال الرحلة
            'vehicle_type',      # نوع المركبة
            'fare',              # أجرة الرحلة
            'rider_rating',      # تقييم الراكب للسائق
            'driver_rating'      # تقييم السائق للراكب
        )
    
    def to_representation(self, instance):
        representation = super().to_representation(instance)
        # تمرير السياق للسيريلايزر الفرعي
        if instance.driver:
            driver_serializer = DriverInfoSerializer(instance.driver, context=self.context)
            representation['driver'] = driver_serializer.data
        return representation
