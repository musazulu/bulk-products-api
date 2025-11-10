from django.urls import path
from .views import BulkUploadView, BulkTaskStatusView

urlpatterns = [
    path('products/bulk-upload/', BulkUploadView.as_view(), name='bulk-upload'),
    path('tasks/<uuid:task_id>/status/', BulkTaskStatusView.as_view(), name='task-status'),
]
