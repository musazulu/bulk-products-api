# products/views.py
import os
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import BulkTask
from .tasks import process_bulk_upload

UPLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'uploads')
os.makedirs(UPLOAD_DIR, exist_ok=True)


class BulkUploadView(APIView):
    def post(self, request, format=None):
        upload_file = request.FILES.get('file')
        if not upload_file:
            return Response(
                {'error': 'No file provided'},
                status=status.HTTP_400_BAD_REQUEST
            )

        task_obj = BulkTask.objects.create(
            status='PENDING',
            meta={'filename': upload_file.name}
        )

        file_path = os.path.join(UPLOAD_DIR, f"{task_obj.id}.csv")
        with open(file_path, 'wb+') as f:
            for chunk in upload_file.chunks():
                f.write(chunk)

        process_bulk_upload.delay(file_path, str(task_obj.id))

        return Response({
            'task_id': str(task_obj.id),
            'message': 'Bulk upload started.'
        }, status=status.HTTP_202_ACCEPTED)


class BulkTaskStatusView(APIView):
    def get(self, request, task_id):
        try:
            task = BulkTask.objects.get(id=task_id)
        except BulkTask.DoesNotExist:
            return Response(
                {"error": "Task not found"},
                status=status.HTTP_404_NOT_FOUND
            )

        # Optional: extract first human-readable error message
        first_error_message = ""
        if task.errors:
            first_error = task.errors[0]
            if isinstance(first_error, dict):
                # Handle structured error from task
                error_list = first_error.get('errors', [])
                if isinstance(error_list, list) and error_list:
                    first_error_message = error_list[0]
                elif isinstance(error_list, str):
                    first_error_message = error_list
                else:
                    first_error_message = str(first_error)
            else:
                first_error_message = str(first_error)

        data = {
            "task_id": str(task.id),
            "status": task.status,
            "report": task.report,
            "error": first_error_message or None,  # string or null
        }

        return Response(data, status=status.HTTP_200_OK)