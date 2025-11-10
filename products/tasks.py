# products/tasks.py
import csv
import os
from decimal import Decimal, InvalidOperation
from celery import shared_task
from django.db import transaction
from .models import Product, BulkTask

CHUNK_SIZE = 500


@shared_task(bind=True)
def process_bulk_upload(self, file_path: str, task_id: str):
    try:
        task = BulkTask.objects.get(id=task_id)
    except BulkTask.DoesNotExist:
        return

    task.status = 'PROCESSING'
    task.save(update_fields=['status'])

    total = 0
    created_count = 0
    updated_count = 0
    failures = 0
    errors = []  # list of error dicts

    def _process_chunk(rows):
        skus = [r['sku'] for r in rows]
        existing_skus = set(Product.objects.filter(sku__in=skus).values_list('sku', flat=True))
        to_create = []
        to_update = []
        for r in rows:
            if r['sku'] in existing_skus:
                prod = Product(
                    sku=r['sku'],
                    name=r['name'],
                    price=r['price'],
                    stock_count=r['stock_count'],
                    is_active=r['is_active']
                )
                to_update.append(prod)
            else:
                to_create.append(Product(**r))
        try:
            with transaction.atomic():
                if to_create:
                    Product.objects.bulk_create(to_create, batch_size=CHUNK_SIZE)
                if to_update:
                    Product.objects.bulk_update(
                        to_update,
                        ['name', 'price', 'stock_count', 'is_active'],
                        batch_size=CHUNK_SIZE
                    )
            return len(to_create), len(to_update), 0, []
        except Exception:
            # Fallback to row-by-row
            created = 0
            updated = 0
            fail = 0
            row_errs = []
            for r in rows:
                try:
                    product, created_flag = Product.objects.update_or_create(
                        sku=r['sku'],
                        defaults={
                            'name': r['name'],
                            'price': r['price'],
                            'stock_count': r['stock_count'],
                            'is_active': r['is_active']
                        }
                    )
                    if created_flag:
                        created += 1
                    else:
                        updated += 1
                except Exception as ex:
                    fail += 1
                    row_errs.append({'row': '?', 'sku': r['sku'], 'errors': [str(ex)]})
            return created, updated, fail, row_errs

    try:
        with open(file_path, newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            buffer = []
            for row_number, row in enumerate(reader, start=1):
                total += 1

                def get_field(key):
                    return row.get(key) or row.get(key.lower()) or row.get(key.upper()) or ''

                sku = get_field('sku').strip()
                name = get_field('name').strip()
                price_raw = get_field('price').strip()
                stock_raw = get_field('stock_count').strip()
                is_active_raw = get_field('is_active').strip()

                row_errors = []
                if not sku:
                    row_errors.append('Missing SKU')
                if not name:
                    row_errors.append('Missing name')
                try:
                    price = Decimal(price_raw)
                except (InvalidOperation, ValueError, TypeError):
                    row_errors.append(f'Invalid price: {price_raw}')
                try:
                    stock_count = int(stock_raw)
                except (ValueError, TypeError):
                    row_errors.append(f'Invalid stock_count: {stock_raw}')

                is_active = str(is_active_raw).lower() in ('1', 'true', 'yes', 'y')

                if row_errors:
                    failures += 1
                    errors.append({
                        'row': row_number,
                        'sku': sku,
                        'errors': row_errors
                    })
                    continue

                buffer.append({
                    'sku': sku,
                    'name': name,
                    'price': price,
                    'stock_count': stock_count,
                    'is_active': is_active
                })

                if len(buffer) >= CHUNK_SIZE:
                    created, updated, fail, err = _process_chunk(buffer)
                    created_count += created
                    updated_count += updated
                    failures += fail
                    errors.extend(err)
                    buffer = []

            if buffer:
                created, updated, fail, err = _process_chunk(buffer)
                created_count += created
                updated_count += updated
                failures += fail
                errors.extend(err)

        # ✅ Build error_log as a STRING (for test compatibility)
        error_log_lines = []
        for err in errors:
            row_num = err.get('row', 'unknown')
            errs = err.get('errors', [])
            if isinstance(errs, list):
                msg = f"Row {row_num}: {'; '.join(str(e) for e in errs)}"
            else:
                msg = f"Row {row_num}: {errs}"
            error_log_lines.append(msg)
        error_log = "\n".join(error_log_lines)

        # ✅ Populate ALL fields expected by tests
        task.total_rows = total
        task.rows_processed = created_count + updated_count + failures  # or just `total`
        task.rows_created = created_count
        task.rows_updated = updated_count
        task.rows_errors = failures
        task.error_log = error_log  # <-- string field for test
        task.errors = errors        # <-- structured list
        task.report = {
            "total_rows": total,
            "processed": created_count + updated_count,
            "created": created_count,
            "updated": updated_count,
            "errors": errors,
        }
        task.status = 'SUCCESS'

    except Exception as e:
        task.status = 'FAILURE'
        task.error_log = str(e)
        task.report = {"error": str(e)}
        task.errors = [{"error": str(e)}]

    finally:
        task.save()
        if os.path.exists(file_path):
            os.remove(file_path)