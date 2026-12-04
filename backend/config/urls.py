from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from courses import urls as courses_urls
from learning import urls as learning_urls

admin.site.site_header = 'edu_platform_sem7 — адміністрування'
admin.site.site_title = 'edu_platform_sem7'
admin.site.index_title = 'Керування платформою'

api_urlpatterns = [
    path('auth/', include('users.urls')),
    path('me/', include(learning_urls.me_urls)),
    path('teacher/', include(courses_urls.teacher_urls)),
    path('teacher/', include(learning_urls.teacher_urls)),
    path('reports/', include('reports.urls')),
    path('', include(learning_urls.content_urls)),  # lessons/, quizzes/
    path('', include(courses_urls.catalog_urls)),   # categories/, courses/, teachers/
]

urlpatterns = [
    # /admin is the React admin cabinet, so Django Admin lives on its own path
    path('django-admin/', admin.site.urls),
    path('api/', include(api_urlpatterns)),
    # API documentation (Swagger UI)
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
