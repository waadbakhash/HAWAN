# rides/urls.py
from django.urls import path
from .views import *

urlpatterns = [
    path('request-car/', RequestCarView.as_view(), name='request-car'),
    path('<int:ride_id>/status/', RideStatusView.as_view(), name='ride-status'),
    path('driver/', DriverPendingRideView.as_view(), name='driver-pending-rides'),
    path('<int:ride_id>/accept/', AcceptRideView.as_view(), name='ride-accept'),
    path('<int:ride_id>/reject/', RejectRideView.as_view(), name='ride-reject'),
    path('<int:ride_id>/driver-arrived/', DriverArrivalConfirmationView.as_view(), name='driver-arrived'),
    path('<int:ride_id>/passenger-confirm-arrival/', PassengerArrivalConfirmationView.as_view(), name='passenger-confirm-arrival'),
    path('<int:ride_id>/driver-destination-arrived/', DriverDestinationArrivalConfirmationView.as_view(), name='driver-destination-arrived'),
    path('<int:ride_id>/passenger-ride-completed/', PassengerRideCompletionConfirmationView.as_view(), name='passenger-ride-completed'),
    path('<int:ride_id>/passenger-confirm-in-car/', PassengerConfirmInCarView.as_view(), name='passenger-confirm-in-car'),
    path('<int:ride_id>/passenger-confirm-destination/', PassengerConfirmDestinationView.as_view(), name='passenger-confirm-destination'),
    path('<int:ride_id>/rider-rate-driver/', RiderRateDriverView.as_view(), name='rider-rate-driver'),
    path('<int:ride_id>/driver-rate-rider/', DriverRateRiderView.as_view(), name='driver-rate-rider'),
    path('rider/history/', RiderRideHistoryView.as_view(), name='rider-ride-history'),
    path('driver/history/', DriverRideHistoryView.as_view(), name='driver-ride-history'),
    path('active_drivers/add/', AddActiveDriverView.as_view(), name='add_active_driver'),
    path('active_drivers/remove/', RemoveActiveDriverView.as_view(), name='remove_active_driver'),
    # إضافة endpoint جديد لجلب تفاصيل رحلة محددة للسائق
    path('<int:ride_id>/driver-details/', DriverRideDetailsView.as_view(), name='driver-ride-details'),
    # إضافة endpoint لإعادة تعيين الطلبات المعلقة
    path('reassign-pending/', ReassignPendingRidesView.as_view(), name='reassign_pending_rides'),
    # إضافة endpoint للتشخيص
    path('diagnostics/', SystemDiagnosticsView.as_view(), name='system_diagnostics'),
    
    
]