from rest_framework import serializers
from .models import BulkTask

class BulkUploadResponseSerializer(serializers.Serializer):
    """
    Serializer for the response when a bulk CSV upload is accepted.
    """
    task_id = serializers.UUIDField()


class BulkTaskSerializer(serializers.ModelSerializer):
    """
    Serializer for returning the status and summary of a bulk task.
    """
    class Meta:
        model = BulkTask
        fields = '__all__'  # Include all fields (status, totals, errors, meta, etc.)
