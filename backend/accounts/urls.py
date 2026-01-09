# accounts/urls.py
from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from .views import *

urlpatterns = [
    path('drivers/', CreateDriverView.as_view(), name='create-driver'),
    path('riders/', CreateRiderView.as_view(), name='create-rider'),
    path('auth/login/', LoginView.as_view(), name='login'),
    path('auth/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('auth/logout/', LogoutAPIView.as_view(), name='logout'),
    path('auth/password-reset/', PasswordResetRequestView.as_view(), name='password-reset-request'),
    path('auth/password-reset/confirm/', PasswordResetConfirmView.as_view(), name='password-reset-confirm'),
    path('auth/password-reset/validate/', PasswordResetTokenValidationView.as_view(), name='password-reset-validate'),
    path('driver/profile/', DriverProfileView.as_view(), name='driver-profile'),
    path('rider/profile/', RiderProfileView.as_view(), name='rider-profile'),
    path('locations/add/', CreateSavedLocationView.as_view(), name='create-saved-location'),
    path('locations/', ListSavedLocationsView.as_view(), name='list-saved-locations'),
    path('locations/<int:pk>/', DeleteSavedLocationView.as_view(), name='delete-saved-location'),
]
