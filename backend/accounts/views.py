# accounts/views.py
from rest_framework import generics, permissions, status
from rest_framework.views import APIView
from rest_framework.response import Response
from django.contrib.auth import logout, authenticate
from rest_framework.authtoken.models import Token  # يمكن إزالته إذا لم تحتاجه
from rest_framework_simplejwt.tokens import RefreshToken
from .models import *
from .serializers import *
from rides.models import ActiveDriver, CarRequest
import uuid
from django.core.mail import send_mail
from django.conf import settings

# إنشاء حساب سائق
class CreateDriverView(generics.CreateAPIView):
    queryset = CustomUser.objects.all()
    serializer_class = CreateDriverSerializer
    
    def create(self, request, *args, **kwargs):
        print("طلب إنشاء حساب سائق جديد")
        print(f"البيانات المستلمة: {request.data}")
        
        try:
            serializer = self.get_serializer(data=request.data)
            if not serializer.is_valid():
                print(f"أخطاء في الـ validation: {serializer.errors}")
                return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
            
            user = serializer.save()
            print(f"تم إنشاء المستخدم: {user.username}")
            print(f"تم إنشاء DriverProfile: {hasattr(user, 'driverprofile')}")
            
            # إنشاء token للمستخدم الجديد
            refresh = RefreshToken.for_user(user)
            
            response_data = {
                'access': str(refresh.access_token),
                'refresh': str(refresh),
                'user': {
                    'id': user.id,
                    'username': user.username,
                    'email': user.email
                }
            }
            
            print(f"إرسال الاستجابة: {response_data}")
            return Response(response_data, status=status.HTTP_201_CREATED)
        except Exception as e:
            print(f"خطأ في إنشاء حساب السائق: {str(e)}")
            return Response({"error": f"خطأ في إنشاء الحساب: {str(e)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

# إنشاء حساب راكب
class CreateRiderView(generics.CreateAPIView):
    queryset = CustomUser.objects.all()
    serializer_class = CreateRiderSerializer
    
    def create(self, request, *args, **kwargs):
        print("طلب إنشاء حساب راكب جديد")
        print(f"البيانات المستلمة: {request.data}")
        
        serializer = self.get_serializer(data=request.data)
        if not serializer.is_valid():
            print(f"أخطاء في الـ validation: {serializer.errors}")
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        user = serializer.save()
        print(f"تم إنشاء المستخدم: {user.username}")
        print(f"تم إنشاء RiderProfile: {hasattr(user, 'riderprofile')}")
        
        # إنشاء token للمستخدم الجديد
        refresh = RefreshToken.for_user(user)
        
        response_data = {
            'access': str(refresh.access_token),
            'refresh': str(refresh),
            'user': {
                'id': user.id,
                'username': user.username,
                'email': user.email
            }
        }
        
        print(f"إرسال الاستجابة: {response_data}")
        return Response(response_data, status=status.HTTP_201_CREATED)

# تسجيل الدخول المخصص
class LoginView(APIView):
    def post(self, request):
        username = request.data.get('username')
        password = request.data.get('password')
        
        print(f"طلب تسجيل دخول للمستخدم: {username}")
        
        if not username or not password:
            print("بيانات تسجيل الدخول غير مكتملة")
            return Response({
                'error': 'يرجى إدخال اسم المستخدم وكلمة المرور'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        user = authenticate(username=username, password=password)
        
        if user is None:
            print(f"فشل في المصادقة للمستخدم: {username}")
            return Response({
                'error': 'اسم المستخدم أو كلمة المرور غير صحيحة'
            }, status=status.HTTP_401_UNAUTHORIZED)
        
        print(f"تم تسجيل الدخول بنجاح للمستخدم: {user.username}")
        print(f"هل لديه DriverProfile: {hasattr(user, 'driverprofile')}")
        
        refresh = RefreshToken.for_user(user)
        
        response_data = {
            'access': str(refresh.access_token),
            'refresh': str(refresh),
            'user': {
                'id': user.id,
                'username': user.username,
                'email': user.email
            }
        }
        
        print(f"إرسال استجابة تسجيل الدخول: {response_data}")
        return Response(response_data, status=status.HTTP_200_OK)

# تسجيل الخروج
class LogoutAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def post(self, request):
        try:
            # حذف جميع البيانات المتعلقة بالمستخدم
            user = request.user
            print(f"بدء حذف حساب المستخدم: {user.username}")
            
            # حذف السائق النشط إذا كان موجود
            try:
                if hasattr(user, 'driverprofile'):
                    driver_profile = user.driverprofile
                    print(f"حذف السائق النشط للمستخدم: {user.username}")
                    ActiveDriver.objects.filter(driver=driver_profile).delete()
            except Exception as e:
                print(f"خطأ في حذف السائق النشط: {e}")
            
            # حذف طلبات الرحلات المعلقة للمستخدم
            try:
                if hasattr(user, 'riderprofile'):
                    rider_profile = user.riderprofile
                    print(f"حذف طلبات الرحلات المعلقة للمستخدم: {user.username}")
                    CarRequest.objects.filter(user=rider_profile, status__in=['pending', 'accepted']).delete()
            except Exception as e:
                print(f"خطأ في حذف طلبات الرحلات: {e}")
            
            # حذف المواقع المحفوظة للراكب
            try:
                if hasattr(user, 'riderprofile'):
                    rider_profile = user.riderprofile
                    print(f"حذف المواقع المحفوظة للمستخدم: {user.username}")
                    from .models import SavedLocation
                    SavedLocation.objects.filter(rider=rider_profile).delete()
            except Exception as e:
                print(f"خطأ في حذف المواقع المحفوظة: {e}")
            
            # حذف ملفات التعريف
            try:
                if hasattr(user, 'driverprofile'):
                    print(f"حذف ملف تعريف السائق للمستخدم: {user.username}")
                    user.driverprofile.delete()
            except Exception as e:
                print(f"خطأ في حذف ملف تعريف السائق: {e}")
            
            try:
                if hasattr(user, 'riderprofile'):
                    print(f"حذف ملف تعريف الراكب للمستخدم: {user.username}")
                    user.riderprofile.delete()
            except Exception as e:
                print(f"خطأ في حذف ملف تعريف الراكب: {e}")
            
            # حذف المستخدم نفسه
            print(f"حذف المستخدم: {user.username}")
            user.delete()
            
            logout(request)
            print(f"تم حذف حساب المستخدم بنجاح: {user.username}")
            return Response({"message": "تم حذف الحساب بنجاح. يجب إنشاء حساب جديد للدخول مرة أخرى."}, status=status.HTTP_200_OK)
            
        except Exception as e:
            print(f"خطأ في حذف الحساب: {str(e)}")
            return Response({"error": f"خطأ في حذف الحساب: {str(e)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

# طلب إعادة تعيين كلمة المرور
class PasswordResetRequestView(APIView):
    def post(self, request):
        print("طلب إعادة تعيين كلمة المرور")
        print(f"البيانات المستلمة: {request.data}")
        
        try:
            serializer = PasswordResetRequestSerializer(data=request.data)
            if serializer.is_valid():
                email = serializer.validated_data['email']
                print(f"البريد الإلكتروني صحيح: {email}")
                
                try:
                    # البحث عن المستخدمين بنفس البريد الإلكتروني
                    users = CustomUser.objects.filter(email=email)
                    user_count = users.count()
                    
                    if user_count == 0:
                        print(f"البريد الإلكتروني غير مسجل: {email}")
                        return Response({"error": "البريد الإلكتروني غير مسجل"}, status=status.HTTP_404_NOT_FOUND)
                    elif user_count > 1:
                        print(f"يوجد أكثر من مستخدم بنفس البريد الإلكتروني: {email}")
                        # حذف المستخدمين المكررين والاحتفاظ بالأحدث فقط
                        latest_user = users.order_by('-date_joined').first()
                        users.exclude(id=latest_user.id).delete()
                        print(f"تم حذف المستخدمين المكررين والاحتفاظ بالمستخدم: {latest_user.username}")
                        user = latest_user
                    else:
                        user = users.first()
                    
                    print(f"تم العثور على المستخدم: {user.username}")
                    
                    # إنشاء رمز تحقق من 6 أرقام
                    verification_code = str(uuid.uuid4().hex[:6].upper())
                    print(f"تم إنشاء رمز التحقق: {verification_code}")
                    
                    # إنشاء PasswordResetToken
                    reset_token = PasswordResetToken.objects.create(user=user, token=verification_code)
                    print(f"تم إنشاء PasswordResetToken: {reset_token.id}")
                    
                    # إرسال رمز التحقق عبر البريد الإلكتروني
                    try:
                        from django.core.mail import send_mail
                        from django.template.loader import render_to_string
                        from django.utils.html import strip_tags
                        
                        # إنشاء محتوى البريد الإلكتروني
                        html_message = render_to_string('accounts/password_reset_email.html', {
                            'user': user,
                            'verification_code': verification_code
                        })
                        
                        # إرسال البريد الإلكتروني
                        send_mail(
                            subject='إعادة تعيين كلمة المرور - MyRide',
                            message=f'رمز التحقق الخاص بك هو: {verification_code}',
                            from_email=None,  # سيتم استخدام DEFAULT_FROM_EMAIL
                            recipient_list=[user.email],
                            html_message=html_message,
                            fail_silently=False,
                        )
                        
                        print(f"تم إرسال رمز التحقق إلى: {user.email}")
                        
                        return Response({
                            "message": "تم إرسال رمز التحقق إلى بريدك الإلكتروني",
                            "user_id": user.id
                        }, status=status.HTTP_200_OK)
                        
                    except Exception as email_error:
                        print(f"خطأ في إرسال البريد الإلكتروني: {str(email_error)}")
                        # في حالة فشل إرسال البريد، نرسل رسالة خطأ واضحة
                        return Response({
                            "error": "فشل في إرسال رمز التحقق إلى بريدك الإلكتروني. يرجى المحاولة مرة أخرى أو التواصل مع الدعم الفني.",
                            "user_id": user.id
                        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
                    
                except Exception as e:
                    print(f"خطأ في إنشاء PasswordResetToken: {str(e)}")
                    return Response({"error": f"خطأ في إنشاء رمز التحقق: {str(e)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
            else:
                print(f"أخطاء في الـ validation: {serializer.errors}")
                return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            print(f"خطأ عام في PasswordResetRequestView: {str(e)}")
            return Response({"error": f"خطأ في معالجة الطلب: {str(e)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

# تأكيد إعادة تعيين كلمة المرور
class PasswordResetConfirmView(APIView):
    def post(self, request):
        try:
            verification_code = request.data.get('verification_code')
            user_id = request.data.get('user_id')
            new_password = request.data.get('new_password')
            
            if not verification_code or not user_id or not new_password:
                return Response({"error": "يرجى إدخال جميع البيانات المطلوبة"}, status=status.HTTP_400_BAD_REQUEST)
            
            try:
                reset_token = PasswordResetToken.objects.get(
                    token=verification_code, 
                    user_id=user_id,
                    is_used=False
                )
                
                if reset_token.is_expired():
                    return Response({"error": "رمز التحقق منتهي الصلاحية"}, status=status.HTTP_400_BAD_REQUEST)
                
                # تحديث كلمة المرور
                user = reset_token.user
                user.set_password(new_password)
                user.save()
                
                # تحديد التوكن كمستخدم
                reset_token.is_used = True
                reset_token.save()
                
                return Response({"message": "تم تغيير كلمة المرور بنجاح"}, status=status.HTTP_200_OK)
                
            except PasswordResetToken.DoesNotExist:
                return Response({"error": "رمز التحقق غير صحيح"}, status=status.HTTP_400_BAD_REQUEST)
                
        except Exception as e:
            return Response({"error": f"خطأ في إعادة تعيين كلمة المرور: {str(e)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

# التحقق من صحة رمز التحقق
class PasswordResetTokenValidationView(APIView):
    def post(self, request):
        try:
            verification_code = request.data.get('verification_code')
            user_id = request.data.get('user_id')
            
            if not verification_code or not user_id:
                return Response({"error": "يرجى إدخال رمز التحقق ومعرف المستخدم"}, status=status.HTTP_400_BAD_REQUEST)
            
            try:
                reset_token = PasswordResetToken.objects.get(
                    token=verification_code, 
                    user_id=user_id,
                    is_used=False
                )
                
                if reset_token.is_expired():
                    return Response({"valid": False, "error": "رمز التحقق منتهي الصلاحية"}, status=status.HTTP_400_BAD_REQUEST)
                
                return Response({
                    "valid": True, 
                    "email": reset_token.user.email,
                    "message": "رمز التحقق صحيح"
                }, status=status.HTTP_200_OK)
                
            except PasswordResetToken.DoesNotExist:
                return Response({"valid": False, "error": "رمز التحقق غير صحيح"}, status=status.HTTP_400_BAD_REQUEST)
                
        except Exception as e:
            return Response({"error": f"خطأ في التحقق من الرمز: {str(e)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

# استرجاع ملف تعريف السائق
class DriverProfileView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        print(f"طلب بيانات السائق من المستخدم: {request.user.username}")
        print(f"المستخدم موجود: {request.user.is_authenticated}")
        
        try:
            driver_profile = request.user.driverprofile
            print(f"تم العثور على ملف تعريف السائق: {driver_profile}")
        except DriverProfile.DoesNotExist:
            print(f"لم يتم العثور على ملف تعريف السائق للمستخدم: {request.user.username}")
            
            # محاولة إنشاء DriverProfile للمستخدم إذا لم يكن موجوداً
            try:
                print("محاولة إنشاء DriverProfile للمستخدم...")
                driver_profile = DriverProfile.objects.create(
                    user=request.user,
                    phone="غير محدد",
                    date_of_birth="2000-01-01",
                    gender="ذكر",
                    vehicle_info="غير محدد",
                    vehicle_number="غير محدد"
                )
                print(f"تم إنشاء DriverProfile جديد: {driver_profile}")
            except Exception as e:
                print(f"خطأ في إنشاء DriverProfile: {e}")
                return Response({
                    "error": "Driver profile not found.",
                    "message": "لم يتم العثور على ملف تعريف السائق. يرجى التأكد من أنك سجلت كسائق.",
                    "user_id": request.user.id,
                    "username": request.user.username
                }, status=status.HTTP_404_NOT_FOUND)

        data = {
            "username": request.user.username,
            "email": request.user.email,
            "phone": driver_profile.phone,
            "date_of_birth": driver_profile.date_of_birth,
            "gender": driver_profile.gender,
            "vehicle_info": driver_profile.vehicle_info,
            "vehicle_number": driver_profile.vehicle_number,
            "overall_rating": driver_profile.overall_rating,
            "ratings_count": driver_profile.ratings_count
        }
        
        print(f"إرسال بيانات السائق: {data}")
        return Response(data, status=200)


# استرجاع ملف تعريف الراكب
class RiderProfileView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        try:
            rider_profile = request.user.riderprofile
        except RiderProfile.DoesNotExist:
            return Response({"error": "Rider profile not found."}, status=status.HTTP_404_NOT_FOUND)

        data = {
            "username": request.user.username,
            "email": request.user.email,
            "phone": rider_profile.phone,
            "overall_rating": rider_profile.overall_rating,
            "ratings_count": rider_profile.ratings_count
        }
        return Response(data, status=200)


# API لإنشاء موقع جديد للراكب
class CreateSavedLocationView(generics.CreateAPIView):
    serializer_class = SavedLocationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def perform_create(self, serializer):
        # نحصل على ملف تعريف الراكب من المستخدم الحالي
        try:
            rider_profile = self.request.user.riderprofile
            serializer.save(rider=rider_profile)
        except:
            # إذا لم يكن المستخدم راكب، لا نحفظ الموقع
            raise serializers.ValidationError("فقط الركاب يمكنهم إضافة مواقع محفوظة")

# API لاسترجاع كل المواقع المخزنة للراكب
class ListSavedLocationsView(generics.ListAPIView):
    serializer_class = SavedLocationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        try:
            rider_profile = self.request.user.riderprofile
            return SavedLocation.objects.filter(rider=rider_profile).order_by('-created_at')
        except:
            # إذا لم يكن المستخدم راكب، نرجع قائمة فارغة
            return SavedLocation.objects.none()

# API لحذف موقع محفوظ
class DeleteSavedLocationView(generics.DestroyAPIView):
    serializer_class = SavedLocationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        try:
            rider_profile = self.request.user.riderprofile
            return SavedLocation.objects.filter(rider=rider_profile)
        except:
            # إذا لم يكن المستخدم راكب، نرجع قائمة فارغة
            return SavedLocation.objects.none()