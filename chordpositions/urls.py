from django.contrib import admin
from django.urls import include, path

from acordes.web_views import dashboard

admin.site.site_header = 'ChordPositions API'
admin.site.site_title = 'ChordPositions API'
admin.site.index_title = 'Administración de acordes y posturas'

urlpatterns = [
    path('', dashboard, name='home'),
    path('admin/', admin.site.urls),
    path('api/', include('api.urls')),
]
