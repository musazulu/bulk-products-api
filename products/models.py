# products/models.py
from decimal import Decimal
from django.db import models
import uuid

class Product(models.Model):
    sku = models.CharField(max_length=128, primary_key=True)
    name = models.CharField(max_length=255)
    price = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    stock_count = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.sku} - {self.name}"


class BulkTask(models.Model):
    TASK_STATUS = [
        ('PENDING', 'Pending'),
        ('PROCESSING', 'Processing'),
        ('SUCCESS', 'Success'),
        ('FAILURE', 'Failure'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, choices=TASK_STATUS, default='PENDING')

    # === Fields required by your TESTS ===
    total_rows = models.IntegerField(null=True, blank=True)
    rows_processed = models.IntegerField(default=0)
    rows_created = models.IntegerField(default=0)   # ✅ Added for test compatibility
    rows_updated = models.IntegerField(default=0)   # ✅ Added for test compatibility
    rows_errors = models.IntegerField(default=0)
    error_log = models.TextField(blank=True)        # ✅ Added: string summary of errors

    # === Structured/reporting fields (for API/frontend) ===
    report = models.JSONField(default=dict, blank=True)
    errors = models.JSONField(default=list, blank=True)  # detailed list of error objects
    meta = models.JSONField(null=True, blank=True)

    # Legacy (optional; can be removed later if not used)
    successful = models.IntegerField(null=True, blank=True)
    failed = models.IntegerField(null=True, blank=True)

    def __str__(self):
        return str(self.id)