# accounts/serializers.py
from rest_framework import serializers
from django.contrib.auth.validators import UnicodeUsernameValidator
from .models import CustomUser, DriverProfile, RiderProfile, SavedLocation, PasswordResetToken
from datetime import date

class UserSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True)
    
    class Meta:
        model = CustomUser
        fields = ('username', 'email', 'password')
    
    def create(self, validated_data):
        user = CustomUser(
            username=validated_data['username'],
            email=validated_data['email']
        )
        user.set_password(validated_data['password'])
        user.save()
        return user

class DriverProfileDataSerializer(serializers.ModelSerializer):
    class Meta:
        model = DriverProfile
        fields = [
            'date_of_birth',
            'gender',
            'vehicle_info',
            'phone',
            'vehicle_number',
            'drivers_license',
            'profile_picture'
        ]

class CreateDriverSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True)
    confirm_password = serializers.CharField(write_only=True)
    date_of_birth = serializers.DateField()
    gender = serializers.ChoiceField(choices=[('ذكر', 'ذكر'), ('أنثى', 'أنثى')])
    vehicle_info = serializers.CharField(max_length=255)
    phone = serializers.CharField(max_length=15)
    vehicle_number = serializers.CharField(max_length=20, required=False, allow_blank=True)
    drivers_license = serializers.FileField(required=False)
    profile_picture = serializers.FileField(required=False)

    class Meta:
        model = CustomUser
        fields = ['username', 'email', 'password', 'confirm_password', 'date_of_birth', 'gender', 'vehicle_info', 'phone', 'vehicle_number', 'drivers_license', 'profile_picture']

    def validate(self, data):
        if data['password'] != data['confirm_password']:
            raise serializers.ValidationError("كلمات المرور غير متطابقة")
        
        # التحقق من العمر
        date_of_birth = data.get('date_of_birth')
        if date_of_birth:
            today = date.today()
            age = today.year - date_of_birth.year - ((today.month, today.day) < (date_of_birth.month, date_of_birth.day))
            
            if age < 18:
                raise serializers.ValidationError("يجب أن يكون عمر السائق 18 سنة أو أكثر")
            elif age > 80:
                raise serializers.ValidationError("يجب أن يكون عمر السائق أقل من 80 سنة")
        
        return data

    def create(self, validated_data):
        # إزالة confirm_password من البيانات
        validated_data.pop('confirm_password')
        
        # إنشاء المستخدم
        user = CustomUser.objects.create_user(
            username=validated_data['username'],
            email=validated_data['email'],
            password=validated_data['password']
        )
        
        # إنشاء ملف تعريف السائق
        DriverProfile.objects.create(
            user=user,
            date_of_birth=validated_data['date_of_birth'],
            gender=validated_data['gender'],
            vehicle_info=validated_data['vehicle_info'],
            phone=validated_data['phone'],
            vehicle_number=validated_data.get('vehicle_number', ''),
            drivers_license=validated_data.get('drivers_license'),
            profile_picture=validated_data.get('profile_picture')
        )
        
        return user

class RiderProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = RiderProfile
        fields = ['phone','overall_rating','ratings_count']

class RiderProfileDataSerializer(serializers.ModelSerializer):
    class Meta:
        model = RiderProfile
        fields = ['phone', 'state', 'gender']

class CreateRiderSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True)
    confirm_password = serializers.CharField(write_only=True)
    phone = serializers.CharField(max_length=15)
    state = serializers.CharField(max_length=50, default='سليم')
    gender = serializers.ChoiceField(choices=[('ذكر', 'ذكر'), ('أنثى', 'أنثى')], default='ذكر')

    class Meta:
        model = CustomUser
        fields = ['username', 'email', 'password', 'confirm_password', 'phone', 'state', 'gender']

    def validate(self, data):
        if data['password'] != data['confirm_password']:
            raise serializers.ValidationError("كلمات المرور غير متطابقة")
        return data

    def create(self, validated_data):
        # إزالة confirm_password من البيانات
        validated_data.pop('confirm_password')
        
        # إنشاء المستخدم
        user = CustomUser.objects.create_user(
            username=validated_data['username'],
            email=validated_data['email'],
            password=validated_data['password']
        )
        
        # إنشاء ملف تعريف الراكب
        RiderProfile.objects.create(
            user=user,
            phone=validated_data['phone'],
            state=validated_data['state'],
            gender=validated_data.get('gender', 'ذكر')
        )
        
        return user

    

class SavedLocationSerializer(serializers.ModelSerializer):
    class Meta:
        model = SavedLocation
        # سنعرض جميع الحقول؛ لكن سيكون حقل "rider" من النوع للقراءة فقط
        fields = ['id', 'name', 'latitude', 'longitude', 'created_at']
        read_only_fields = ['id', 'created_at']

class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()
    
    def validate_email(self, value):
        if not CustomUser.objects.filter(email=value).exists():
            raise serializers.ValidationError("البريد الإلكتروني غير مسجل في النظام")
        return value

class PasswordResetConfirmSerializer(serializers.Serializer):
    token = serializers.CharField()
    new_password = serializers.CharField(min_length=8, write_only=True)
    confirm_password = serializers.CharField(write_only=True)
    
    def validate(self, data):
        if data['new_password'] != data['confirm_password']:
            raise serializers.ValidationError("كلمات المرور غير متطابقة")
        return data
    
    def validate_token(self, value):
        try:
            reset_token = PasswordResetToken.objects.get(token=value, is_used=False)
            if reset_token.is_expired():
                raise serializers.ValidationError("رابط إعادة تعيين كلمة المرور منتهي الصلاحية")
        except PasswordResetToken.DoesNotExist:
            raise serializers.ValidationError("رابط إعادة تعيين كلمة المرور غير صحيح")
        return value