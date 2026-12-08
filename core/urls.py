from django.urls import path
from . import views

urlpatterns = [
    path('', views.login_view, name='login'),
    path('registro/', views.registro_view, name='registro'),
    path('logout/', views.logout_view, name='logout'),
    path('admin-dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('almacen-dashboard/', views.almacen_dashboard, name='almacen_dashboard'),
    path('representante-dashboard/', views.representante_dashboard, name='representante_dashboard'),
    path('administrador/rank/', views.admin_rank, name='admin_rank'),
]