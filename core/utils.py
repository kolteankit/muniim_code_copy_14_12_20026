# core/utils.py
from django.db import transaction


def generate_sequential_code(model, field_name, prefix, padding=4):
    """
    Generates a sequential code like CUST-0001, INV-2026-0001, PRD-0001.
    Thread-safe via select_for_update on the last matching row.
    """
    with transaction.atomic():
        filter_kwargs = {f"{field_name}__startswith": prefix}

        last_obj = (
            model.objects
            .select_for_update()
            .filter(**filter_kwargs)
            .order_by(f"-{field_name}")
            .first()
        )

        if last_obj:
            last_value = getattr(last_obj, field_name)
            try:
                last_number = int(last_value.split("-")[-1])
            except (ValueError, AttributeError):
                last_number = 0
        else:
            last_number = 0

        new_number = last_number + 1
        return f"{prefix}-{str(new_number).zfill(padding)}"