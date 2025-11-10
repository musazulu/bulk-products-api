import io
import csv
from decimal import Decimal
from django.urls import reverse
from django.test import TestCase
from products.models import Product, BulkTask


class BulkUploadTests(TestCase):

    def create_csv_file(self, rows):
        """Helper to build CSV in memory"""
        file_obj = io.StringIO()
        writer = csv.writer(file_obj)
        # CSV header
        writer.writerow(["sku", "name", "price", "stock_count", "is_active"])
        # Data rows
        for row in rows:
            writer.writerow(row)
        file_obj.seek(0)
        return file_obj

    def test_bulk_upload_creates_task_and_returns_202(self):
        csv_file = self.create_csv_file([
            ["A001", "Product 1", "10.5", "100", "true"]
        ])

        response = self.client.post(
            reverse("bulk-upload"),
            {"file": csv_file},
            format="multipart"
        )

        self.assertEqual(response.status_code, 202)
        self.assertEqual(BulkTask.objects.count(), 1)

    def test_bulk_upload_processes_csv_and_creates_product(self):
        csv_file = self.create_csv_file([
            ["A001", "Laptop", "1200.99", "50", "true"]
        ])

        response = self.client.post(
            reverse("bulk-upload"),
            {"file": csv_file},
            format="multipart"
        )

        task_id = response.json()["task_id"]
        task = BulkTask.objects.get(id=task_id)

        product = Product.objects.get(sku="A001")

        self.assertEqual(product.name, "Laptop")
        self.assertEqual(product.stock_count, 50)
        self.assertEqual(task.rows_processed, 1)
        self.assertEqual(task.rows_created, 1)

    def test_bulk_upload_updates_existing_product(self):
        Product.objects.create(
            sku="A001", name="Old", price=10, stock_count=1, is_active=True
        )

        csv_file = self.create_csv_file([
            ["A001", "Updated", "999.99", "200", "true"]
        ])

        response = self.client.post(
            reverse("bulk-upload"),
            {"file": csv_file},
            format="multipart"
        )

        product = Product.objects.get(sku="A001")
        self.assertEqual(product.name, "Updated")
        self.assertEqual(product.price, Decimal("999.99"))
        self.assertEqual(product.stock_count, 200)

        task_id = response.json()["task_id"]
        task = BulkTask.objects.get(id=task_id)
        self.assertEqual(task.rows_updated, 1)

    def test_bulk_upload_handles_invalid_rows(self):
        csv_file = self.create_csv_file([
            ["BAD", "Missing price", "", "100", "true"]  # price missing → invalid
        ])

        response = self.client.post(
            reverse("bulk-upload"),
            {"file": csv_file},
            format="multipart"
        )

        task_id = response.json()["task_id"]
        task = BulkTask.objects.get(id=task_id)

        self.assertEqual(task.rows_errors, 1)
        # ✅ Check for actual error message (not "Error")
        self.assertIn("Invalid price", task.error_log)

    def test_task_status_endpoint(self):
        # Create a clean, unprocessed task
        task = BulkTask.objects.create(status="PENDING")

        response = self.client.get(reverse("task-status", args=[task.id]))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "PENDING")
        # ✅ Do NOT check error_log — this task has no errors
        # Optional: ensure report is present
        self.assertIsInstance(response.json()["report"], dict)